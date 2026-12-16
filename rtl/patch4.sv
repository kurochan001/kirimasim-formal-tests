// SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
`timescale 1ns/1ps
module patch4(input logic clk, rst_n, high, input logic [1:0] d, output logic [3:0] q);
  logic at_start = 1'b1;
  always_ff @(posedge clk) begin
    at_start <= 1'b0;
    if (!rst_n) q <= 4'd0;
    else if (high) q[3:2] <= d;
`ifdef CLEAR_HIGH
    else q <= {2'd0, d};
`else
    else q[1:0] <= d;
`endif
  end
  as_initial_reset: assume property (@(posedge clk) !at_start || !rst_n);
  ap_reset: assert property (@(posedge clk) !rst_n |=> q == 4'd0);
  ap_high: assert property (@(posedge clk) rst_n && high |=> q == $past({d, q[1:0]}));
  ap_low: assert property (@(posedge clk) rst_n && !high |=> q == $past({q[3:2], d}));
  cp_high: cover property (@(posedge clk) rst_n && high && q[1:0] == 2'd1);
  cp_low: cover property (@(posedge clk) rst_n && !high && q[3:2] == 2'd2);
  cp_mixed: cover property (@(posedge clk) rst_n && q == 4'b1001);
endmodule
