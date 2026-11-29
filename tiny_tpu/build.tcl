# Run from a dedicated build directory. Keep all generated IP below it.
set src [file dirname [file normalize [info script]]]
set mesh [file join $src .. boards pynq_z2 src]
set part xc7z020clg400-1
create_project -force build [pwd]/p -part $part
add_files -norecurse [list $mesh/pe_mac.sv $mesh/systolic_array.sv {*}[glob $src/rtl/*]]
update_compile_order -fileset sources_1
create_bd_design soc
set ps [create_bd_cell -type ip -vlnv xilinx.com:ip:processing_system7:* ps7]
set_property -dict [list CONFIG.PCW_USE_M_AXI_GP0 1 CONFIG.PCW_CRYSTAL_PERIPHERAL_FREQMHZ 50 \
    CONFIG.PCW_FPGA0_PERIPHERAL_FREQMHZ 50 CONFIG.PCW_UIPARAM_DDR_BUS_WIDTH {16 Bit} \
    CONFIG.PCW_UIPARAM_DDR_FREQ_MHZ 525 CONFIG.PCW_PRESET_BANK0_VOLTAGE {LVCMOS 3.3V} \
    CONFIG.PCW_UIPARAM_DDR_PARTNO {MT41K256M16 RE-125} CONFIG.PCW_PRESET_BANK1_VOLTAGE {LVCMOS 1.8V}] $ps
make_bd_intf_pins_external [get_bd_intf_pins ps7/DDR]
make_bd_intf_pins_external [get_bd_intf_pins ps7/FIXED_IO]
create_bd_cell -type ip -vlnv xilinx.com:ip:axi_protocol_converter:* bridge
set ctrl [create_bd_cell -type ip -vlnv xilinx.com:ip:axi_bram_ctrl:* tpu_mmio]
set_property -dict [list CONFIG.SINGLE_PORT_BRAM 1 CONFIG.PROTOCOL AXI4LITE] $ctrl
create_bd_cell -type module -reference tpu_port tensor
connect_bd_intf_net [get_bd_intf_pins ps7/M_AXI_GP0] [get_bd_intf_pins bridge/S_AXI]
connect_bd_intf_net [get_bd_intf_pins bridge/M_AXI] [get_bd_intf_pins tpu_mmio/S_AXI]
connect_bd_intf_net [get_bd_intf_pins tpu_mmio/BRAM_PORTA] [get_bd_intf_pins tensor/MEM]
connect_bd_net [get_bd_pins ps7/FCLK_CLK0] [get_bd_pins ps7/M_AXI_GP0_ACLK] \
    [get_bd_pins bridge/aclk] [get_bd_pins tpu_mmio/s_axi_aclk]
set reset [create_bd_cell -type ip -vlnv xilinx.com:ip:proc_sys_reset:* reset]
connect_bd_net [get_bd_pins ps7/FCLK_CLK0] [get_bd_pins reset/slowest_sync_clk]
connect_bd_net [get_bd_pins ps7/FCLK_RESET0_N] [get_bd_pins reset/ext_reset_in]
connect_bd_net [get_bd_pins reset/peripheral_aresetn] [get_bd_pins bridge/aresetn] [get_bd_pins tpu_mmio/s_axi_aresetn]
assign_bd_address -offset 0x40000000 -range 16K -target_address_space [get_bd_addr_spaces ps7/Data] [get_bd_addr_segs tpu_mmio/S_AXI/*]
validate_bd_design
save_bd_design
set bd [get_files soc.bd]
set_property synth_checkpoint_mode None $bd
generate_target all $bd
add_files -norecurse [make_wrapper -files $bd -top]
set_property top soc_wrapper [current_fileset]
synth_design -top soc_wrapper -part $part
opt_design
place_design
route_design
set out [file join $src overlay]
file mkdir $out
report_timing_summary -file $out/timing.rpt
report_utilization -file $out/utilization.rpt
report_drc -file $out/drc.rpt
foreach type {max min} {
    set path [get_timing_paths -delay_type $type -max_paths 1]
    if {![llength $path] || [get_property SLACK $path] < 0} {error "Routed $type timing check failed"}
}
write_bitstream -force $out/tiny_tpu.bit
set hwh [glob [pwd]/p/build.gen/sources_1/bd/soc/hw_handoff/soc.hwh]
file copy -force [lindex $hwh 0] $out/tiny_tpu.hwh
puts "TINY TPU OVERLAY BUILT"
