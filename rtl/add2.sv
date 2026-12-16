// SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
`timescale 1ns/1ps
module add2(input logic clk, rst_n, input logic [1:0] a, b, output logic [1:0] sum);
  logic at_start = 1'b1;
  always_ff @(posedge clk) begin
    at_start <= 1'b0;
    if (!rst_n) sum <= 2'd0;
`ifdef DROP_CARRY
    else sum <= a ^ b;
`else
    else sum <= a + b;
`endif
  end
  as_initial_reset: assume property (@(posedge clk) !at_start || !rst_n);
  ap_reset: assert property (@(posedge clk) !rst_n |=> sum == 2'd0);
  ap_add: assert property (@(posedge clk) rst_n |=> sum == $past(a + b));
  cp_wrap: cover property (@(posedge clk) rst_n && a == 2'd3 && b == 2'd1);
  cp_order: cover property (@(posedge clk) rst_n && a == 2'd1 && b == 2'd2);
endmodule
