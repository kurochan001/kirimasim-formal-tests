// SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
`timescale 1ns/1ps
module rise_detector(input logic clk, rst_n, level, output logic prev, pulse);
  logic at_start = 1'b1;
  always_ff @(posedge clk) begin
    at_start <= 1'b0;
    if (!rst_n) begin
      prev <= 1'b0;
`ifdef MISS_RERESET
      if (at_start) pulse <= 1'b0;
`else
      pulse <= 1'b0;
`endif
    end else begin
      prev <= level;
`ifdef REPEAT_HIGH
      pulse <= level;
`elsif MISS_RISE
      pulse <= 1'b0;
`else
      // Both RHS expressions read the pre-edge frame.
      pulse <= level && !prev;
`endif
    end
  end

  as_initial_reset: assume property (@(posedge clk) !at_start || !rst_n);
  ap_reset:  assert property (@(posedge clk) !rst_n |=> !prev && !pulse);
  ap_sample: assert property (@(posedge clk) rst_n |=> prev == $past(level));
  ap_rise:   assert property (@(posedge clk) rst_n && level && !prev |=> pulse);
  ap_quiet:  assert property (@(posedge clk) rst_n && (!level || prev) |=> !pulse);
  cp_high:   cover property (@(posedge clk) rst_n && prev && level);
  cp_flush:  cover property (@(posedge clk) !rst_n && pulse && !at_start);
endmodule
