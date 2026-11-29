"""Compile a sequential FP32 ONNX dense network using representative input rows."""
import argparse
from pathlib import Path

import numpy as np


def dense_chain(model):
    from onnx import TensorProto, checker, helper, numpy_helper
    checker.check_model(model)
    graph = model.graph
    constants = {t.name: numpy_helper.to_array(t) for t in graph.initializer}
    inputs = [v for v in graph.input if v.name not in constants]
    if len(inputs) != 1 or len(graph.output) != 1:
        raise ValueError("Expected a single-input, single-output dense chain")
    tensor = inputs[0].type.tensor_type
    if tensor.elem_type != TensorProto.FLOAT or len(tensor.shape.dim) != 2:
        raise ValueError("Expected rank-two FLOAT input")
    nodes = list(graph.node)
    current = inputs[0].name
    pos = 0
    if any(node.domain not in ("", "ai.onnx") for node in nodes):
        raise ValueError("Custom-domain nodes are unsupported")
    while pos < len(nodes):
        node = nodes[pos]
        if node.op_type not in ("MatMul", "Gemm") or node.input[0] != current:
            raise ValueError(f"Expected sequential MatMul or Gemm, found {node.op_type}")
        if node.input[1] not in constants:
            raise ValueError("Weights must be initializers")
        w = constants[node.input[1]]
        attrs = {a.name: helper.get_attribute_value(a) for a in node.attribute}
        if attrs.get("transA", 0) or attrs.get("alpha", 1) != 1 or attrs.get("beta", 1) != 1:
            raise ValueError("Gemm requires transA=0 and alpha=beta=1")
        if attrs.get("transB", 0):
            w = w.T
        if w.dtype != np.float32 or w.ndim != 2 or not all(1 <= d <= 64 for d in w.shape):
            raise ValueError("Expected constant FLOAT weights with K,N in 1..64")
        current = node.output[0]
        pos += 1
        bias_name = node.input[2] if len(node.input) > 2 else ""
        if not bias_name and pos < len(nodes) and nodes[pos].op_type == "Add":
            add = nodes[pos]
            if current not in add.input:
                raise ValueError("Add must consume the preceding layer")
            bias_name = add.input[1 - list(add.input).index(current)]
            current = add.output[0]
            pos += 1
        bias = np.zeros(w.shape[1], np.float32)
        if bias_name:
            b = constants.get(bias_name)
            if b is None or b.dtype != np.float32 or b.shape not in ((w.shape[1],), (1, w.shape[1])):
                raise ValueError("Bias must be a constant FLOAT channel vector")
            bias = b.reshape(-1)
        mode = "linear"
        if pos < len(nodes) and nodes[pos].op_type in ("Relu", "LeakyRelu"):
            activation = nodes[pos]
            if activation.input[0] != current:
                raise ValueError("Activation must consume the preceding layer")
            mode = "relu" if activation.op_type == "Relu" else "leaky_relu"
            if mode == "leaky_relu":
                alpha = next((a.f for a in activation.attribute if a.name == "alpha"), 0.01)
                if alpha != 0.125:
                    raise ValueError("Hardware LeakyRelu slope is 0.125")
            current = activation.output[0]
            pos += 1
        yield w.astype(np.float64), bias.astype(np.float64), mode
    if not nodes or current != graph.output[0].name:
        raise ValueError("Network must end at the declared output")


def tensor_scale(values):
    if not np.isfinite(values).all():
        raise ValueError("Weights, biases and calibration data must be finite")
    peak = float(np.abs(values).max())
    return peak / 127 if peak else 1.0


def compile_model(model, calibration):
    x = np.asarray(calibration, dtype=np.float64)
    if x.ndim != 2 or not x.size:
        raise ValueError("Calibration requires a nonempty matrix of representative input rows")
    scale = tensor_scale(x)
    packed = {"input_scale": scale}
    for i, (weights, bias, mode) in enumerate(dense_chain(model)):
        if x.shape[1] != weights.shape[0]:
            raise ValueError("Calibration or adjacent layer dimensions disagree")
        ws = tensor_scale(weights)
        qbias = np.rint(bias / (scale * ws))
        if not np.isfinite(qbias).all() or (qbias < -2**31).any() or (qbias >= 2**31).any():
            raise ValueError("Layer bias exceeds the signed INT32 range")
        x = x @ weights + bias
        if mode == "relu":
            x = np.maximum(0, x)
        elif mode == "leaky_relu":
            x = np.where(x < 0, x / 8, x)
        out_scale = tensor_scale(x)
        ratio = scale * ws / out_scale
        for shift in reversed(range(64)):
            mult = round(ratio * (1 << shift))
            if 1 <= mult <= 65535:
                break
        else:
            raise ValueError("Layer scale exceeds the hardware multiplier/shift range")
        packed.update({f"w{i}": np.rint(weights / ws).astype(np.int8),
                       f"b{i}": qbias.astype(np.int32), f"mode{i}": mode,
                       f"mult{i}": mult, f"shift{i}": shift, "count": i + 1})
        scale = out_scale
    packed["output_scale"] = scale
    return packed


if __name__ == "__main__":
    import onnx
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("model", "calibration", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    package = compile_model(onnx.load(args.model), np.load(args.calibration, allow_pickle=False))
    with args.output.open("wb") as output:
        np.savez_compressed(output, **package)
    print(f"Compiled {package['count']} dense layers into {args.output}")
