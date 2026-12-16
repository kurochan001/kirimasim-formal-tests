// SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
`timescale 1ns/1ps
// Acceptance is based on the pre-edge count. Full + pop + push is a read only.
module fifo_data(input logic clk, rst_n, push, pop, d,
                 output logic v0, v1, v2, d0, d1, d2, valid, data,
                 output logic flushed, seen1, seen2, seen3);
`ifdef ONE_SLOT
  `define FULL v0
`else
  `define FULL v2
`endif
  logic at_start = 1'b1;
  always_ff @(posedge clk) begin
    at_start <= 1'b0;
    if (at_start) flushed <= 1'b0;
    else if (!rst_n && v0) flushed <= 1'b1;
    if (!rst_n) begin
`ifdef IGNORE_FLUSH
      if (at_start || !v0) begin
`endif
        v0 <= 1'b0; v1 <= 1'b0; v2 <= 1'b0;
        d0 <= 1'b0; d1 <= 1'b0; d2 <= 1'b0;
        valid <= 1'b0; data <= 1'b0;
        seen1 <= 1'b0; seen2 <= 1'b0; seen3 <= 1'b0;
`ifdef IGNORE_FLUSH
      end
`endif
    end else begin
      valid <= pop && v0;
      if (pop && v0) begin
`ifdef FLIP_READ
        data <= !d0;
`elsif READ_SECOND
        if (v1) data <= d1;
        else data <= d0;
`else
        data <= d0;
`endif
        seen1 <= 1'b1; seen2 <= seen1; seen3 <= seen2;
        v0 <= v1; v1 <= v2; v2 <= 1'b0;
        d0 <= d1; d1 <= d2; d2 <= 1'b0;
      end
      // The write targets the first free position after any accepted read.
`ifdef ACCEPT_REPLACE
      if (push && (!`FULL || pop)) begin
`else
      if (push && !`FULL) begin
`endif
        if (!v0 || (pop && !v1)) begin
          v0 <= 1'b1; d0 <= d;
        end else if (!v1 || (pop && !v2)) begin
          v1 <= 1'b1; d1 <= d;
        end else begin
          v2 <= 1'b1; d2 <= d;
        end
      end
    end
  end

  as_initial_reset: assume property (@(posedge clk) !at_start || !rst_n);
`ifdef HOLD_RESET
  as_lock: assume property (@(posedge clk) !rst_n);
`endif
  ap_reset: assert property (@(posedge clk) !rst_n |=> !v0 && !v1 && !v2 && !valid && !data);
  ap_count: assert property (@(posedge clk) rst_n |=>
    v0 == $past((v0 && !pop) || v1 || (push && !`FULL)) &&
    v1 == $past((v1 && !pop) || v2 || (push && !`FULL && ((v0 && !pop) || v1))) &&
    v2 == $past(!pop && (v2 || (push && v1 && !`FULL))));
  ap_valid: assert property (@(posedge clk) rst_n |=> valid == $past(pop && v0));
  ap_hold: assert property (@(posedge clk) rst_n && !(pop && v0) |=> data == $past(data));
  ap_data: assert property (@(posedge clk) rst_n && pop && v0 |=> data == $past(d0));
  ap_shift: assert property (@(posedge clk) rst_n && pop && v1 |=>
    d0 == $past(d1) && ($past(!v2) || d1 == $past(d2)));
  ap_keep: assert property (@(posedge clk) rst_n && !pop |=>
    ($past(!v0) || d0 == $past(d0)) && ($past(!v1) || d1 == $past(d1)) &&
    ($past(!v2) || d2 == $past(d2)));
  ap_write: assert property (@(posedge clk) rst_n && push && !`FULL |=>
    (v2 && d2 == $past(d)) || (!v2 && v1 && d1 == $past(d)) ||
    (!v1 && v0 && d0 == $past(d)));

  cp_empty: cover property (@(posedge clk) rst_n && !v0);
  cp_full: cover property (@(posedge clk) rst_n && `FULL);
  cp_both: cover property (@(posedge clk) rst_n && push && pop);
  cp_flush: cover property (@(posedge clk) !at_start && !rst_n && v0);
  cp_after: cover property (@(posedge clk) rst_n && flushed && pop && v0);
  cp_repeat: cover property (@(posedge clk) rst_n && seen3 && pop && v0);
  `undef FULL
endmodule
