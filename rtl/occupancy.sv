// SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
`timescale 1ns/1ps
module occupancy(input logic clk, rst_n, push, pop, output logic [1:0] used);
`ifdef ONE_SLOT
  localparam logic [1:0] LIMIT = 2'd1;
`else
  localparam logic [1:0] LIMIT = 2'd3;
`endif
  logic at_start = 1'b1;
  // A full FIFO accepts a replacement. An empty FIFO cannot pop the new item.
  always_ff @(posedge clk) begin
    at_start <= 1'b0;
    if (!rst_n) used <= 2'd0;
`ifdef OVERFILL
    else if (push && !pop) used <= used + 2'd1;
`else
    else if (push && !pop && used < LIMIT) used <= used + 2'd1;
`endif
    else if (pop && !push && used != 2'd0) used <= used - 2'd1;
    else if (pop && push && used == 2'd0) used <= 2'd1;
`ifdef DROP_SWAP
    else if (pop && push && used == LIMIT) used <= used - 2'd1;
`endif
  end
  as_initial_reset: assume property (@(posedge clk) !at_start || !rst_n);
  ap_reset: assert property (@(posedge clk) !rst_n |=> used == 2'd0);
  ap_full: assert property (@(posedge clk) rst_n && used == LIMIT && push && !pop |=> used == LIMIT);
  ap_empty: assert property (@(posedge clk) rst_n && used == 2'd0 && pop && !push |=> used == 2'd0);
  ap_fill: assert property (@(posedge clk)
    rst_n && push && !pop && used < LIMIT |=> used == $past(used + 2'd1));
  ap_drain: assert property (@(posedge clk)
    rst_n && !push && pop && used != 2'd0 |=> used == $past(used - 2'd1));
  ap_idle: assert property (@(posedge clk) rst_n && !push && !pop |=> used == $past(used));
  ap_first: assert property (@(posedge clk) rst_n && push && pop && used == 2'd0 |=> used == 2'd1);
  ap_both: assert property (@(posedge clk) rst_n && push && pop && used != 2'd0 |=> used == $past(used));
  cp_full: cover property (@(posedge clk) rst_n && push && !pop && used == LIMIT);
  cp_swap: cover property (@(posedge clk) rst_n && push && pop && used == LIMIT);
  cp_flush: cover property (@(posedge clk) !at_start && !rst_n && used == LIMIT);
  cp_empty: cover property (@(posedge clk) rst_n && !push && pop && used == 2'd0);
  cp_drain: cover property (@(posedge clk) rst_n && !push && pop && used == LIMIT);
endmodule
