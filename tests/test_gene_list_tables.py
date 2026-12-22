#!/usr/bin/env python3
"""
test_gene_list_tables.py

Gene lists are read from tables, not written in code: the centred windows
of the legacy panel builder and the copy-number plots shown first in the
report. Constructed tables with made-up symbols.

    python3 tests/test_gene_list_tables.py
"""
import importlib.util
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
PASSED = 0


def check(cond, what):
    global PASSED
    if not cond:
        print(f"FAIL: {what}")
        sys.exit(1)
    PASSED += 1


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def fails(func, *args):
    try:
        func(*args)
    except SystemExit as exc:
        return exc.code not in (0, None)
    return False


tmp = Path(tempfile.mkdtemp())
bp = load(REPO / "bin" / "build_panel.py", "build_panel")
cnv = load(REPO / "bin" / "dashboard_builder" / "parsers" / "cnv.py", "cnv_parser")

# 1. centred windows
check(bp.CENTERED == {} and bp.CENTERED_BY_PANEL == {}, "no centred gene is written in the code")
t = tmp / "centred.tsv"
t.write_text("# comment\ngene\thalf_width_bp\tpanel\tnote\n"
             "GENEA\t500000\tANY\t\nGENEB\t1000000\tANY\tx\nGENEB\tnone\tPANELX\t\nGENEA\t250000\tpanely\t\n")
shared, per = bp.load_centered(t)
check(shared == {"GENEA": 500000, "GENEB": 1000000}, "shared half-widths")
check(per == {"PANELX": {"GENEB": None}, "PANELY": {"GENEA": 250000}}, "per-panel overrides, panel upper-cased")
bp.CENTERED.update(shared)
bp.CENTERED_BY_PANEL.update(per)
check(bp.centered_halfwidth("GENEA", "") == 500000, "shared value without a panel")
check(bp.centered_halfwidth("GENEB", "panelx") is None, "override 'none': not centred on that panel")
check(bp.centered_halfwidth("GENEA", "PANELY") == 250000, "override value")
check(bp.centered_halfwidth("GENEC", "PANELX") is None, "a gene not in the table is not centred")
for name, body in (("no column", "gene\tpanel\nGENEA\tANY\n"),
                   ("not a number", "gene\thalf_width_bp\tpanel\nGENEA\twide\tANY\n"),
                   ("zero", "gene\thalf_width_bp\tpanel\nGENEA\t0\tANY\n"),
                   ("none for ANY", "gene\thalf_width_bp\tpanel\nGENEA\tnone\tANY\n"),
                   ("twice", "gene\thalf_width_bp\tpanel\nGENEA\t5\tANY\nGENEA\t6\tANY\n"),
                   ("empty panel", "gene\thalf_width_bp\tpanel\nGENEA\t5\t\n")):
    bad = tmp / "bad.tsv"
    bad.write_text(body)
    check(fails(bp.load_centered, bad), f"centred table refused: {name}")
check(bp.load_centered(REPO / "assets" / "legacy_centered_windows.tsv")[0], "the repository's table loads")

# 2. copy-number plots shown first
check(cnv.PRIORITY_GENES == [], "no priority gene is written in the code")
t = tmp / "prio.tsv"
t.write_text("# comment\norder\tlabel\tnote\n2\tGENEB\t\n1\tGENEA\tfirst\n10\tGENEC\t\n")
check(cnv.load_priority(t) == ["GENEA", "GENEB", "GENEC"], "labels in the order of the order column")
check(cnv.PRIORITY_GENES == ["GENEA", "GENEB", "GENEC"], "the parser's list is filled")
for name, body in (("no column", "label\nGENEA\n"),
                   ("order not a number", "order\tlabel\nx\tGENEA\n"),
                   ("empty label", "order\tlabel\n1\t\n"),
                   ("twice", "order\tlabel\n1\tGENEA\n2\tGENEA\n")):
    bad = tmp / "bad.tsv"
    bad.write_text(body)
    check(fails(cnv.load_priority, bad), f"priority table refused: {name}")
check(cnv.load_priority(REPO / "assets" / "cnv_priority_regions.tsv"), "the repository's table loads")

# 3. the report builder takes the table
out = subprocess.run([sys.executable, str(REPO / "bin" / "dashboard_builder" / "build.py"), "--help"],
                     capture_output=True, text=True)
check(out.returncode == 0 and "--cnv-priority" in out.stdout, "build.py offers --cnv-priority")

print(f"all {PASSED} checks passed")
