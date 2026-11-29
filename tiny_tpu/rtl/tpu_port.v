`timescale 1ns/1ps
module tpu_port(
    (* X_INTERFACE_PARAMETER = "XIL_INTERFACENAME MEM, MASTER_TYPE BRAM_CTRL, MEM_SIZE 16384, MEM_WIDTH 32, READ_WRITE_MODE READ_WRITE" *)
    (* X_INTERFACE_INFO = "xilinx.com:interface:bram:1.0 MEM CLK" *) input clk,
    (* X_INTERFACE_INFO = "xilinx.com:interface:bram:1.0 MEM RST" *) input rst,
    (* X_INTERFACE_INFO = "xilinx.com:interface:bram:1.0 MEM EN" *) input en,
    (* X_INTERFACE_INFO = "xilinx.com:interface:bram:1.0 MEM WE" *) input [3:0] we,
    (* X_INTERFACE_INFO = "xilinx.com:interface:bram:1.0 MEM ADDR" *) input [13:0] addr,
    (* X_INTERFACE_INFO = "xilinx.com:interface:bram:1.0 MEM DIN" *) input [31:0] din,
    (* X_INTERFACE_INFO = "xilinx.com:interface:bram:1.0 MEM DOUT" *) output [31:0] dout
);
    tiny_tpu core(.clk(clk), .rst(rst), .en(en), .we(we), .addr(addr), .din(din), .dout(dout));
endmodule
