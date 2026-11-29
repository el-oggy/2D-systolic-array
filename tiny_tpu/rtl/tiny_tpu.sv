`timescale 1ns/1ps
// Synchronous, one-cycle read port for the Xilinx AXI BRAM Controller.
// 16x16 hybrid systolic array (16 DSP48E1 + 240 LUT PEs) with 4x32-bit sub-banked scratchpads.
module tiny_tpu(
    input wire clk, rst, en,
    input wire [3:0] we,
    input wire [13:0] addr,
    input wire [31:0] din,
    output logic [31:0] dout
);
    localparam int TILE = 16;
    localparam int ACC_WIDTH = 22;
    localparam int DSP_PE_LIMIT = 16;

    typedef enum logic [1:0] {IDLE, CLEAR, FEED, EMIT} state_t;
    state_t state;
    wire busy = state != IDLE;
    logic done, error;
    logic [31:0] shape, quant, cycles;
    wire [7:0] m = shape[7:0], k = shape[15:8], n = shape[23:16];
    wire source_bank = shape[24];
    wire [1:0] mode = quant[25:24];
    logic [1:0] row_group, col_group;
    logic [6:0] tick;
    wire [4:0] emit_stage = tick[4:0] - 5'd4;
    wire [5:0] emit_col = {col_group, tick[3:0]};
    wire [5:0] store_col = {col_group, emit_stage[3:0]};
    wire store = state == EMIT && tick >= 4 && store_col < n;
    wire [7:0] a_fetch = {row_group, tick[5:0]};
    wire [7:0] b_fetch = {col_group, tick[5:0]};
    wire [7:0] dest = {row_group, store_col};
    wire [1:0] host_group = addr[11:10];
    wire [1:0] host_sub = addr[9:8];
    wire [5:0] host_word = addr[7:2];
    wire [7:0] host_index = {host_group, host_word};
    wire [1:0] page = addr[13:12];
    wire host_write = en && !busy && |we;
    wire [TILE*8-1:0] packed_result;

    logic [31:0] bank_sub_q [0:1][0:3];
    for (genvar bank = 0; bank < 2; bank++) begin : activation_ram
        wire is_source = source_bank == bank;
        wire [7:0] index = !busy ? host_index : is_source ? a_fetch : dest;
        for (genvar sub = 0; sub < 4; sub++) begin : subbank
            (* ram_style = "block" *) logic [31:0] words [0:255];
            wire [3:0] wr = busy ? {4{store && !is_source}} :
                                  (host_write && page == bank+1 && host_sub == sub ? we : 4'b0);
            wire [31:0] data = busy ? packed_result[sub*32+:32] : din;
            always_ff @(posedge clk) begin
                bank_sub_q[bank][sub] <= words[index];
                for (int byte_no = 0; byte_no < 4; byte_no++)
                    if (wr[byte_no]) words[index][byte_no*8+:8] <= data[byte_no*8+:8];
            end
        end
    end

    logic [31:0] weight_sub_q [0:3];
    wire [7:0] weight_index = busy ? b_fetch : host_index;
    for (genvar sub = 0; sub < 4; sub++) begin : weight_ram
        (* ram_style = "block" *) logic [31:0] words [0:255];
        always_ff @(posedge clk) begin
            weight_sub_q[sub] <= words[weight_index];
            for (int i = 0; i < 4; i++)
                if (host_write && page == 3 && host_sub == sub && we[i])
                    words[weight_index][i*8+:8] <= din[i*8+:8];
        end
    end

    logic [31:0] bias [0:63];
    wire bias_access = addr[13:8] == 1;
    logic [1:0] read_page, read_sub;
    logic [31:0] register_q;
    always_ff @(posedge clk) begin
        read_page <= page;
        read_sub <= host_sub;
        case (addr[13:2])
            0: register_q <= {29'b0, error, done, busy};
            1: register_q <= shape;
            2: register_q <= quant;
            3: register_q <= cycles;
            4: register_q <= 32'h54505531; // "TPU1"
            default: register_q <= bias_access ? bias[addr[7:2]] : 0;
        endcase
        for (int i = 0; i < 4; i++)
            if (host_write && bias_access && we[i])
                bias[addr[7:2]][i*8+:8] <= din[i*8+:8];
    end

    logic [31:0] read_value, held_value;
    logic port_enabled;
    always_comb case (read_page)
        0: read_value = register_q;
        1: read_value = bank_sub_q[0][read_sub];
        2: read_value = bank_sub_q[1][read_sub];
        3: read_value = weight_sub_q[read_sub];
    endcase
    always_ff @(posedge clk) begin
        port_enabled <= en;
        if (port_enabled) held_value <= read_value;
    end
    assign dout = port_enabled ? read_value : held_value;

    logic valid_input;
    wire [TILE*8-1:0] a_bus = {bank_sub_q[source_bank][3], bank_sub_q[source_bank][2],
                               bank_sub_q[source_bank][1], bank_sub_q[source_bank][0]};
    wire [TILE*8-1:0] b_bus = {weight_sub_q[3], weight_sub_q[2], weight_sub_q[1], weight_sub_q[0]};
    wire [TILE*8-1:0] a_word = valid_input ? a_bus : '0;
    wire [TILE*8-1:0] b_word = valid_input ? b_bus : '0;
    wire signed [7:0] west [0:TILE-1], north [0:TILE-1];
    wire signed [ACC_WIDTH-1:0] acc [0:TILE-1][0:TILE-1];
    wire mask [0:TILE-1][0:TILE-1];
    for (genvar lane = 0; lane < TILE; lane++) begin : wavefront
        // Delay boundary lane j by j clocks so matching K terms meet at each PE.
        wire [7:0] a_pipe [0:lane], b_pipe [0:lane];
        assign a_pipe[0] = a_word[lane*8+:8];
        assign b_pipe[0] = b_word[lane*8+:8];
        for (genvar j = 0; j < lane; j++) begin : delay_stage
            logic [7:0] a_delay, b_delay;
            always_ff @(posedge clk) begin
                a_delay <= a_pipe[j];
                b_delay <= b_pipe[j];
            end
            assign a_pipe[j+1] = a_delay;
            assign b_pipe[j+1] = b_delay;
        end
        assign west[lane] = a_pipe[lane];
        assign north[lane] = b_pipe[lane];
        for (genvar c = 0; c < TILE; c++) assign mask[lane][c] = 1'b1;
        wire signed [7:0] quantized;
        tpu_activation_unit #(.ACC_WIDTH(ACC_WIDTH)) post(
            .clk(clk), .acc(acc[lane][tick[3:0]]), .bias(bias[emit_col]),
            .mode(mode), .multiplier(quant[15:0]), .shift(quant[21:16]), .result(quantized)
        );
        assign packed_result[lane*8+:8] = row_group*TILE + lane < m ? quantized : 8'd0;
    end
    systolic_array #(.ARRAY_ROWS(TILE), .ARRAY_COLS(TILE), .ACC_WIDTH(ACC_WIDTH),
                     .MAC_IMPL("HYBRID"), .DSP_PE_LIMIT(DSP_PE_LIMIT),
                     .MASK_AT_INGRESS(1), .TRACK_OVERFLOW(0), .SKIP_ZERO(1)) mesh(
        .clk(clk), .rst_n(!rst), .clr_acc(state == CLEAR), .array_en(state == FEED),
        .active_mask(mask), .a_in(west), .b_in(north), .c_out(acc), .overflow()
    );

    always_ff @(posedge clk) begin
        valid_input <= state == FEED && tick < k;
        if (rst) begin
            state <= IDLE;
            shape <= 0;
            quant <= 1;
            done <= 0;
            error <= 0;
            cycles <= 0;
            valid_input <= 0;
            tick <= 0;
            row_group <= 0;
            col_group <= 0;
        end else begin
            if (busy) cycles <= cycles + 1'b1;
            case (state)
                IDLE: if (host_write) begin
                    for (int i = 0; i < 4; i++) begin
                        if (addr[13:2] == 1 && we[i]) shape[i*8+:8] <= din[i*8+:8];
                        if (addr[13:2] == 2 && we[i]) quant[i*8+:8] <= din[i*8+:8];
                    end
                    if (addr[13:2] == 0 && we[0] && din[0]) begin
                        done <= 0;
                        error <= 0;
                        cycles <= 0;
                        row_group <= 0;
                        col_group <= 0;
                        if (m < 1 || m > 64 || k < 1 || k > 64 ||
                            n < 1 || n > 64 || mode == 3) error <= 1;
                        else state <= CLEAR;
                    end
                end
                CLEAR: begin
                    tick <= 0;
                    state <= FEED;
                end
                FEED: begin
                    tick <= tick + 1'b1;
                    if (tick == k + 30) begin
                        tick <= 0;
                        state <= EMIT;
                    end
                end
                EMIT: begin
                    tick <= tick + 1'b1;
                    if (tick == 19) begin
                        state <= CLEAR;
                        if (col_group * TILE + TILE < n) col_group <= col_group + 1'b1;
                        else begin
                            col_group <= 0;
                            if (row_group * TILE + TILE < m) row_group <= row_group + 1'b1;
                            else begin
                                done <= 1;
                                state <= IDLE;
                            end
                        end
                    end
                end
            endcase
        end
    end
endmodule
