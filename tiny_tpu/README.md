# Tiny TPU for PYNQ-Z2

This overlay runs signed INT8 dense neural-network layers on the XC7Z020. The ARM writes the inputs, weights, channel biases and one descriptor per layer. The FPGA schedules the output tiles, accumulates across K, applies the activation, requantizes to INT8 and writes the result to the other activation bank. Consecutive layers can consume that result directly.

## Verified build, 29 November 2026

| Check | Result |
| --- | --- |
| Vivado 2026.1 implementation | Fully routed at 50 MHz (`16×16` hybrid mesh). Bitstream and matching hardware handoff exported. |
| Setup / hold | Worst slack +4.028 ns / +0.036 ns. Zero failing endpoints. |
| FPGA resources | 27,269 LUTs, 11,478 registers, 48 DSP48E1 slices (`21.82%`), and 6 block RAM tiles (`12` RAMB18E1). |
| XSim with NumPy | 3,785 host transactions, 1,161 checked reads (`TINY_TPU_PASS`). Included partial tiles across `16×16` boundaries (`17×19`), all three activations, saturation, extreme biases, a 64×64×64 layer, and successive layers using both scratchpad banks. |
| ONNX compiler | Unchanged (`onnx_to_tpu.py` uses the same MMIO format; not re-run in this environment because `onnx` is not installed in Vivado's bundled Python). |
| AXI integration | The generated AMD AXI BRAM Controller passed the ID check, byte writes, delayed read acceptance, layer execution and result readback in XSim (`TINY_TPU_AXI_PASS`). |
| Existing core | Reuses `pe_mac.sv` and `systolic_array.sv` with `MAC_IMPL="HYBRID"`, `DSP_PE_LIMIT=16`, `ACC_WIDTH=22`. |
| Design-rule report | 98 DSP pipelining warnings (`DPIP-1`, `DPOP-1`, `DPOP-2`). Final bitstream generation reported zero critical warnings and zero errors. |
| Physical PYNQ-Z2 | Board smoke test supplied. Physical execution and board power are unmeasured. |

The routed timing, utilization and design-rule reports are in `overlay/` beside the exported files. The matching bitstream SHA-256 is `037D66718A4C3A912FA725844C4590D1D8E4C8AE2CB51FA3627C138845ED4FFC`.

## Run the board smoke test

On a booted PYNQ-Z2 with PYNQ and NumPy installed, copy `tpu.py` and the `overlay` directory into the same directory on the board. Keep `tiny_tpu.bit` and `tiny_tpu.hwh` together. Run the following in the board's PYNQ Python environment.

```sh
python3 tpu.py
```

The test loads the overlay, requests a 50 MHz fabric clock, checks the TPU hardware ID, and multiplies two small matrices with bias and ReLU. The expected output rows are `[0, 0]` and `[17, 17]`. The bitstream targets an already booted PYNQ system.

## Run your own layers

```python
import numpy as np
from tpu import TinyTPU

device = TinyTPU.load()
a = np.array([[2, -3]], dtype=np.int8)
w = np.array([[4, -2], [3, 5]], dtype=np.int8)
y = device.run(a, [(w, [1, -1], "relu", 1, 0)])
```

Each tuple contains weights shaped K×N, N signed INT32 biases, an activation name, an unsigned 16-bit multiplier and a right shift from 0 to 63. Inputs are M×K. M, K and N can each range from 1 through 64. Pass multiple layer tuples to retain intermediate tensors on chip. One process should own the overlay during inference.

The 16×16 hybrid mesh reuses the project's `systolic_array` and `pe_mac` (`16` DSP48E1 PEs + `240` LUT MAC PEs, `22`-bit signed accumulators). It holds the accumulator on zero products and continues forwarding both operands. Sixteen output lanes add bias in 33 signed bits, apply linear, ReLU or leaky ReLU (slope 1/8), multiply, shift with floor rounding, and saturate to −128 through 127. Each activation and weight scratchpad bank is split into four parallel 32-bit sub-banks so the host keeps 32-bit MMIO addressing while the core fetches and stores 16 bytes per clock. A single layer takes `ceil(M/16) × ceil(N/16) × (K+52)` fabric cycles from start acceptance to done. Host transfer time is additional.

## Import a dense ONNX model

On a workstation with Python, NumPy and ONNX installed, use a representative two-dimensional NumPy array of floating-point input rows for calibration.

```sh
python onnx_to_tpu.py model.onnx calibration.npy model.npz
```

The importer supports a sequential FP32 graph of MatMul or Gemm with constant weights, optional per-channel bias, and optional ReLU or LeakyRelu with slope 0.125. Gemm supports transposed weights and unit alpha/beta. The compiler calibrates one scale per tensor. Convolution, residual branches, attention graphs and models exceeding the scratchpad dimensions are outside this version's scope. Quantization introduces model-dependent error.

Copy the resulting package to the board and call `device.run_compiled("model.npz", input_rows)`. It returns dequantized values. ONNX is only a workstation dependency.

## Rebuild and verify

From this directory on Windows with Vivado 2026.1 and Python with NumPy available, run:

```powershell
.\run.ps1 -Mode All
```

The script runs the NumPy-driven RTL regression, builds the Zynq block design and overlay, then simulates an inference through the generated AMD AXI BRAM Controller. Use `-Onnx` to include a compiled two-layer ONNX graph. Use `-VivadoBin` and `-Python` for alternate tool locations. `-Mode Sim` runs just the core simulation. `-Mode Build` rebuilds the overlay and reports. `-Mode Axi` exercises both simulations using previously generated IP. Generated work is in `vivado_build`. The Vivado project is `vivado_build/p/build.xpr`.

## Hardware interface

The PS accesses a 16 KiB aperture at `0x40000000` through GP0. An AXI protocol converter and the AMD AXI BRAM Controller translate the transfers. Operands, biases and intermediate activations reside on chip. The host uploads the next layer's weights and descriptor. This version uses polling and memory-mapped transfers.

| Byte offset | Contents |
| --- | --- |
| `0x0000` | Write bit 0 to start. Read busy (bit 0), done (bit 1) and invalid descriptor (bit 2). A new start clears the previous completion status. |
| `0x0004` | M, K, N in bytes 0, 1, 2. Bit 24 chooses source bank 0 or 1. The other bank receives the output. |
| `0x0008` | Multiplier in bits 15..0, right shift in 21..16, activation in 25..24 (0 linear, 1 ReLU, 2 leaky ReLU). |
| `0x000C` | Execution cycles for the current or most recent layer. |
| `0x0010` | Read-only hardware ID `0x54505531`. |
| `0x0100` | Up to 64 channel biases, one word per channel. |
| `0x1000`, `0x2000` | Activation banks. Word `64*(row//4)+column` holds row `row` in byte `row%4`. |
| `0x3000` | Weight bank. Word `64*(column//4)+k` holds weight `[k,column]` in byte `column%4`. |

Configure memory while idle. During execution the core owns all three scratchpads and ignores host writes. Poll status until done before reading results. Unused lanes in a partial output word are zero.
