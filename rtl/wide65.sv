// SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
`timescale 1ns/1ps
module wide65(input logic clk, rst_n, load, inc, output logic [64:0] q);
  logic at_start = 1'b1;
  always_ff @(posedge clk) begin
    at_start <= 1'b0;
    if (!rst_n) q <= 65'd0;
    else if (load) q <= {1'b0, {64{1'b1}}};
`ifdef TRUNCATE
    else if (inc) q <= {1'b0, q[63:0] + 64'd1};
`else
    else if (inc) q <= q + 65'd1;
`endif
  end
  as_initial_reset: assume property (@(posedge clk) !at_start || !rst_n);
  ap_reset: assert property (@(posedge clk) !rst_n |=> q == 65'd0);
  ap_load: assert property (@(posedge clk) rst_n && load |=> q == {1'b0, {64{1'b1}}});
  ap_inc: assert property (@(posedge clk) rst_n && !load && inc |=> q == $past(q + 65'd1));
  ap_hold: assert property (@(posedge clk) rst_n && !load && !inc |=> q == $past(q));
  cp_carry: cover property (@(posedge clk) rst_n && q[64]);
  cp_low: cover property (@(posedge clk) rst_n && q[63:0] == {64{1'b1}});
endmodule
