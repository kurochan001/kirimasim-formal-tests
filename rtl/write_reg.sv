// SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
`timescale 1ns/1ps
module write_reg(input logic clk, rst_n, en, d, output logic q);
  logic at_start = 1'b1;
  always_ff @(posedge clk) begin
    at_start <= 1'b0;
    // The last enabled assignment wins, including during the first reset.
`ifdef WRITE_LAST
    if (!rst_n) q <= 1'b0;
    if (en) q <= d;
`else
    if (en) q <= d;
`ifdef LOSE_HOLD
    else q <= 1'b0;
`endif
    if (!rst_n) q <= 1'b0;
`endif
  end

  as_initial_reset: assume property (@(posedge clk) !at_start || !rst_n);
`ifndef COVER_ONLY
  ap_reset: assert property (@(posedge clk) !rst_n |=> !q);
  ap_write: assert property (@(posedge clk) rst_n && en |=> q == $past(d));
  ap_hold:  assert property (@(posedge clk) rst_n && !en |=> q == $past(q));
`endif
  cp_collision: cover property (@(posedge clk) !rst_n && en && d);
  cp_rereset:   cover property (@(posedge clk) !at_start && !rst_n && q);
endmodule
