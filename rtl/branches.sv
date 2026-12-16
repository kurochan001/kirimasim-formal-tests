// SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
`timescale 1ns/1ps
module branch #(parameter bit BAD = 1'b0)
    (input logic clk, rst_n, d, output logic q);
  always_ff @(posedge clk) begin
    if (!rst_n) q <= 1'b0;
    else q <= BAD ? !d : d;
  end
  ap_sample: assert property (@(posedge clk) rst_n |=> q == $past(d));
  cp_high: cover property (@(posedge clk) rst_n && q);
endmodule

module branches(input logic clk, rst_n, a, b, output logic first, second);
  logic at_start = 1'b1;
  always_ff @(posedge clk) at_start <= 1'b0;
`ifdef LEFT_BAD
  branch #(.BAD(1'b1)) left(clk, rst_n, a, first);
`else
  branch left(clk, rst_n, a, first);
`endif
`ifdef RIGHT_BAD
  branch #(.BAD(1'b1)) right(clk, rst_n, b, second);
`else
  branch right(clk, rst_n, b, second);
`endif
  as_initial_reset: assume property (@(posedge clk) !at_start || !rst_n);
  ap_reset: assert property (@(posedge clk) !rst_n |=> !first && !second);
  cp_both: cover property (@(posedge clk) rst_n && first && second);
endmodule
