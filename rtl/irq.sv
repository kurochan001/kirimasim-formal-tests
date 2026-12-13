// SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
`timescale 1ns/1ps
module irq(input logic clk, rst_n, event_i, w1c, output logic pending);
  always_ff @(posedge clk) begin
    if (!rst_n) pending <= 1'b0;
`ifdef CLEAR_FIRST
    else pending <= (pending || event_i) && !w1c;
`else
    else pending <= event_i || (pending && !w1c);
`endif
  end

  ap_reset: assert property (@(posedge clk) !rst_n |=> !pending);
  ap_set:   assert property (@(posedge clk) rst_n && event_i |=> pending);
  ap_clear: assert property (@(posedge clk)
    rst_n && !event_i && w1c |=> !pending);
  ap_hold:  assert property (@(posedge clk)
    rst_n && !event_i && !w1c |=> pending == $past(pending));
  cp_both:  cover property (@(posedge clk) rst_n && event_i && w1c);
`ifdef EXCLUDE_BOTH
  as_mutex: assume property (@(posedge clk) !(rst_n && event_i && w1c));
`endif
`ifdef HOLD_RESET
  as_lock:  assume property (@(posedge clk) !rst_n);
`endif
`ifdef CONTRADICT
  as_no_reset: assume property (@(posedge clk) rst_n);
`endif

  reg at_start = 1'b1;
  always @(posedge clk) at_start <= 1'b0;
  as_initial_reset: assume property (@(posedge clk) !at_start || !rst_n);
endmodule
