import ast
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

_SRC_ROOT = str(Path(__file__).resolve().parents[1] / "src")
if _SRC_ROOT not in sys.path:
    sys.path.insert(0, _SRC_ROOT)

import pylogic_eda
from pylogic_eda import cli, eda_core


class TestLogicSynthesisAndVcdCore(unittest.TestCase):
    def test_strict_python_stdlib_imports_only(self) -> None:
        core_path = Path(eda_core.__file__).resolve()
        tree = ast.parse(core_path.read_text(encoding="utf-8"))
        imports: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imports.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom) and node.module:
                if node.module != "__future__":
                    imports.add(node.module.split(".")[0])

        self.assertEqual(
            imports,
            {"itertools", "collections", "re", "dataclasses", "json"},
        )

    def test_default_boolean_expression_ppa_and_critical_path(self) -> None:
        res = pylogic_eda.synthesize(
            "F = A'B'C + A'BC + AB'C' + AB'C + ABC",
            tech_mode="cmos",
            module_name="synth_logic",
        )
        self.assertTrue(res["ok"])
        self.assertEqual(res["var_names"], ["A", "B", "C"])
        self.assertEqual(res["minterms"], [1, 3, 4, 5, 7])
        self.assertEqual(res["minimized_expr"], "C + AB'")

        ppa = res["ppa"]
        assert isinstance(ppa, dict)
        self.assertEqual(ppa["pre_gate_count"], 9)
        self.assertEqual(ppa["post_gate_count"], 3)
        self.assertAlmostEqual(ppa["critical_path_ns"], 5.5, places=2)
        self.assertAlmostEqual(ppa["fmax_mhz"], 181.82, places=2)
        self.assertGreater(ppa["area_saving_pct"], 60.0)

    def test_minterm_plus_dont_care_reduction(self) -> None:
        res = pylogic_eda.synthesize("m(1,3,4,5,7) + d(6)")
        self.assertEqual(set(res["selected_pis"]), {"A", "C"})  # type: ignore[arg-type]
        self.assertEqual(res["ppa"]["post_gate_count"], 1)  # type: ignore[index]
        self.assertAlmostEqual(res["ppa"]["critical_path_ns"], 2.5, places=2)  # type: ignore[index]

    def test_petrick_method_on_cyclic_prime_implicant_chart(self) -> None:
        res = pylogic_eda.synthesize("F(A,B,C) = m(0,1,2,5,6,7)")
        self.assertEqual(len(res["prime_implicants"]), 6)  # type: ignore[arg-type]
        self.assertEqual(res["essential_pis"], [])
        self.assertEqual(len(res["selected_pis"]), 3)  # type: ignore[arg-type]

        check = pylogic_eda.synthesize(f"F(A,B,C) = {res['minimized_expr']}")
        self.assertEqual(check["minterms"], [0, 1, 2, 5, 6, 7])

    def test_eight_variable_support(self) -> None:
        res = pylogic_eda.synthesize(
            "Y(A,B,C,D,E,F,G,H) = m(0,1,2,3,252,253,254,255) + d(4,5)"
        )
        self.assertEqual(len(res["var_names"]), 8)  # type: ignore[arg-type]
        self.assertEqual(len(res["truth_table"]), 256)  # type: ignore[arg-type]
        self.assertEqual(len(res["selected_pis"]), 2)  # type: ignore[arg-type]

    def test_plugin_gate_library_and_verilog_codegen(self) -> None:
        pylogic_eda.register_gate_library(
            name="unit_7nm",
            delays_ns={"NOT": 0.1, "NAND": 0.2, "AND": 0.3, "OR": 0.4},
            areas_ge={"NOT": 1.0, "NAND": 1.2, "AND": 1.6, "OR": 1.8},
            topology="nand",
        )
        res = pylogic_eda.synthesize(
            "F = A'B'C + A'BC + AB'C' + AB'C + ABC",
            tech_mode="unit_7nm",
            module_name="demo_nand",
        )
        ppa = res["ppa"]
        assert isinstance(ppa, dict)
        self.assertEqual(ppa["gate_breakdown"]["AND"], 0)
        self.assertGreater(ppa["gate_breakdown"]["NAND"], 0)
        self.assertAlmostEqual(ppa["critical_path_ns"], 0.5, places=2)
        self.assertIn("module demo_nand (", str(res["verilog_module"]))
        self.assertIn("$dumpvars(0, demo_nand_tb);", str(res["verilog_tb"]))

    def test_ieee_1364_vcd_regex_parser_external_sample(self) -> None:
        sample_vcd = """
        $date Today $end
        $version Icarus Verilog $end
        $timescale 1ns $end
        $scope module top_tb $end
        $var wire 8 ! data_bus [7:0] $end
        $var wire 1 # clk $end
        $var wire 1 % tri_out $end
        $scope module dut $end
        $var wire 1 & y_out $end
        $upscope $end
        $upscope $end
        $enddefinitions $end
        $dumpvars
        bx !
        0#
        z%
        x&
        $end
        #10
        1#
        b10100101 !
        0&
        #20
        0#
        1%
        1&
        #30
        b11110000 !
        """
        wave = pylogic_eda.parse_vcd(sample_vcd)
        self.assertEqual(wave["timescale"], "1ns")
        self.assertEqual(wave["signal_count"], 4)
        bus_sig = wave["signals"][0]  # type: ignore[index]
        labels = [t["label"] for t in bus_sig["transitions"]]
        self.assertEqual(labels, ["0xXX", "0xA5", "0xF0"])

    def test_cli_analyze_and_sim_subcommands(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            v_file = Path(tmp) / "out.v"
            vcd_file = Path(tmp) / "out.vcd"

            buf_an = io.StringIO()
            with patch("sys.stdout", buf_an):
                rc1 = cli.main([
                    "analyze",
                    "F = A'B'C + A'BC + AB'C' + AB'C + ABC",
                    "--verilog-out",
                    str(v_file),
                    "--json",
                ])
            self.assertEqual(rc1, 0)
            self.assertTrue(v_file.is_file())
            parsed_an = json.loads(buf_an.getvalue())
            self.assertEqual(parsed_an["minimized_expr"], "C + AB'")

            buf_sim = io.StringIO()
            with patch("sys.stdout", buf_sim):
                rc2 = cli.main(["sim", "m(1,3,4,5,7)", "--vcd-out", str(vcd_file)])
            self.assertEqual(rc2, 0)
            self.assertTrue(vcd_file.is_file())

            buf_in = io.StringIO()
            with patch("sys.stdout", buf_in):
                rc3 = cli.main(["sim", "--vcd-in", str(vcd_file), "--json"])
            self.assertEqual(rc3, 0)
            self.assertGreater(json.loads(buf_in.getvalue())["signal_count"], 3)

    def test_frontend_dom_id_and_relative_path_integrity(self) -> None:
        import re

        root = Path(eda_core.__file__).resolve().parent.parent.parent
        html = (root / "web" / "index.html").read_text(encoding="utf-8")
        css = (root / "web" / "style.css").read_text(encoding="utf-8")
        js = (root / "web" / "app.js").read_text(encoding="utf-8")

        html_ids = set(re.findall(r'id="([^"]+)"', html))
        js_ids = set(re.findall(r'getElementById\("([^"]+)"\)', js))
        self.assertEqual(js_ids - html_ids, set())
        self.assertIn("./src/pylogic_eda/eda_core.py", js)
        self.assertIn("#121417", css)
        self.assertIn("#00FF88", css)


if __name__ == "__main__":
    unittest.main()
