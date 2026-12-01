param(
    [ValidateSet("Sim", "Build", "Axi", "All")] [string]$Mode = "All",
    [string]$VivadoBin,
    [string]$Python,
    [switch]$Onnx
)
$ErrorActionPreference = "Stop"
if (!$VivadoBin) {
    if ($env:XILINX_VIVADO) { $VivadoBin = Join-Path $env:XILINX_VIVADO bin }
    elseif (Get-Command vivado.bat -ErrorAction SilentlyContinue) {
        $VivadoBin = Split-Path (Get-Command vivado.bat).Source
    } else { $VivadoBin = "D:/AMD_Vivado/2026.1/Vivado/bin" }
}
if (!$Python) {
    $bundled = Join-Path $VivadoBin "../../tps/win64/python-3.13.0/python.exe"
    if (Test-Path $bundled) { $Python = (Resolve-Path $bundled).Path }
    else { $Python = "python" }
}
function Invoke-Checked($program, [string[]]$arguments) {
    & $program @arguments
    if ($LASTEXITCODE -ne 0) { throw "$program failed with exit code $LASTEXITCODE" }
}
$work = Join-Path $PSScriptRoot vivado_build
New-Item -ItemType Directory -Force "$work/sim" | Out-Null
if ($Mode -in "Sim", "All", "Axi") {
    Push-Location "$work/sim"
    try {
        $vectorArgs = @("../../sim/vectors.py", "vectors.txt")
        if ($Onnx) { $vectorArgs += "--onnx" }
        Invoke-Checked $Python $vectorArgs
        Invoke-Checked "$VivadoBin/xvlog.bat" @("-sv", "../../../boards/pynq_z2/src/pe_mac.sv",
            "../../../boards/pynq_z2/src/systolic_array.sv", "../../rtl/tpu_activation_unit.sv",
            "../../rtl/tiny_tpu.sv", "../../rtl/tpu_port.v", "../../sim/tb_tiny_tpu.sv")
        Invoke-Checked "$VivadoBin/xelab.bat" @("tb_tiny_tpu", "-s", "tpu_test")
        Invoke-Checked "$VivadoBin/xsim.bat" @("tpu_test", "-runall")
        if (!(Select-String -Quiet -Path xsim.log -Pattern "^TINY_TPU_PASS ")) {
            throw "Simulation ended without the testbench pass marker"
        }
    } finally { Pop-Location }
}
if ($Mode -in "Build", "All") {
    Push-Location $work
    try { Invoke-Checked "$VivadoBin/vivado.bat" @("-mode", "batch", "-source", "../build.tcl", "-notrace") }
    finally { Pop-Location }
}
if ($Mode -in "Axi", "All") {
    Push-Location "$work/sim"
    try {
        $wrapper = "../p/build.gen/sources_1/bd/soc/ip/soc_tpu_mmio_0/sim/soc_tpu_mmio_0.vhd"
        if (!(Test-Path $wrapper)) { throw "Run -Mode Build first to generate the AXI controller" }
        Invoke-Checked "$VivadoBin/xvhdl.bat" @($wrapper)
        Invoke-Checked "$VivadoBin/xvlog.bat" @("-sv", "../../sim/tb_axi_port.sv")
        Invoke-Checked "$VivadoBin/xelab.bat" @("tb_axi_port", "-L", "axi_bram_ctrl_v4_1_14",
            "-L", "unisim", "-s", "axi_test")
        Invoke-Checked "$VivadoBin/xsim.bat" @("axi_test", "-runall", "-log", "axi_test.log")
        if (!(Select-String -Quiet -Path axi_test.log -Pattern "^TINY_TPU_AXI_PASS")) {
            throw "AXI integration simulation failed"
        }
    } finally { Pop-Location }
}
