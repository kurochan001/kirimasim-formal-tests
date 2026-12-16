// SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
`timescale 1ns/1ps
module boot(input logic clk, rst_n, en, d, output logic q, valid);
  // Only this flag is initialized. All four power-up states of (q, valid) are legal.
  logic at_start = 1'b1;
  always_ff @(posedge clk) begin
    at_start <= 1'b0;
    if (!rst_n) begin
`ifdef KEEP_FULL
      if (!(q && valid)) begin
        q <= 1'b0;
        valid <= 1'b0;
      end
`elsif FIRST_ONLY
      if (at_start) begin
        q <= 1'b0;
        valid <= 1'b0;
      end
`else
`ifndef KEEP_Q
      q <= 1'b0;
`endif
`ifndef KEEP_VALID
      valid <= 1'b0;
`endif
`endif
    end else if (en) begin
      q <= d;
      valid <= 1'b1;
    end
  end

  as_initial_reset: assume property (@(posedge clk) !at_start || !rst_n);
  ap_q:     assert property (@(posedge clk) !rst_n |=> !q);
  ap_valid: assert property (@(posedge clk) !rst_n |=> !valid);
  ap_load:  assert property (@(posedge clk) rst_n && en |=> valid && q == $past(d));
  ap_hold:  assert property (@(posedge clk) rst_n && !en |=> valid == $past(valid) && q == $past(q));
  cp_00: cover property (@(posedge clk) at_start && !q && !valid);
  cp_01: cover property (@(posedge clk) at_start && !q &&  valid);
  cp_10: cover property (@(posedge clk) at_start &&  q && !valid);
  cp_11: cover property (@(posedge clk) at_start &&  q &&  valid);
  cp_rereset: cover property (@(posedge clk) !at_start && !rst_n && valid && q);
endmodule
