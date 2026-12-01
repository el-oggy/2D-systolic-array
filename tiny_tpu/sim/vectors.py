"""Replay real driver transactions against RTL with independent NumPy read expectations."""
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tpu import TinyTPU


class Trace:
    def __init__(self, stream):
        self.stream = stream
        self.status = 0
        self.expected = {}

    def emit(self, op, addr, value):
        print(f"{op} {addr:04x} {value:08x}", file=self.stream)

    def read(self, addr):
        if addr == 0 and self.status == 1:
            self.emit("P", 0, 2)  # Bench polls actual hardware with a watchdog.
            self.status = 2
            return 2
        value = {0: self.status, 16: 0x54505531}.get(addr, self.expected.get(addr))
        if value is None:
            raise ValueError(f"Unexpected read {addr:#x}")
        self.emit("R", addr, value)
        return value

    def write(self, addr, value):
        self.emit("W", addr, value)
        if addr == 0:
            self.status = 1


def reference(x, w, bias, mode, mult, shift):
    value = x.astype(np.int64) @ w.astype(np.int64) + bias
    if mode == "relu":
        value = np.maximum(0, value)
    elif mode == "leaky_relu":
        value = np.where(value < 0, value // 8, value)
    return np.clip((value * mult) >> shift, -128, 127).astype(np.int8)


def onnx_case(device, trace, directory):
    import onnx
    from onnx import TensorProto, helper, numpy_helper
    from onnx.reference import ReferenceEvaluator
    from onnx_to_tpu import compile_model

    x = np.array([[127, -64, 9], [-32, 7, 88], [1, -4, -127]], dtype=np.float32)
    weights = np.array([[1, 0, 0], [0, -1, 0]], dtype=np.float32)
    constants = [numpy_helper.from_array(v, name) for name, v in (
        ("w0", weights), ("b0", np.array([1, -1], np.float32)),
        ("w1", np.array([[1], [-1]], np.float32)), ("b1", np.array([2], np.float32)))]
    nodes = [helper.make_node("Gemm", ["x", "w0", "b0"], ["a"], transB=1),
             helper.make_node("Relu", ["a"], ["b"]),
             helper.make_node("MatMul", ["b", "w1"], ["c"]),
             helper.make_node("Add", ["b1", "c"], ["y"])]
    graph = helper.make_graph(nodes, "dense_test",
        [helper.make_tensor_value_info("x", TensorProto.FLOAT, [None, 3])],
        [helper.make_tensor_value_info("y", TensorProto.FLOAT, [None, 1])], constants)
    path = directory / "dense_test.onnx"
    onnx.save(helper.make_model(graph, opset_imports=[helper.make_opsetid("", 17)]), path)
    model = onnx.load(path)
    packed = compile_model(model, x)
    package_path = directory / "dense_test.npz"
    np.savez(package_path, **packed)
    expected = np.clip(np.rint(x / packed["input_scale"]), -128, 127).astype(np.int8)
    for i in range(packed["count"]):
        expected = reference(expected, packed[f"w{i}"], packed[f"b{i}"], packed[f"mode{i}"],
                             packed[f"mult{i}"], packed[f"shift{i}"])
    trace.expected = {0x1000: int.from_bytes(expected[:, 0].tobytes(), "little")}
    actual = device.run_compiled(package_path, x)
    target, = ReferenceEvaluator(model).run(None, {"x": x})
    np.testing.assert_allclose(actual, target, rtol=0, atol=3 * packed["output_scale"])
    print(f"ONNX two-layer model: maximum absolute error {np.max(abs(actual-target)):.3f}")


def main(path, include_onnx=False):
    rng = np.random.default_rng(9217)
    with open(path, "w", encoding="ascii") as stream:
        trace = Trace(stream)
        device = TinyTPU(trace)
        cases = [
            (1, 1, [(1, "linear", 1, 0)]),
            (5, 9, [(7, "leaky_relu", 13, 9), (3, "relu", 7, 7)]),
            (7, 17, [(9, "linear", 1, 6)]),
            (17, 19, [(18, "relu", 5, 6), (16, "leaky_relu", 9, 8)]),
            (64, 64, [(64, "linear", 13, 14)]),
            (3, 4, [(6, "linear", 65535, 30)]),
            (4, 3, [(5, "linear", 65535, 63)]),
        ]
        for m, k, specs in cases:
            x = rng.integers(-128, 128, (m, k), dtype=np.int8)
            x.ravel()[::7] = 0
            expected = x
            layers = []
            for n, mode, mult, shift in specs:
                w = rng.integers(-128, 128, (expected.shape[1], n), dtype=np.int8)
                w.ravel()[::5] = 0
                bias = rng.integers(-2048, 2049, n, dtype=np.int64)
                if mult == 65535:
                    bias[::2], bias[1::2] = 2147483647, -2147483648
                layers.append((w, bias, mode, mult, shift))
                expected = reference(expected, *layers[-1])
            base = 0x2000 if len(specs) % 2 else 0x1000
            trace.expected.clear()
            for first in range(0, m, 4):
                for col in range(expected.shape[1]):
                    word = sum((int(expected[row, col]) & 255) << (8 * (row - first))
                               for row in range(first, min(first + 4, m)))
                    trace.expected[base + first * 64 + col * 4] = word
            np.testing.assert_array_equal(device.run(x, layers), expected)
        if include_onnx:
            onnx_case(device, trace, Path(path).resolve().parent)
        # Invalid descriptor, recovery, and byte-lane writes.
        trace.emit("W", 4, 0x014100)  # M=0, K=65.
        trace.emit("W", 0, 1)
        trace.emit("R", 0, 4)
        trace.emit("W", 0x1000, 0x12345678)
        trace.emit("B", 0x1000, 0x89abcd00)  # Only second byte enabled.
        trace.emit("R", 0x1000, 0x1234cd78)
        trace.emit("W", 4, 0x010101)
        trace.emit("W", 0, 1)
        trace.emit("W", 4, 0)  # Busy write is ignored.
        trace.emit("P", 0, 2)
        trace.emit("R", 4, 0x010101)
        print("Generated six inference cases and MMIO edge cases")


if __name__ == "__main__":
    main(sys.argv[1], "--onnx" in sys.argv[2:])
