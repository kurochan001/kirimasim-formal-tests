// SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
module dut #(parameter int N = 2) (input logic clk);
  logic q = 1'b0;
  if (N inside {2, 3}) begin : g
    always_ff @(posedge clk) q <= 1'b1;
  end
  ap_low: assert property (@(posedge clk) !q);
endmodule
