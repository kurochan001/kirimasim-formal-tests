// SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
`timescale 1ns/1ps
// A one-step inductive check can start from 10 and fail on 11.
// No transition of the control circuit produces 10 after reset.
module guard(input logic clk, rst_n, sel, output logic hi, lo);
  logic at_start = 1'b1;
  always_ff @(posedge clk) begin
    at_start <= 1'b0;
    if (!rst_n) begin
      hi <= 1'b0;
      lo <= 1'b0;
    end else begin
`ifdef ESCAPE
      hi <= hi || (lo && sel);
`else
      hi <= hi;
`endif
      lo <= hi || sel;
    end
  end
  as_initial_reset: assume property (@(posedge clk) !at_start || !rst_n);
  ap_safe: assert property (@(posedge clk) 1'b1 |=> !hi || !lo);
endmodule
