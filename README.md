# pylogic-eda — Logic Synthesis Studio & Industrial VCD Waveform Viewer

[![CI](https://github.com/Bondomaster/pylogic-eda/actions/workflows/ci.yml/badge.svg)](https://github.com/Bondomaster/pylogic-eda/actions/workflows/ci.yml)
[![Deploy Pages](https://github.com/Bondomaster/pylogic-eda/actions/workflows/deploy-pages.yml/badge.svg)](https://bondomaster.github.io/pylogic-eda/)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Dependencies: Zero](https://img.shields.io/badge/dependencies-0%20(stdlib%20only)-00FF88?style=flat)](./pyproject.toml)
[![License: MIT](https://img.shields.io/badge/License-MIT-FACC15.svg)](./LICENSE)
[![Live Web Studio](https://img.shields.io/badge/Live%20Demo-GitHub%20Pages%20(Pyodide%20WASM)-38BDF8)](https://bondomaster.github.io/pylogic-eda/)

**`pylogic-eda`** is a zero-dependency Electronic Design Automation (EDA) Python library, CLI toolkit, and browser-native WebAssembly studio for **exact Boolean logic synthesis (Quine-McCluskey + Petrick's Method)**, **PPA & Static Timing Analysis (Critical Path & $F_{\max}$)**, **synthesizable Verilog-2001 code generation**, and **IEEE 1364 `.vcd` waveform inspection**.

> **Try it instantly in your browser (zero install):**
> **https://bondomaster.github.io/pylogic-eda/**

---

## Architecture

```mermaid
flowchart LR
    IN["Boolean Expr / Minterms\n& Interactive Truth Table"] --> PARSER["Recursive-Descent AST\n& Minterm Parser (1-8 Vars)"]
    PARSER --> QM["Quine-McCluskey Bitmask Engine\n+ Petrick's Cyclic Cover"]
    QM --> MAP["Technology Mapper\nCMOS (NOT/AND/OR) & NAND"]
    MAP --> STA["Static Timing & PPA Engine\nArea (GE), Critical Path, Fmax"]
    MAP --> VLOG["Verilog-2001 (.v)\n+ Self-Checking Testbench (_tb.v)"]
    MAP --> SIM["4-Valued (0/1/x/z) 100ps\nDiscrete-Event Gate Simulator"]
    SIM --> VCD["IEEE 1364 Regex VCD Parser\n& Waveform Exporter"]
    STA --> UI["Synopsys/Vivado IEEE SVG Schematic\n& GTKWave Canvas Viewer (Pyodide)"]
    VCD --> UI
```

---

## Key Features

- **100% Python Standard Library (`dependencies = []`)**: Powered exclusively by `itertools`, `collections`, `re`, `dataclasses`, and `json` in the synthesis core (`pylogic_eda.eda_core`), running identically on CPython (`3.10`–`3.12`) and in-browser via **Pyodide WebAssembly**.
- **Exact Two-Level Minimization**: Combines Hamming-weight bitmask Quine-McCluskey prime implicant generation with **Petrick's Method** ($X + XY = X$ POS absorption) to solve cyclic prime implicant charts optimally.
- **PPA & Static Timing Analysis**: Maps logic onto CMOS (`NOT=1.0ns`, `AND=2.0ns`, `OR=2.5ns`) or De Morgan universal `NAND` (`NOT=1.0ns`, `NAND=1.5ns`) cells, computing Gate-Equivalent (`GE`) area savings, red-highlighted **Critical Path** traces, and $F_{\max} = \frac{1000}{T_{\text{crit}}}$.
- **Synthesizable Verilog-2001 & Testbench Codegen**: Generates delay-annotated structural Verilog-2001 modules (`.v`) alongside self-checking testbenches (`_tb.v`) preconfigured with `$dumpfile` and `$dumpvars` for Icarus Verilog / ModelSim.
- **Industrial IEEE 1364 `.vcd` Toolkit & GTKWave UI**: Simulates 4-state (`0`, `1`, `x`, `z`) gate propagation delays at `100ps` resolution and parses external `.vcd` files (single-bit rails, `x` cross-hatching, `z` high-impedance, hexagonal Hex buses, wheel zoom, edge snapping, and **Cursor A / B** $\Delta t$ measurement).

---

## Installation

```bash
# Install directly from source (PEP 621)
git clone https://github.com/Bondomaster/pylogic-eda.git
cd pylogic-eda
pip install .

# Or install in editable mode for development
pip install -e .
```

---

## CLI Usage (`pylogic-eda`)

After installation, the `pylogic-eda` command (or `python -m pylogic_eda`) is available globally:

```bash
# 1. Check installed version
pylogic-eda --version

# 2. Synthesize Boolean expression, print PPA/STA timing report & export Verilog-2001
pylogic-eda analyze "F = A'B'C + A'BC + AB'C' + AB'C + ABC" \
  --tech cmos \
  --module alu_flag \
  --verilog-out alu_flag.v \
  --tb-out alu_flag_tb.v

# 3. Minimize Minterm + Don't-Care spec using universal ASIC NAND mapping (JSON output)
pylogic-eda analyze "F(A,B,C,D) = m(0,2,3,5,6,7,8,9) + d(10-15)" --tech nand --json

# 4. Run 4-valued gate-delay simulation and export IEEE 1364 .vcd waveform
pylogic-eda sim "m(1,3,4,5,7) + d(2)" --vcd-out sim_wave.vcd

# 5. Parse and inspect any external .vcd from Icarus Verilog / ModelSim / Verilator
pylogic-eda sim --vcd-in sim_wave.vcd

# 6. Launch the full Synopsys/Vivado + GTKWave Web Studio offline on localhost
pylogic-eda serve-ui --port 8000
```

---

## Python SDK Quickstart

```python
from pylogic_eda import synthesize, parse_vcd, register_gate_library

# 1. Synthesize & run Static Timing Analysis
result = synthesize(
    "F = A'B'C + A'BC + AB'C' + AB'C + ABC",
    tech_mode="cmos",
    module_name="demo_logic",
)

print("Minimized SOP :", result["minimized_expr"])          # C + AB'
print("Essential PIs :", result["essential_pis"])           # ['C', "AB'"]
print("Area Saved (%) :", result["ppa"]["area_saving_pct"]) # 69.8%
print("Critical Path :", result["ppa"]["critical_path_ns"]) # 5.5 ns
print("Fmax (MHz)    :", result["ppa"]["fmax_mhz"])         # 181.82 MHz

# 2. Parse generated (or external) IEEE 1364 VCD waveform
waveform = parse_vcd(result["vcd_raw"])
print("Simulated Signals:", [s["name"] for s in waveform["signals"]])

# 3. Register a custom ASIC cell library plugin
register_gate_library(
    name="asic_7nm",
    delays_ns={"NOT": 0.05, "NAND": 0.08, "AND": 0.11, "OR": 0.14},
    areas_ge={"NOT": 1.0, "NAND": 1.4, "AND": 1.8, "OR": 2.1},
    topology="nand",
)
fast_res = synthesize("m(0,1,2,5,6,7)", tech_mode="asic_7nm")
print("7nm Critical Path (ns):", fast_res["ppa"]["critical_path_ns"])
```

---

## Roadmap

- [x] Exact Quine-McCluskey + Petrick's Method up to 8 variables
- [x] CMOS (`NOT`/`AND`/`OR`) and Universal `NAND` technology mapping + STA Critical Path
- [x] Structural Verilog-2001 + Self-checking VCD Testbench generator
- [x] Interactive IEEE Std 91 `<svg>` schematic & GTKWave `<canvas>` VCD viewer on GitHub Pages
- [ ] Multi-output shared logic optimization (Espresso heuristic mode for >12 variables)
- [ ] Liberty (`.lib`) cell delay parser & BLIF / SystemVerilog / VHDL export plugins
- [ ] Sequential D-Flip-Flop setup/hold slack analysis

---

## Contributing & License

Contributions are welcome! Please read [CONTRIBUTING.md](./CONTRIBUTING.md) for developer setup, zero-dependency rules, and plugin architecture guidelines.

Distributed under the [MIT License](./LICENSE).
