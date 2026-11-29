`timescale 1ns/1ps
// Exercise the same AXI BRAM Controller configuration generated in the overlay.
module tb_axi_port;
    bit clk, reset_n;
    always #10 clk = !clk;
    bit [13:0] awaddr, araddr;
    bit [31:0] wdata;
    bit [3:0] wstrb;
    bit awvalid, wvalid, bready, arvalid, rready;
    wire awready, wready, bvalid, arready, rvalid;
    wire [1:0] bresp, rresp;
    wire [31:0] rdata;
    wire core_clk, rst, en;
    wire [3:0] we;
    wire [13:0] addr;
    wire [31:0] din, dout;
    soc_tpu_mmio_0 bridge(
        .s_axi_aclk(clk), .s_axi_aresetn(reset_n),
        .s_axi_awaddr(awaddr), .s_axi_awprot(3'b0), .s_axi_awvalid(awvalid), .s_axi_awready(awready),
        .s_axi_wdata(wdata), .s_axi_wstrb(wstrb), .s_axi_wvalid(wvalid), .s_axi_wready(wready),
        .s_axi_bvalid(bvalid), .s_axi_bready(bready), .s_axi_bresp(bresp),
        .s_axi_araddr(araddr), .s_axi_arprot(3'b0), .s_axi_arvalid(arvalid), .s_axi_arready(arready),
        .s_axi_rdata(rdata), .s_axi_rvalid(rvalid), .s_axi_rready(rready), .s_axi_rresp(rresp),
        .bram_clk_a(core_clk), .bram_rst_a(rst), .bram_en_a(en), .bram_we_a(we),
        .bram_addr_a(addr), .bram_wrdata_a(din), .bram_rddata_a(dout)
    );
    tpu_port dut(.clk(core_clk), .rst(rst), .en(en), .we(we), .addr(addr), .din(din), .dout(dout));

    task automatic put(input int address, data, input bit [3:0] strobe = 4'hf);
        @(negedge clk);
        awaddr = address; wdata = data; wstrb = strobe;
        fork
            begin
                awvalid = 1;
                do @(posedge clk); while (!awready);
                @(negedge clk); awvalid = 0;
            end
            begin
                repeat (2) @(negedge clk);
                wvalid = 1;
                do @(posedge clk); while (!wready);
                @(negedge clk); wvalid = 0;
            end
        join
        bready = 1;
        do @(posedge clk); while (!bvalid);
        if (bresp !== 0) $fatal(1, "AXI write error");
        @(negedge clk); bready = 0;
    endtask

    task automatic check(input int address, expected);
        @(negedge clk); araddr = address; arvalid = 1;
        do @(posedge clk); while (!arready);
        @(negedge clk); arvalid = 0;
        do @(posedge clk); while (!rvalid);
        repeat (3) begin
            @(posedge clk);
            if (rvalid !== 1 || rdata !== expected || rresp !== 0)
                $fatal(1, "AXI read %h expected %h received %h", address, expected, rdata);
        end
        @(negedge clk); rready = 1;
        @(negedge clk); rready = 0;
    endtask
    initial begin
        repeat (12) @(negedge clk);
        reset_n = 1;
        repeat (12) @(negedge clk);
        check(16, 32'h54505531);
        put('h1000, 'h12345678);
        put('h1000, 3, 1);
        check('h1000, 'h12345603);
        put('h3000, 'hfe); // -2 * 3 + 9 = 3.
        put('h100, 9);
        put(4, 'h010101);
        put(8, 1);
        put(0, 1);
        repeat (80) @(posedge clk);
        check(0, 2);
        check('h2000, 3);
        $display("TINY_TPU_AXI_PASS");
        $finish;
    end
    initial begin
        #100000;
        $fatal(1, "AXI handshake timeout");
    end
endmodule
