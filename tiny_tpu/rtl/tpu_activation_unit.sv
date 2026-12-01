`timescale 1ns/1ps
// Configuration is held for the entire layer. Floor division is intentional.
module tpu_activation_unit #(
    parameter int ACC_WIDTH = 22
)(
    input wire clk,
    input wire signed [ACC_WIDTH-1:0] acc,
    input wire signed [31:0] bias,
    input wire [1:0] mode,
    input wire [15:0] multiplier,
    input wire [5:0] shift,
    output logic signed [7:0] result
);
    logic signed [32:0] biased, activated;
    logic signed [49:0] product;
    wire signed [49:0] scaled = product >>> shift;
    always_ff @(posedge clk) begin
        biased <= acc + bias;
        case (mode)
            1: activated <= biased < 0 ? '0 : biased;
            2: activated <= biased < 0 ? biased >>> 3 : biased;
            default: activated <= biased;
        endcase
        product <= activated * $signed({1'b0, multiplier});
        if (scaled > 127) result <= 8'sd127;
        else if (scaled < -128) result <= 8'sh80;
        else result <= scaled[7:0];
    end
endmodule
