"""
Command-Line Interface for `pylogic-eda`.

Subcommands:
  - analyze  : Minimize Boolean expression / minterms, report PPA & STA, export Verilog-2001.
  - sim      : Run 4-valued discrete-event gate simulation to .vcd or inspect an existing .vcd.
  - serve-ui : Launch the offline Synopsys/GTKWave WebAssembly Studio via `http.server`.
"""

from __future__ import annotations

import argparse
from functools import partial
import http.server
import json
from pathlib import Path
import socketserver
import sys
from typing import Sequence
import urllib.parse
import webbrowser

from pylogic_eda import __version__
from pylogic_eda.eda_core import parse_vcd, synthesize


def _resolve_web_and_src_dirs() -> tuple[Path, Path]:
    pkg_dir = Path(__file__).resolve().parent
    repo_root = pkg_dir.parent.parent
    repo_web = repo_root / "web"
    bundled_web = pkg_dir / "web"
    web_dir = repo_web if (repo_web / "index.html").is_file() else bundled_web
    src_dir = pkg_dir.parent
    return web_dir, src_dir


class _StudioHttpHandler(http.server.SimpleHTTPRequestHandler):
    """Serves `web/` at `/` and live `src/pylogic_eda/` Python modules at `/src/pylogic_eda/`."""

    def __init__(
        self,
        *args: object,
        web_dir: Path,
        src_dir: Path,
        **kwargs: object,
    ) -> None:
        self._web_dir = web_dir
        self._src_dir = src_dir
        super().__init__(*args, directory=str(web_dir), **kwargs)  # type: ignore[arg-type]

    def translate_path(self, path: str) -> str:
        parsed = urllib.parse.urlsplit(path).path
        clean = parsed.lstrip("/")
        if clean.startswith("src/"):
            rel = clean[len("src/") :]
            candidate = (self._src_dir / rel).resolve()
            if str(candidate).startswith(str(self._src_dir.resolve())):
                return str(candidate)
        return super().translate_path(path)

    def log_message(self, fmt: str, *args: object) -> None:
        sys.stderr.write(f"[pylogic-eda ui] {fmt % args}\n")


def _cmd_analyze(args: argparse.Namespace) -> int:
    result = synthesize(
        expr_or_minterms=args.expression,
        dont_care_str=args.dont_care,
        var_names_csv=args.vars,
        tech_mode=args.tech,
        module_name=args.module,
    )

    if args.verilog_out:
        Path(args.verilog_out).write_text(str(result["verilog_module"]), encoding="utf-8")
    if args.tb_out:
        Path(args.tb_out).write_text(str(result["verilog_tb"]), encoding="utf-8")

    if args.json:
        summary = {
            k: v
            for k, v in result.items()
            if k not in ("vcd_raw", "waveform")
        }
        print(json.dumps(summary, indent=2))
        return 0

    ppa = result["ppa"]
    assert isinstance(ppa, dict)
    print(f"=== pylogic-eda Synthesis & Static Timing Report ({ppa['tech_mode']}) ===")
    print(f"Variables        : {', '.join(result['var_names'])}")  # type: ignore[arg-type]
    print(f"Minterms         : {result['minterms']}")
    if result["dont_cares"]:
        print(f"Don't-Cares      : {result['dont_cares']}")
    print(f"Canonical SOP    : {result['output_name']} = {result['canonical_expr']}")
    print(f"Minimized SOP    : {result['output_name']} = {result['minimized_expr']}")
    print(f"Essential PIs    : {', '.join(result['essential_pis']) or 'None (Petrick Cyclic Cover)'}")  # type: ignore[arg-type]
    print(
        f"Gate / Area PPA  : {ppa['pre_gate_count']} -> {ppa['post_gate_count']} gates "
        f"({ppa['post_area_ge']} GE, saved {ppa['area_saving_pct']}%)"
    )
    print(f"Critical Path    : {ppa['critical_path_ns']:.2f} ns (Fmax = {ppa['fmax_mhz']:.2f} MHz)")
    print(f"Timing Trace     : {' -> '.join(ppa['critical_path_summary'])}")
    if args.verilog_out:
        print(f"Verilog Written  : {args.verilog_out}")
    if args.tb_out:
        print(f"Testbench Written: {args.tb_out}")
    return 0


def _cmd_sim(args: argparse.Namespace) -> int:
    if args.vcd_in:
        vcd_text = Path(args.vcd_in).read_text(encoding="utf-8")
        wave = parse_vcd(vcd_text)
        if args.json:
            print(json.dumps(wave, indent=2))
            return 0
        print(f"=== IEEE 1364 VCD Analysis: {args.vcd_in} ===")
        print(f"Timescale    : {wave['timescale']}")
        print(f"End Time     : {wave['end_time_ns']} ns")
        print(f"Signal Count : {wave['signal_count']}")
        for sig in wave["signals"]:  # type: ignore[union-attr]
            assert isinstance(sig, dict)
            trans = sig["transitions"]
            assert isinstance(trans, list)
            print(f"  - {sig['full_name']} ({sig['width']}-bit): {len(trans)} transitions")
        return 0

    if not args.expression:
        raise SystemExit("Error: provide either a Boolean expression or --vcd-in FILE.vcd")

    result = synthesize(
        expr_or_minterms=args.expression,
        dont_care_str=args.dont_care,
        tech_mode=args.tech,
        module_name=args.module,
    )
    vcd_raw = str(result["vcd_raw"])
    wave = result["waveform"]
    assert isinstance(wave, dict)

    if args.vcd_out:
        Path(args.vcd_out).write_text(vcd_raw, encoding="utf-8")

    if args.json:
        print(json.dumps(wave, indent=2))
        return 0

    print(f"=== Gate-Level Discrete-Event VCD Simulation ({wave['timescale']}) ===")
    print(f"Minimized SOP : {result['output_name']} = {result['minimized_expr']}")
    print(f"Duration      : {wave['end_time_ns']} ns | Signals: {wave['signal_count']}")
    for sig in wave["signals"]:  # type: ignore[union-attr]
        assert isinstance(sig, dict)
        trans = sig["transitions"]
        assert isinstance(trans, list)
        preview = ", ".join(f"@{t['time_ns']}ns={t['label']}" for t in trans[:4])
        print(f"  - {sig['name']:<16} [{sig['width']}b]: {preview}")
    if args.vcd_out:
        print(f"VCD Exported  : {args.vcd_out}")
    return 0


def _cmd_serve_ui(args: argparse.Namespace) -> int:
    web_dir, src_dir = _resolve_web_and_src_dirs()
    if not (web_dir / "index.html").is_file():
        print(f"Error: web UI assets not found at {web_dir}", file=sys.stderr)
        return 1

    handler = partial(_StudioHttpHandler, web_dir=web_dir, src_dir=src_dir)
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer((args.host, args.port), handler) as httpd:
        url = f"http://{args.host}:{args.port}/"
        print(f"Logic Synthesis Studio & VCD Viewer running at {url}")
        print("Press Ctrl+C to stop.")
        if not args.no_browser:
            webbrowser.open(url)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nShutting down server.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pylogic-eda",
        description=(
            "pylogic-eda: Pure-Python Logic Synthesis (Quine-McCluskey + Petrick), "
            "PPA/STA Analyzer, Verilog-2001 Codegen & IEEE 1364 VCD Toolkit."
        ),
    )
    parser.add_argument(
        "-V",
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    sub = parser.add_subparsers(dest="command")

    # analyze
    p_an = sub.add_parser(
        "analyze",
        help="Minimize Boolean expression/minterms, estimate PPA & Critical Path, and generate Verilog",
    )
    p_an.add_argument(
        "expression",
        help="Boolean expression (e.g. \"F = A'B'C + AB'\") or minterms (e.g. \"m(1,3,4,5,7) + d(2)\")",
    )
    p_an.add_argument("-d", "--dont-care", default="", help="Optional don't-care indices, e.g. '2,6'")
    p_an.add_argument("--vars", default="", help="Optional comma-separated variable order, e.g. 'A,B,C'")
    p_an.add_argument("--tech", default="cmos", help="Target gate library (cmos, nand, or registered plugin)")
    p_an.add_argument("--module", default="synth_logic", help="Generated Verilog module name")
    p_an.add_argument("--verilog-out", default="", help="Write synthesizable Verilog-2001 (.v) to path")
    p_an.add_argument("--tb-out", default="", help="Write self-checking testbench (_tb.v) to path")
    p_an.add_argument("--json", action="store_true", help="Emit machine-readable JSON report")
    p_an.set_defaults(func=_cmd_analyze)

    # sim
    p_sim = sub.add_parser(
        "sim",
        help="Simulate synthesized gate netlist to IEEE 1364 .vcd or inspect an existing .vcd file",
    )
    p_sim.add_argument(
        "expression",
        nargs="?",
        default="",
        help="Boolean expression or minterm specification to simulate",
    )
    p_sim.add_argument("-d", "--dont-care", default="", help="Optional don't-care indices")
    p_sim.add_argument("--tech", default="cmos", help="Target gate library (cmos or nand)")
    p_sim.add_argument("--module", default="synth_logic", help="Simulation top module name")
    p_sim.add_argument("--vcd-in", default="", help="Parse and summarize an existing IEEE 1364 .vcd file")
    p_sim.add_argument("--vcd-out", default="", help="Export simulated IEEE 1364 .vcd waveform to path")
    p_sim.add_argument("--json", action="store_true", help="Emit parsed VCD waveform data as JSON")
    p_sim.set_defaults(func=_cmd_sim)

    # serve-ui
    p_ui = sub.add_parser(
        "serve-ui",
        help="Launch the Synopsys/GTKWave WebAssembly Studio locally via Python's built-in http.server",
    )
    p_ui.add_argument("--host", default="127.0.0.1", help="Bind host address (default: 127.0.0.1)")
    p_ui.add_argument("--port", type=int, default=8000, help="Bind TCP port (default: 8000)")
    p_ui.add_argument("--no-browser", action="store_true", help="Do not auto-open system web browser")
    p_ui.set_defaults(func=_cmd_serve_ui)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not hasattr(args, "func"):
        parser.print_help()
        return 0
    try:
        return int(args.func(args))
    except Exception as exc:
        print(f"pylogic-eda error: {exc}", file=sys.stderr)
        return 1
