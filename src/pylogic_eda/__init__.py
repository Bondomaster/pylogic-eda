"""
pylogic_eda — Pure-Python Logic Synthesis, PPA/STA & IEEE 1364 VCD Toolkit.

100% Python Standard Library (`dependencies = []`).
"""

from __future__ import annotations

from pylogic_eda.eda_core import (
    GATE_AREA_GE,
    GATE_DELAY_NS,
    GATE_LIBRARIES,
    ImplicantInfo,
    NetlistNode,
    NetlistWire,
    PpaReport,
    SynthesisError,
    build_gate_netlist_and_ppa,
    generate_verilog_2001,
    parse_specification,
    parse_vcd,
    parse_vcd_json,
    quine_mccluskey_minimize,
    register_codegen_plugin,
    register_gate_library,
    simulate_netlist_to_vcd,
    synthesize,
    synthesize_expression_json,
    synthesize_truth_table_json,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "GATE_AREA_GE",
    "GATE_DELAY_NS",
    "GATE_LIBRARIES",
    "ImplicantInfo",
    "NetlistNode",
    "NetlistWire",
    "PpaReport",
    "SynthesisError",
    "build_gate_netlist_and_ppa",
    "generate_verilog_2001",
    "parse_specification",
    "parse_vcd",
    "parse_vcd_json",
    "quine_mccluskey_minimize",
    "register_codegen_plugin",
    "register_gate_library",
    "simulate_netlist_to_vcd",
    "synthesize",
    "synthesize_expression_json",
    "synthesize_truth_table_json",
]
