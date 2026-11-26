# Contributing to `pylogic-eda`

Thank you for your interest in contributing to **pylogic-eda** (Logic Synthesis Studio & Industrial VCD Waveform Viewer)! Our goal is to keep digital logic synthesis, static timing analysis, and IEEE 1364 waveform inspection accessible anywhere—from headless CI servers to offline browsers via WebAssembly—with **zero external runtime dependencies**.

---

## 1. Developer Environment Setup

Requirements: **Python 3.10+** (no third-party packages required).

```bash
# 1. Clone the repository
git clone https://github.com/Bondomaster/pylogic-eda.git
cd pylogic-eda

# 2. Install in editable development mode
python -m pip install -e .

# 3. Run the automated unittest suite
python -m unittest discover -s tests -v

# 4. Verify CLI and offline WebAssembly Studio
pylogic-eda --version
pylogic-eda analyze "F = A'B'C + A'BC + AB'C' + AB'C + ABC"
pylogic-eda serve-ui --port 8000 --no-browser
```

To verify PEP 621 wheel and sdist packaging before opening a pull request:

```bash
python -m pip install build
python -m build
```

---

## 2. Core Engineering & Coding Rules

1. **Strictly Python Standard Library Only (`dependencies = []`)**:
   - Runtime modules inside `src/pylogic_eda/` **must never** import third-party PyPI libraries (`numpy`, `sympy`, `ply`, `click`, etc.).
   - Particularly, `src/pylogic_eda/eda_core.py` runs unmodified inside **Pyodide WebAssembly** in the browser and is AST-checked in `tests/test_eda_core.py` to restrict imports strictly to Python's standard library (`itertools`, `collections`, `re`, `dataclasses`, `json`).
2. **Type Annotations Required**:
   - Every public function, method, and dataclass in `src/pylogic_eda/` must carry full Python type annotations (`from __future__ import annotations`).
3. **Unit Tests Required**:
   - Every bug fix, technology mapping rule, or VCD parser enhancement must include deterministic test cases under `tests/` runnable via `python -m unittest discover -s tests -v`.
4. **Zero-Bundler Web Assets (`web/`)**:
   - Keep `web/index.html`, `web/style.css`, and `web/app.js` written in clean Vanilla HTML5/CSS3/ES6 so `.github/workflows/deploy-pages.yml` and `pylogic-eda serve-ui` require zero `npm` build steps.

---

## 3. Plugin Architecture: Adding Gate Libraries & HDL Targets

`pylogic_eda` exposes two lightweight, pure-Python extension registries in `pylogic_eda.eda_core`:

### 3.1 Registering Custom Standard-Cell / FPGA Gate Libraries

Use `register_gate_library(name, delays_ns, areas_ge, topology)` to add new technology nodes (e.g., `sky130_hd`, `asap7`, or custom teaching libraries) without modifying the Quine-McCluskey or STA engines:

```python
from pylogic_eda import register_gate_library, synthesize

register_gate_library(
    name="sky130_fast",
    delays_ns={"NOT": 0.04, "NAND": 0.06, "AND": 0.09, "OR": 0.11},
    areas_ge={"NOT": 1.0, "NAND": 1.25, "AND": 1.75, "OR": 2.0},
    topology="nand",  # "cmos" (NOT/AND/OR) or "nand" (De Morgan NOT/NAND)
)

report = synthesize("F = A'B'C + AB'", tech_mode="sky130_fast")
print(report["ppa"]["critical_path_ns"], report["ppa"]["fmax_mhz"])
```

Once registered, the library name can be passed directly to `synthesize(..., tech_mode="sky130_fast")` or via the CLI (`--tech sky130_fast`).

### 3.2 Registering Custom HDL / Netlist Codegen Backends

Use `register_codegen_plugin(name, generator_fn)` to emit additional hardware description or netlist formats (such as **SystemVerilog**, **VHDL**, **BLIF**, or **SPICE** subcircuits):

```python
from pylogic_eda import register_codegen_plugin, NetlistNode, PpaReport

def emit_blif(
    module_name: str,
    output_name: str,
    var_names: list[str],
    sop_expr: str,
    nodes: list[NetlistNode],
    ppa: PpaReport,
) -> str:
    lines = [
        f".model {module_name}",
        f".inputs {' '.join(var_names)}",
        f".outputs {output_name}",
        f"# Minimized SOP: {sop_expr}",
        ".end",
    ]
    return "\n".join(lines)

register_codegen_plugin("blif", emit_blif)
```

---

## 4. Pull Request Checklist

- [ ] `python -m unittest discover -s tests -v` passes with zero warnings/errors.
- [ ] `python -m build` produces clean `.tar.gz` and `.whl` artifacts in `dist/`.
- [ ] No external dependencies were added to `pyproject.toml`.
- [ ] `pylogic-eda serve-ui` renders the updated core cleanly in the browser.
