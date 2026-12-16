// SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
`timescale 1ns/1ps
module counter2(input logic clk, rst_n, en, output logic [1:0] count);
  logic at_start = 1'b1;
  always_ff @(posedge clk) begin
    at_start <= 1'b0;
    if (!rst_n) count <= 2'd0;
`ifdef LOSE_HOLD
    else if (!en) count <= 2'd0;
`endif
`ifdef SATURATE
    else if (en && count != 2'd3) count <= count + 2'd1;
`else
    else if (en) count <= count + 2'd1;
`endif
  end
  as_initial_reset: assume property (@(posedge clk) !at_start || !rst_n);
  ap_reset: assert property (@(posedge clk) !rst_n |=> count == 2'd0);
  ap_count: assert property (@(posedge clk) rst_n && en |=> count == $past(count + 2'd1));
  ap_hold: assert property (@(posedge clk) rst_n && !en |=> count == $past(count));
  cp_wrap: cover property (@(posedge clk) rst_n && en && count == 2'd3);
  cp_hold: cover property (@(posedge clk) rst_n && !en && count == 2'd2);
  cp_flush: cover property (@(posedge clk) !at_start && !rst_n && count == 2'd1);
endmodule
