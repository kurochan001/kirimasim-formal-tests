// SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
`timescale 1ns/1ps
module prefix(input logic clk, rst_n, d, output logic first, second, third, q);
  logic at_start = 1'b1;
  always_ff @(posedge clk) begin
    // These markers advance even if the environment holds reset.
    at_start <= 1'b0;
    first <= 1'b1;
    second <= !at_start && first;
    third <= !at_start && second;
    if (!rst_n) q <= 1'b0;
`ifdef INVERT_DATA
    else q <= !d;
`else
    else q <= d;
`endif
  end

  as_initial_reset: assume property (@(posedge clk) !at_start || !rst_n);
`ifdef STOP_1
  as_limit: assume property (@(posedge clk) at_start || !first);
`elsif STOP_2
  as_limit: assume property (@(posedge clk) at_start || !second);
`elsif STOP_3
  as_limit: assume property (@(posedge clk) at_start || !third);
`endif
  ap_reset: assert property (@(posedge clk) !rst_n |=> !q);
  ap_data:  assert property (@(posedge clk) rst_n |=> q == $past(d));
  cp_initial: cover property (@(posedge clk) at_start && !rst_n);
  cp_start:   cover property (@(posedge clk) rst_n && first);
  cp_data:    cover property (@(posedge clk) rst_n && q);
  cp_end:     cover property (@(posedge clk) rst_n && third);
endmodule
