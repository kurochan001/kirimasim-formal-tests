// SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
`timescale 1ns/1ps
// Read control only. Accept AR when !queued, even while the first beat stalls.
module burst(input logic clk, rst_n, ar, arid, pair, rready,
             output logic rvalid, rid, rlast, queued, qid, qlast);
  logic at_start = 1'b1;
  always_ff @(posedge clk) begin
    at_start <= 1'b0;
    if (!rst_n) begin
      rvalid <= 1'b0; rid <= 1'b0; rlast <= 1'b0;
      queued <= 1'b0; qid <= 1'b0; qlast <= 1'b0;
    end else if (!rvalid || (rready && rlast)) begin
      if (queued) begin
        rvalid <= 1'b1;
`ifdef BAD_ID
        rid <= !qid;
`else
        rid <= qid;
`endif
        rlast <= qlast;
        queued <= 1'b0; qid <= 1'b0; qlast <= 1'b0;
      end else if (ar) begin
        rvalid <= 1'b1; rid <= arid;
`ifdef EARLY_LAST
        rlast <= 1'b1;
`else
        rlast <= !pair;
`endif
      end else begin
        rvalid <= 1'b0; rid <= 1'b0; rlast <= 1'b0;
      end
    end else begin
      if (rready) rlast <= 1'b1;
`ifdef FLIP_WAIT
      else rid <= !rid;
`endif
`ifdef OVERWRITE
      if (ar) begin
`elsif DROP_TAIL
      if (ar && !queued && !rready) begin
`else
      if (ar && !queued) begin
`endif
        queued <= 1'b1; qid <= arid; qlast <= !pair;
      end
    end
  end

  as_initial_reset: assume property (@(posedge clk) !at_start || !rst_n);
`ifdef HOLD_RESET
  as_lock: assume property (@(posedge clk) !rst_n);
`endif
  ap_reset: assert property (@(posedge clk) !rst_n |=>
    !rvalid && !rid && !rlast && !queued && !qid && !qlast);
  ap_count: assert property (@(posedge clk) rst_n |=>
    rvalid == $past(ar || queued || (rvalid && !(rready && rlast))) &&
    queued == $past(rvalid && !(rready && rlast) && (queued || ar)));
  ap_accept: assert property (@(posedge clk) rst_n && ar && !queued && (!rvalid || (rready && rlast)) |=>
    rid == $past(arid) && rlast == $past(!pair));
  ap_wait: assert property (@(posedge clk) rst_n && rvalid && !rready |=>
    rid == $past(rid) && rlast == $past(rlast));
  ap_beat: assert property (@(posedge clk) rst_n && rvalid && rready && !rlast |=>
    rid == $past(rid) && rlast);
  ap_enqueue: assert property (@(posedge clk) rst_n && ar && !queued && rvalid && !(rready && rlast) |=>
    qid == $past(arid) && qlast == $past(!pair));
  ap_retain: assert property (@(posedge clk) rst_n && queued && !(rready && rlast) |=>
    qid == $past(qid) && qlast == $past(qlast));
  ap_promote: assert property (@(posedge clk) rst_n && queued && rready && rlast |=>
    rid == $past(qid) && rlast == $past(qlast));

  cp_first: cover property (@(posedge clk) rst_n && rvalid && !rlast && rready);
  cp_wait_last: cover property (@(posedge clk) rst_n && rvalid && rlast && !rready);
  cp_two: cover property (@(posedge clk) rst_n && queued);
  cp_full: cover property (@(posedge clk) rst_n && queued && ar && !rready);
  cp_turn: cover property (@(posedge clk) rst_n && rvalid && rlast && rready && ar && !queued && arid != rid);
  cp_promote: cover property (@(posedge clk) rst_n && queued && rlast && rready && rid != qid);
  cp_overlap: cover property (@(posedge clk) rst_n && rvalid && !rlast && rready && ar && !queued && pair);
  cp_reset_two: cover property (@(posedge clk) !at_start && !rst_n && queued);
endmodule
