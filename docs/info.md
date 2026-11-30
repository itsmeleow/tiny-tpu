<!---

This file is used to generate your project datasheet. Please fill in the information below and delete any unused
sections.

You can also include images in this folder and reference them in the markdown. Each image must be less than
512 kb in size, and the combined size of all images must be less than 1 MB.
-->
# tiny-tpu

A TPU-inspired accelerator targeting small neural network training and inference. Designed around a weight-stationary 2×2 systolic MAC array with FP8 (E4M3FN) operands and FP32 accumulation. Written in SystemVerilog, targeting ASIC implementation in SkyWater’s 130 nm process using the high-density standard-cell library.

## How it works

The host writes four E4M3FN weights through `ui_in` and loads them into the 2×2 array. Each activation row contains two FP8 values. The array multiplies that row by the weight matrix and returns one FP32 sum per column.

## How to test

Assert `ena`, hold `rst_n` low across a rising clock edge, then release reset. Send command and operand bytes on `ui_in`. Assert input valid on `uio[0]` and hold the byte and input last (`uio[2]`) stable until input ready (`uio[1]`) is high at a rising edge. Send each matrix in row-major order and assert input last on its fourth data byte.

1. Send the load-weights command `0x20`, then the four identity matrix weights `38 00 00 38` (hex).
2. Send the load-activations command `0x40`, then `38 40 BC 41` for the rows [1, 2] and [-1.5, 2.25]. The final activation starts the multiply.
3. Drive output ready on `uio[5]`. Capture `uo_out` on each rising edge with both output valid (`uio[4]`) and output ready high. Expect row-major FP32 words `3F800000 40000000 BFC00000 40100000`, least significant byte first. Output last (`uio[6]`) is high on the sixteenth byte.
4. Send `0x69` to repeat the multiply using the buffered matrices with ReLU (bit 0) and FP8 output (bit 3). Expect the four bytes `38 40 00 41`, with output last on the fourth byte.

## External hardware

A digital host supplies the clock, drives the commands and operand bytes, and samples the result bus.
