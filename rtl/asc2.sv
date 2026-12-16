// SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
`timescale 1ns/1ps
module asc2(input logic clk, rst_n, input logic [0:1] d, output logic [1:0] q);
  logic at_start = 1'b1;
  always_ff @(posedge clk) begin
    at_start <= 1'b0;
    if (!rst_n) q <= 2'd0;
`ifdef REVERSE
    else q <= {d[1], d[0]};
`else
    else q <= d;
`endif
  end
  as_initial_reset: assume property (@(posedge clk) !at_start || !rst_n);
  ap_reset: assert property (@(posedge clk) !rst_n |=> q == 2'd0);
  ap_copy: assert property (@(posedge clk) rst_n |=> q == $past({d[0], d[1]}));
  cp_left: cover property (@(posedge clk) rst_n && d[0] && !d[1]);
  cp_right: cover property (@(posedge clk) rst_n && !d[0] && d[1]);
endmodule
