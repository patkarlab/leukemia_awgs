#!/usr/bin/env python3
"""
test_report_without_addons.py

The report of a sample for which the two methylation tools were not run (the run states
sparsh and sparsh_multiome off). Every other panel and run had them, and the first
run without them ended at the check of its report.

  1  the report of the constructed example is built without their files and passes its check;
     the tab of the methylation says once, at its top, that nothing of it is there, and why
  2  the view of the tools' pages gives the reason once for its kinds, and each kind is named;
     a view that leaves a kind out is found by the check
  3  with one tool off alone, the pages of the other are shown and that of the first has its own line

  python3 tests/test_report_without_addons.py
"""

import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO / "bin" / "report_builder"), str(REPO / "bin")]
import final_report  # noqa: E402
import report_config  # noqa: E402

TOOLS = {"sparsh": "SPARSH", "sparsh_multiome": "SPARSH_MULTIOME"}
VIEW = "methylation_pages"
PASSES, FAILURES = 0, []


def check(name, ok, detail=""):
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILURES.append(name)
        print(f"FAIL  {name}  {str(detail)[-900:]}")


def built(case, off, outdir):
    """The example built and checked with these tools off: (build, check, manifest, page)."""
    cfg = report_config.ReportConfig(case / "assets")
    named = sorted({(what, name, wanted) for row in cfg.inputs.values() for what, name, wanted in row["conditions"]})
    holds = {(what, name): wanted for what, name, wanted in named}
    holds.update({("parameter", name): name not in off for name in TOOLS})
    gone = {kind for kind, row in cfg.inputs.items() if any(what == "parameter" and name in off for what, name, _wanted in row["conditions"])}
    lines = [ln for ln in (case / "inputs.tsv").read_text().splitlines(keepends=True) if ln.split("\t")[0].strip() not in gone]
    (case / f"{outdir}.tsv").write_text("".join(lines))
    first = final_report.read_manifest(case / "report")
    rules = [p for name, of in sorted(first["rule_files"].items()) for p in ("--rule-file", f"{name}=rules/{of['file']}")]
    state = [p for (what, name), on in sorted(holds.items()) for p in ("--run-state", f"{what}:{name}=" + (("on", "off") if what == "parameter" else ("yes", "no"))[not on])]

    def run(script, *more):
        return subprocess.run([sys.executable, str(REPO / "bin" / "report_builder" / script), *more, "--assets", "assets", "--vendor", str(REPO / "assets" / "vendor")] + rules,
                              cwd=case, capture_output=True, text=True)
    done = run("build_report.py", "--case", first["case"], "--panel", first["panel"], "--inputs", f"{outdir}.tsv", "--outdir", outdir, *state)
    if done.returncode:
        return done, None, None, None
    return done, run("check_report.py", "--report", outdir, "--inputs", f"{outdir}.tsv"), final_report.read_manifest(case / outdir), (case / outdir / "index.html").read_text()


def main():
    with tempfile.TemporaryDirectory(prefix="without_addons_") as folder:
        with zipfile.ZipFile(REPO / "tests" / "constructed_case" / "constructed_case.zip") as zf:
            zf.extractall(folder)
        case = Path(folder) / "constructed_case"
        done, checked, manifest, page = built(case, set(TOOLS), "neither")
        check("1 the report is built", done.returncode == 0, done.stderr)
        if checked is not None:
            check("1 and passes its check", checked.returncode == 0, checked.stdout + checked.stderr)
            tab = next(t for t in manifest["tabs"] if t["id"] == "methylation")
            check("1 the tab says once why nothing of it is there", all(f"the parameter {name} is off" in (tab.get("absent") or "") for name in TOOLS), tab)
            view = next(v for v in manifest["page_views"] if v["id"] == VIEW)
            check("2 no page is shown, and the reason names every kind", view["status"] != "built" and view["reason"] in page and all(p["kind"] in view["reason"] for p in view["pages"]), view["reason"])
            kind = view["pages"][-1]["kind"]
            text = (case / "neither" / "data" / "manifest.js").read_text()
            (case / "neither" / "data" / "manifest.js").write_text(text.replace(view["reason"], view["reason"].replace(kind, "another_kind")))
            again = subprocess.run([sys.executable, str(REPO / "bin" / "report_builder" / "check_report.py"), "--report", "neither", "--inputs", "neither.tsv", "--assets", "assets", "--vendor", str(REPO / "assets" / "vendor")]
                                   + [p for name, of in sorted(manifest["rule_files"].items()) for p in ("--rule-file", f"{name}=rules/{of['file']}")], cwd=case, capture_output=True, text=True)
            check("2 a kind that is left out is found", again.returncode != 0 and f"view {VIEW}, page" in again.stdout + again.stderr, again.stdout + again.stderr)
        done, checked, manifest, page = built(case, {"sparsh"}, "one")
        check("3 the report is built with one of the tools", done.returncode == 0, done.stderr)
        if checked is not None:
            view = next(v for v in manifest["page_views"] if v["id"] == VIEW)
            states = {p["kind"]: p["status"] for p in view["pages"]}
            check("3 and passes its check", checked.returncode == 0, checked.stdout + checked.stderr)
            check("3 the pages of the other are shown, and the missing one has its line", view["status"] == "built" and "built" in states.values() and any(p["status"] != "built" and p["reason"] in page for p in view["pages"]), states)
    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
