# tiny-tpu

<div align="center">
  <img src="./img/tiny_tpu.png" width="900"/>
  <br>
  <sub>Final routed Sky130HD implementation of tiny-tpu accelerator on 0.0725 mm<sup>2</sup>
 die area.</sub>
</div>

**Status:** TAPED OUT - full write-up soon

A TPU-inspired accelerator targeting small neural network training and inference. Designed around a weight-stationary 2×2 systolic MAC array with FP8 (E4M3FN) operands and FP32 accumulation. Taped out ASIC in SkyWater’s 130 nm process using the high-density standard-cell library on the Tiny Tapeout SKY 26e shuttle (11/30/2026).

This project aims to explore data parallelism and domain-specific architectures. It builds on coursework and Hennessy, Patterson & Kozyrakis [1] to show how hardware can accelerate machine learning (ML) workloads.



## References
[1] J. L. Hennessy, D. A. Patterson, and C. Kozyrakis, Computer Architecture: A Quantitative Approach, 7th ed. Cambridge, MA, USA: Morgan Kaufmann, 2025.


## About Tiny Tapeout

[Tiny Tapeout](https://tinytapeout.com) is an educational project that aims to make it easier and cheaper than ever to get your digital and analog designs manufactured on a real chip.

