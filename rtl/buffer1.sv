// SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
`timescale 1ns/1ps
module buffer1(input logic clk, rst_n, push, pop, output logic valid);
  logic at_start = 1'b1;
  always_ff @(posedge clk) begin
    at_start <= 1'b0;
    if (!rst_n) valid <= 1'b0;
`ifdef DROP_STALL
    else valid <= push;
`else
    else valid <= push || (valid && !pop);
`endif
  end
  as_initial_reset: assume property (@(posedge clk) !at_start || !rst_n);
  ap_reset: assert property (@(posedge clk) !rst_n |=> !valid);
  ap_enqueue: assert property (@(posedge clk) rst_n && push |=> valid);
  ap_stall: assert property (@(posedge clk) rst_n && valid && !pop |=> valid);
  ap_pop: assert property (@(posedge clk) rst_n && !push && pop |=> !valid);
  cp_stall: cover property (@(posedge clk) rst_n && valid && !pop && !push);
endmodule
