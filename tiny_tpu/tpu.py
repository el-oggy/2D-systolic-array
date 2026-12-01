"""INT8 dense layers on the PYNQ-Z2 Tiny TPU overlay."""
from pathlib import Path
from time import monotonic

import numpy as np


def _int8_matrix(value, name):
    matrix = np.asarray(value)
    if matrix.dtype != np.int8 or matrix.ndim != 2 or not all(1 <= d <= 64 for d in matrix.shape):
        raise ValueError(f"{name} must be a signed int8 matrix with dimensions 1..64")
    return matrix


def _write_groups(mmio, base, rows):
    # A word contains one value from each of four rows, low byte first.
    for first in range(0, len(rows), 4):
        group = rows[first:first + 4]
        for j, column in enumerate(group.T):
            word = int.from_bytes(column.tobytes(), "little")
            mmio.write(base + (first // 4 * 64 + j) * 4, word)


class TinyTPU:
    """One caller owns the overlay and its scratchpad for a sequence of layers."""
    def __init__(self, mmio):
        self.mmio = mmio
        if mmio.read(16) != 0x54505531:
            raise RuntimeError("Tiny TPU hardware ID mismatch")

    @classmethod
    def load(cls, bitfile=None):
        from pynq import Clocks, Overlay, MMIO
        path = bitfile or Path(__file__).with_name("overlay") / "tiny_tpu.bit"
        overlay = Overlay(str(path))
        # The running PYNQ image owns the PS PLL. Set FCLK from its live rate.
        Clocks.fclk0_mhz = 50.0
        info = overlay.ip_dict["tpu_mmio"]
        device = cls(MMIO(info["phys_addr"], info["addr_range"], device=overlay.device))
        device.overlay = overlay
        return device

    def run(self, inputs, layers, timeout=2.0):
        """Run (weights, bias, mode, multiplier, shift) tuples and return signed INT8."""
        a = _int8_matrix(inputs, "inputs")
        m, k = a.shape
        if not timeout > 0:
            raise ValueError("timeout must be positive")
        if self.mmio.read(0) & 1:
            raise RuntimeError("Tiny TPU is busy")
        bank = 0
        _write_groups(self.mmio, 0x1000, a)
        count = 0
        for weights, bias, mode, mult, shift in layers:
            w = _int8_matrix(weights, "weights")
            if w.shape[0] != k:
                raise ValueError("Layer input and weight dimensions disagree")
            n = w.shape[1]
            bias = np.asarray(bias)
            if bias.shape != (n,) or bias.dtype.kind not in "iu" or any(
                    not -(1 << 31) <= int(b) < (1 << 31) for b in bias):
                raise ValueError("Supply one signed INT32 bias per output channel")
            modes = {"linear": 0, "relu": 1, "leaky_relu": 2}
            if mode not in modes or not all(isinstance(v, (int, np.integer)) for v in (mult, shift)):
                raise ValueError("Invalid activation or noninteger scale")
            if not 0 <= mult <= 65535 or not 0 <= shift <= 63:
                raise ValueError("Scale multiplier or shift out of range")
            _write_groups(self.mmio, 0x3000, w.T)
            for j, value in enumerate(bias):
                self.mmio.write(0x100 + 4 * j, int(value) & 0xffffffff)
            self.mmio.write(4, m | k << 8 | n << 16 | bank << 24)
            self.mmio.write(8, int(mult) | int(shift) << 16 | modes[mode] << 24)
            self.mmio.write(0, 1)
            deadline = monotonic() + timeout
            while True:
                status = self.mmio.read(0)
                if status & 4:
                    raise RuntimeError("Tiny TPU rejected the layer descriptor")
                if status & 2:
                    break
                if monotonic() >= deadline:
                    raise TimeoutError("Tiny TPU layer timed out")
            bank ^= 1
            k = n
            count += 1
        if not count:
            raise ValueError("Supply at least one layer")
        output = np.empty((m, k), dtype=np.int8)
        for first in range(0, m, 4):
            group = output[first:first + 4]
            for j in range(k):
                offset = (bank + 1) * 0x1000 + (first // 4 * 64 + j) * 4
                word = self.mmio.read(offset)
                group[:, j] = np.frombuffer(word.to_bytes(4, "little"), dtype=np.int8)[:len(group)]
        return output

    def run_compiled(self, filename, inputs, timeout=2.0):
        """Run a calibrated model package and return dequantized floating-point values."""
        with np.load(filename, allow_pickle=False) as model:
            x = np.asarray(inputs, dtype=np.float64)
            if not np.isfinite(x).all():
                raise ValueError("Model inputs must be finite")
            x = np.clip(np.rint(x / float(model["input_scale"])), -128, 127).astype(np.int8)
            layers = [(model[f"w{i}"], model[f"b{i}"], str(model[f"mode{i}"]),
                       int(model[f"mult{i}"]), int(model[f"shift{i}"]))
                      for i in range(int(model["count"]))]
            return self.run(x, layers, timeout).astype(np.float64) * float(model["output_scale"])


if __name__ == "__main__":
    a = np.array([[2, -3], [1, 4]], dtype=np.int8)
    w = np.array([[4, -2], [3, 5]], dtype=np.int8)
    result = TinyTPU.load().run(a, [(w, [1, -1], "relu", 1, 0)])
    np.testing.assert_array_equal(result, [[0, 0], [17, 17]])
    print("PYNQ-Z2 Tiny TPU smoke test passed", result, sep="\n")
