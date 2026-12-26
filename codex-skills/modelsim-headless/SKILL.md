---
name: modelsim-headless
description: Run ModelSim/Questa simulations headlessly and reliably - ASCII work dirs, altera_mf mapping, .do scripting, MIF file handling, driving sims from Python. Use when automating ModelSim runs, verifying Intel/Altera FPGA projects, or parsing Quartus MIF files.
---

# Headless ModelSim

## The flow that works

1. **Copy sources + data files flat into a plain-ASCII working
   directory.** ModelSim fails on non-ASCII (e.g. Hebrew) and spaced
   paths; testbenches read `.mif` files relative to the sim's CWD, so
   flat copies solve both.
2. Generate the `.do` per run rather than hardcoding machine paths:

```tcl
onerror {quit -code 2}
if {[file exists work]} { vdel -lib work -all }
vlib work
vmap altera_mf {C:/intelFPGA/18.1/modelsim_ase/altera/vhdl/altera_mf}
foreach f {a.vhd b.vhd tb.vhd} { vcom -quiet $f }
vsim -t ps -L altera_mf work.tb_top
set NumericStdNoWarnings 1
set StdArithNoWarnings 1
run -all
quit -f
```

3. `NumericStdNoWarnings`/`StdArithNoWarnings` are not cosmetic: the
   time-0 metavalue burst from uninitialized pixels floods the log and
   slows the run drastically.
4. Drive from Python with `subprocess.run([vsim, "-c", "-do",
   "run.do"], cwd=workdir)`; assert on a sentinel line the TB reports
   (e.g. `SIM_DONE`) rather than on the exit code alone.
5. altsyncram with `outdata_reg_a=CLOCK0` = **2-cycle read latency**
   (address reg + output reg) - this constant shows up in every pipeline
   alignment ("LAT") calculation.

## Quartus MIF files

6. A robust parser must handle: `ADDRESS_RADIX`/`DATA_RADIX` of HEX,
   BIN, DEC/UNS in any spacing; `CONTENT BEGIN` vs bare `BEGIN`; and the
   **address-range syntax `[0006..0007] : value;`** that Quartus emits
   for repeated values - missing it costs a confusing crash on real
   files.
7. Wide-word MIFs (e.g. WIDTH=1280 for a packed row of 256 x 5-bit
   pixels) index pixel c at bits `[c*W+W-1 : c*W]` of the binary word;
   the MSB-first text line means character 1 is the top bit.
