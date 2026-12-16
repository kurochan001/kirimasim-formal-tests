// SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
`timescale 1ns/1ps
// One fixed address, one data bit and one strobe. Each direction accepts
// one transaction at a time. A request presented while busy is ignored.
module lite(input logic clk, rst_n, aw, w, wd, strobe, bready, ar, rready,
            output logic have_a, have_w, payload, mask, stored, bvalid,
            pending, rdata, rvalid, b1, b2, r1, r2);
  logic at_start = 1'b1;
`ifdef DELAY2
  `define WR_DUE (have_a && have_w && b2)
  `define RD_DUE (pending && r2)
`else
  `define WR_DUE (have_a && have_w)
  `define RD_DUE pending
`endif

  always_ff @(posedge clk) begin
    at_start <= 1'b0;
    if (!rst_n) begin
      have_a <= 1'b0; have_w <= 1'b0; payload <= 1'b0; mask <= 1'b0;
      stored <= 1'b0; bvalid <= 1'b0; b1 <= 1'b0; b2 <= 1'b0;
      pending <= 1'b0; rdata <= 1'b0; rvalid <= 1'b0; r1 <= 1'b0; r2 <= 1'b0;
    end else begin
      if (bvalid) begin
`ifdef DROP_B
        bvalid <= 1'b0;
`else
        if (bready) bvalid <= 1'b0;
`endif
      end else if (have_a && have_w) begin
`ifdef DELAY2
        if (!b2) begin
          b1 <= 1'b1; b2 <= b1;
        end else begin
`endif
          have_a <= 1'b0; have_w <= 1'b0; bvalid <= 1'b1;
          payload <= 1'b0; mask <= 1'b0; b1 <= 1'b0; b2 <= 1'b0;
`ifdef LIVE_DATA
          if (mask) stored <= wd;
`elsif IGNORE_MASK
          stored <= payload;
`else
          if (mask) stored <= payload;
`endif
`ifdef DELAY2
        end
`endif
      end else begin
        if (aw) have_a <= 1'b1;
        if (w && !have_w) begin
          have_w <= 1'b1; payload <= wd; mask <= strobe;
        end
      end

      if (rvalid) begin
        if (rready) begin
          rvalid <= 1'b0; rdata <= 1'b0;
        end
`ifdef LIVE_READ
        else rdata <= stored;
`endif
      end else if (pending) begin
`ifdef DELAY2
        if (!r2) begin
          r1 <= 1'b1; r2 <= r1;
        end else begin
`endif
          pending <= 1'b0; rvalid <= 1'b1; r1 <= 1'b0; r2 <= 1'b0;
`ifdef DELAY2
        end
`endif
      end else if (ar) begin
        pending <= 1'b1;
`ifdef BYPASS
        if (`WR_DUE && mask) rdata <= payload;
        else rdata <= stored;
`else
        rdata <= stored;
`endif
      end
    end
  end

  as_initial_reset: assume property (@(posedge clk) !at_start || !rst_n);
`ifdef HOLD_RESET
  as_lock: assume property (@(posedge clk) !rst_n);
`endif
  ap_reset: assert property (@(posedge clk) !rst_n |=>
    !have_a && !have_w && !payload && !mask && !stored && !bvalid &&
    !pending && !rdata && !rvalid && !b1 && !b2 && !r1 && !r2);
  ap_pair: assert property (@(posedge clk) rst_n |=>
    have_a == $past(!bvalid && !`WR_DUE && (have_a || aw)) &&
    have_w == $past(!bvalid && !`WR_DUE && (have_w || w)));
  ap_latch: assert property (@(posedge clk) rst_n && !bvalid && !have_w && w |=>
    payload == $past(wd) && mask == $past(strobe));
  ap_retain: assert property (@(posedge clk) rst_n && have_w && !`WR_DUE |=>
    payload == $past(payload) && mask == $past(mask));
  ap_bvalid: assert property (@(posedge clk) rst_n |=> bvalid == $past(`WR_DUE || (bvalid && !bready)));
  ap_write: assert property (@(posedge clk) rst_n && `WR_DUE && mask |=> stored == $past(payload));
  ap_keep: assert property (@(posedge clk) rst_n && !(`WR_DUE && mask) |=> stored == $past(stored));
  ap_pending: assert property (@(posedge clk) rst_n |=> pending == $past(!rvalid && !`RD_DUE && (pending || ar)));
  ap_rvalid: assert property (@(posedge clk) rst_n |=> rvalid == $past(`RD_DUE || (rvalid && !rready)));
  ap_snapshot: assert property (@(posedge clk) rst_n && ar && !pending && !rvalid |=> rdata == $past(stored));
  ap_stable: assert property (@(posedge clk) rst_n && (pending || (rvalid && !rready)) |=> rdata == $past(rdata));
`ifdef DELAY2
  ap_delay: assert property (@(posedge clk) rst_n |=>
    b1 == $past(have_a && have_w && !b2) && b2 == $past(b1 && !b2) &&
    r1 == $past(pending && !r2) && r2 == $past(r1 && !r2));
`else
  ap_delay: assert property (@(posedge clk) rst_n |=> !b1 && !b2 && !r1 && !r2);
`endif
  cp_aw_first: cover property (@(posedge clk) rst_n && have_a && !have_w && w);
  cp_w_first: cover property (@(posedge clk) rst_n && have_w && !have_a && aw);
  cp_together: cover property (@(posedge clk) rst_n && !have_a && !have_w && !bvalid && aw && w);
  cp_no_write: cover property (@(posedge clk) rst_n && `WR_DUE && !mask && stored != payload);
  cp_b_wait: cover property (@(posedge clk) rst_n && bvalid && !bready);
  cp_r_wait: cover property (@(posedge clk) rst_n && rvalid && !rready);
  cp_conflict: cover property (@(posedge clk) rst_n && `WR_DUE && mask && stored != payload &&
    ar && !pending && !rvalid);
  cp_during_read: cover property (@(posedge clk) rst_n && `WR_DUE && mask && rvalid && !rready && rdata != payload);
  cp_reset_half: cover property (@(posedge clk) !at_start && !rst_n && have_a != have_w);
  cp_reset_both: cover property (@(posedge clk) !at_start && !rst_n && bvalid && rvalid);
endmodule
