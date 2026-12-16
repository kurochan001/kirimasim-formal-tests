// SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
`timescale 1ns/1ps
module sign_extend(input logic clk, rst_n, input logic signed [1:0] d, output logic signed [2:0] q);
  logic at_start = 1'b1;
  always_ff @(posedge clk) begin
    at_start <= 1'b0;
    if (!rst_n) q <= 3'd0;
`ifdef ZERO_EXTEND
    else q <= {1'b0, d};
`else
    else q <= d;
`endif
  end
  as_initial_reset: assume property (@(posedge clk) !at_start || !rst_n);
  ap_reset: assert property (@(posedge clk) !rst_n |=> q == 3'd0);
  ap_sign: assert property (@(posedge clk) rst_n |=> q == $past({d[1], d}));
  cp_min: cover property (@(posedge clk) rst_n && d == 2'b10);
  cp_max: cover property (@(posedge clk) rst_n && d == 2'b01);
  cp_negative: cover property (@(posedge clk) rst_n && q < 3'sd0);
endmodule
