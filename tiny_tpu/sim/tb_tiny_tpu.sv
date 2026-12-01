`timescale 1ns/1ps
module tb_tiny_tpu;
    bit clk, rst = 1, en;
    logic [3:0] we;
    logic [13:0] addr;
    logic [31:0] din;
    wire [31:0] dout;
    always #5 clk = !clk;
    tpu_port dut(.*);
    integer fd, fields, line_no = 0, wait_cycles, checked = 0;
    reg [7:0] op;
    reg [13:0] target;
    reg [31:0] value;
    initial begin
        repeat (5) @(negedge clk);
        rst = 0;
        fd = $fopen("vectors.txt", "r");
        if (!fd) $fatal(1, "Missing vectors.txt");
        while (!$feof(fd)) begin
            fields = $fscanf(fd, "%s %h %h", op, target, value);
            if (fields == 3) begin
                line_no++;
                en = 1;
                addr = target;
                din = value;
                we = op == "W" ? 15 : op == "B" ? 2 : 0;
                @(negedge clk);
                if (op == "P") begin
                    wait_cycles = 0;
                    while (dout === 1 && wait_cycles < 25000) begin
                        @(negedge clk);
                        wait_cycles++;
                    end
                end
                if (op == "R" || op == "P") begin
                    checked++;
                    if (dout !== value)
                        $fatal(1, "Line %0d addr %h expected %h got %h", line_no, addr, value, dout);
                end
                // Deassert the BRAM port between host accesses.
                en = 0;
                addr = '1;
                we = 0;
                @(negedge clk);
                if (op == "R" && dout !== value) $fatal(1, "BRAM output hold failed");
            end else if (!$feof(fd)) $fatal(1, "Malformed trace");
        end
        if (checked < 1000) $fatal(1, "Incomplete trace");
        $display("TINY_TPU_PASS %0d transactions, %0d checked reads", line_no, checked);
        $finish;
    end
endmodule
