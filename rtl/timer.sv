// SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
`timescale 1ns/1ps
module timer(input logic clk, rst_n, output logic q0, q1, q2, q3, q4, q5, q6, q7);
  // q0 is the least significant bit. Expose only scalar ports.
  logic at_start = 1'b1;
  always_ff @(posedge clk) begin
    at_start <= 1'b0;
    if (!rst_n) begin
      q0 <= 1'b0;
      q1 <= 1'b0;
      q2 <= 1'b0;
      q3 <= 1'b0;
      q4 <= 1'b0;
      q5 <= 1'b0;
      q6 <= 1'b0;
      q7 <= 1'b0;
    end else begin
      q0 <= !q0;
      if (q0) q1 <= !q1;
      if (q0 && q1) q2 <= !q2;
      if (q0 && q1 && q2) q3 <= !q3;
      if (q0 && q1 && q2 && q3) q4 <= !q4;
      if (q0 && q1 && q2 && q3 && q4) q5 <= !q5;
      if (q0 && q1 && q2 && q3 && q4 && q5) q6 <= !q6;
      if (q0 && q1 && q2 && q3 && q4 && q5 && q6) q7 <= !q7;
`ifdef SKIP_LAST
      // At count 253, the later assignment skips 254 and produces 255.
      if (q0 && !q1 && q2 && q3 && q4 && q5 && q6 && q7) q0 <= 1'b1;
`endif
    end
  end

  as_initial_reset: assume property (@(posedge clk) !at_start || !rst_n);
  ap_reset: assert property (@(posedge clk) !rst_n |=> !q0 && !q1 && !q2 && !q3 && !q4 && !q5 && !q6 && !q7);
  // The earliest trigger is sample 254. Only depth 256 observes the result.
  ap_last: assert property (@(posedge clk) rst_n && q0 && !q1 && q2 && q3 && q4 && q5 && q6 && q7
                            |=> !q0 && q1 && q2 && q3 && q4 && q5 && q6 && q7);
  cp_before: cover property (@(posedge clk) rst_n && q0 && !q1 && q2 && q3 && q4 && q5 && q6 && q7);
  cp_last: cover property (@(posedge clk) rst_n && !q0 && q1 && q2 && q3 && q4 && q5 && q6 && q7);
endmodule
