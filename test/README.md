# TPU verification

From the repository root, install the Python dependencies into your test environment and run the same regressions as the RTL workflow. The workflow uses Python 3.11 and Icarus Verilog 13.

```sh
python3 -m pip install -r test/requirements.txt
make -C test
make -C test unit
```

The top-level tests drive the Tiny Tapeout pins and check each result byte and TLAST against the expected packet. They cover both output formats, bypass and ReLU, early and implicit packet endings, back-to-back commands, input gaps, output stalls, and reset during loading, computation and serialization. The randomized regression exercises 64 finite E4M3FN matrix pairs across all four format/activation combinations. To reproduce a different stream, use its logged seed.

```sh
TPU_TEST_SEED=1234 make -C test sim
```

The block tests exhaust all 65,536 FP8 multiplier pairs, probe FP32 alignment and cancellation against the truncating accumulator model, check both sides of every normal FP8 downcast boundary, and exercise processing-element stalls and weight reloads. To rerun one block, for example, use `make -C test unit-fp32_add`. Each block writes JUnit XML under `test/sim_build/unit/<block>/`.

## Gate-level simulation

Copy the powered netlist from the GDS submission artifact to `test/gate_level_netlist.v`, then run the top-level suite with the matching SKY130 PDK. The simulation uses functional cell models. Timing margins come from post-route static timing analysis.

```sh
PDK_ROOT=/path/to/pdk make -C test GATES=yes sim
python3 -m cocotb_tools.check_results test/results.xml
```

The top-level waveform is `test/tb.fst` and can be opened in GTKWave or Surfer.
