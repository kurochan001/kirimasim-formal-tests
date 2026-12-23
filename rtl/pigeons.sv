// SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
`timescale 1ns/1ps
// Twelve pigeons cannot each take one of eleven holes without sharing.
// The rule is easy to state, but costly for a SAT-based search to confirm.
module pigeons(
  input logic clk, rst_n, go,
  input logic [131:0] seat, // seat[11*p + h] puts pigeon p in hole h.
  output logic busy, full
);
  logic at_start = 1'b1;
  logic placed;

  always_comb begin
    placed = 1'b1;
    for (int p = 0; p < 12; p++) begin
      placed = placed && |seat[11*p +: 11];
      for (int other = 0; other < p; other++)
        placed = placed && !(|(seat[11*p +: 11] & seat[11*other +: 11]));
    end
  end

  always_ff @(posedge clk) begin
    at_start <= 1'b0;
    if (!rst_n) begin
      busy <= 1'b0;
      full <= 1'b0;
    end else begin
`ifdef STUCK_BUSY
      busy <= 1'b1;
`else
      busy <= go;
`endif
      full <= busy && placed;
    end
  end

  as_initial_reset: assume property (@(posedge clk) !at_start || !rst_n);
  ap_reset: assert property (@(posedge clk) !rst_n |=> !busy && !full);
  ap_busy: assert property (@(posedge clk) rst_n |=> busy == $past(go));
  ap_fit: assert property (@(posedge clk) rst_n && busy |=> !full);
  cp_busy: cover property (@(posedge clk) rst_n && busy);
endmodule
