#!/usr/bin/env python3
"""
test_copy_number_run_mates.py

The run-mate columns beside the stretches and the arms (COPY_NUMBER_RUN_MATES,
bin/copy_number_run_mates.py): in how many other samples of the run a region
is of one parent at unchanged copies. Every table in this test is made up.

  1. a completed table keeps its head lines, its rows and every cell; three
     columns stand at the end and one head line says what they are
  2. what counts: the share of the row the regions of a run-mate cover,
     against the row of the rules table; the edges
  3. what is a region of one parent at unchanged copies: the words of the
     fit; a loss or a gain that reads as one parent is none
  4. no run-mate; a table completed twice; a table that would be written over;
     a rule that is no share
  5. the words are those the fit writes
  6. the module, the wiring, what is published by which step, the kinds of
     file and the columns of the report
"""

import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "bin" / "copy_number_run_mates.py"
RULES = REPO / "assets" / "copy_number_rules.tsv"
sys.path.insert(0, str(REPO / "bin"))
import copy_number_run_mates as step  # noqa: E402
from copy_number_tables import Rules, read_table  # noqa: E402

passed = failed = 0


def check(name, ok, detail=""):
    global passed, failed
    if ok:
        passed += 1
    else:
        failed += 1
        print(f"FAIL  {name}  {detail}")


def run(*args):
    return subprocess.run([sys.executable, str(SCRIPT), "--rules", str(RULES)] + [str(a) for a in args],
                          capture_output=True, text=True)


SEGMENTS = ["chrom", "start", "end", "total_copies", "allelic_reading", "state_against_expected"]
ACQUIRED = "one parent (acquired or constitutional)"


def segments(path, rows):
    path.write_text("# a note\n" + "\t".join(SEGMENTS) + "\n"
                    + "".join("\t".join(map(str, r)) + "\n" for r in rows))
    return path


def main():
    least = Rules(RULES).f(step.RULE)
    with tempfile.TemporaryDirectory(prefix="run_mates_") as tmp:
        tmp = Path(tmp)
        own = tmp / "own"
        own.mkdir()
        table = own / "S.cn_h1.arms.tsv"
        text = ("# first note\n# second note\nchrom\tstart\tend\tlast\n"
                "chrA\t0\t1000\ta\nchrA\t1000\t2000\tb\nchrB\t0\t1000\tc\nchrC\t0\t1000\td\nchrD\t0\t1000\te\n")
        table.write_text(text)
        stretches = own / "S.cn_allele_segments.tsv"
        stretches.write_text("chrom\tarm\tstart\tend\nchrA\tp\t0\t400\nchrA\tp\t400\t1000\n")
        one = segments(tmp / "one.tsv", [
            ("chrA", 0, 300, 2, ACQUIRED, "one parent"), ("chrA", 300, 500, 2, ACQUIRED, "unchanged"),
            ("chrA", 500, 2000, 2, "balanced", "unchanged"), ("chrB", 0, 499, 2, ACQUIRED, "one parent"),
            ("chrB", 499, 1000, 2, "balanced", "unchanged"), ("chrC", 0, 1000, 1, "one parent", "loss"),
            ("chrD", 0, 1000, 4, "one parent", "one parent")])
        two = segments(tmp / "two.tsv", [
            ("chrA", 0, 1000, 2, ACQUIRED, "one parent"), ("chrC", 0, 1000, 3, ACQUIRED, "gain"),
            ("chrB", 0, 1000, 2, "one parent-like words that do not begin so"[::-1], "unchanged")])
        out = tmp / "out"
        done = run("--table", table, stretches, "--run-mate", one, two, "--out-dir", out)
        check("1 the step runs", done.returncode == 0, done.stderr[-300:])
        lines = (out / table.name).read_text().split("\n")
        given = text.split("\n")
        check("1 the head lines stay, one line of the step after them says what the columns are, and that they "
              "feed no rule", lines[:2] == given[:2] and lines[2].startswith("# copy_number_run_mates.py ")
              and "feed no rule" in lines[2] and f"at least {least:g}" in lines[2], lines[2])
        check("1 the columns stand at the end; every row and every other cell is as it was",
              lines[3] == given[2] + "\t" + "\t".join(step.COLUMNS)
              and ["\t".join(ln.split("\t")[:4]) for ln in lines[4:-1]] == given[3:-1], str(lines[3:5]))
        rows = read_table(out / table.name)
        said = [tuple(r[c] for c in step.COLUMNS) for r in rows]
        check("(the rule asks for half of the row)", least == 0.5, str(least))
        check("2 a row that both run-mates cover, one of them by two regions side by side that make exactly half: "
              "two, and the largest share", said[0] == ("2", "2", "1.00"), str(said[0]))
        check("2 the next row, which neither reaches: none; a region that ends where the row begins does not count",
              said[1] == ("2", "0", "0.00"), str(said[1]))
        check("2 a region just short of half does not count, and its share is written",
              said[2] == ("2", "0", "0.50"), str(said[2]))
        check("3 one parent under a loss or a gain is not at unchanged copies", said[3] == ("2", "0", "0.00"),
              str(said[3]))
        check("3 one parent at the copies expected of a doubled genome counts", said[4] == ("2", "1", "1.00"),
              str(said[4]))
        said = [tuple(r[c] for c in step.COLUMNS) for r in read_table(out / stretches.name)]
        check("2 the table of stretches is completed the same way, by its own rows",
              said == [("2", "2", "1.00"), ("2", "1", "1.00")], str(said))

        done = run("--table", table, "--out-dir", tmp / "alone")
        said = {tuple(r[c] for c in step.COLUMNS) for r in read_table(tmp / "alone" / table.name)}
        check("4 without a run-mate: none compared, and the reason in the other two",
              done.returncode == 0 and said == {("0", step.NOT_ASSESSED, step.NOT_ASSESSED)}
              and step.NOT_ASSESSED.startswith("not assessed: "), str(said))
        done = run("--table", out / table.name, "--out-dir", tmp / "twice")
        check("4 a table that was completed before is refused", done.returncode != 0
              and "completed before" in done.stderr, done.stderr[-200:])
        done = run("--table", table, "--out-dir", own)
        check("4 the table handed in is never written over", done.returncode != 0 and "is the table itself" in done.stderr
              and table.read_text() == text, done.stderr[-200:])
        bent = tmp / "rules.tsv"
        bent.write_text(re.sub(rf"(?m)^{step.RULE}\t[^\t]+", f"{step.RULE}\t1.5", RULES.read_text()))
        done = subprocess.run([sys.executable, str(SCRIPT), "--rules", str(bent), "--table", str(table), "--out-dir",
                               str(tmp / "bent")], capture_output=True, text=True)
        check("4 a rule that is no share stops the step", done.returncode != 0 and step.RULE in done.stderr,
              done.stderr[-200:])
        short = tmp / "short.tsv"
        short.write_text("chrom\tstart\tend\nchrA\t0\t10\n")
        done = run("--table", table, "--run-mate", short, "--out-dir", tmp / "short_out")
        check("4 a table of segments without the readings of the fit stops the step, by name of the column",
              done.returncode != 0 and "allelic_reading" in done.stderr, done.stderr[-200:])

    # ---- 5 ---------------------------------------------------------------------
    fit = (REPO / "bin" / "copy_number_fit.py").read_text()
    karyotype = (REPO / "bin" / "copy_number_karyotype.py").read_text()
    state = karyotype.split("def state_of(", 1)[1].split("\ndef ", 1)[0]
    check("5 the words of the reading are those the fit writes",
          fit.count(f'"{ACQUIRED}" if total == normal else "{step.ONE_PARENT}"') == 2)
    check("5 the words of a changed state are those the fit writes",
          set(re.findall(r'return "([a-z ]+)"', state)) == set(step.CHANGED) | {"one parent", "unchanged"},
          str(re.findall(r'return "([a-z ]+)"', state)))

    # ---- 6 ---------------------------------------------------------------------
    module = (REPO / "modules" / "local" / "copy_number_run_mates.nf").read_text()
    check("6 the module takes the tables and those of the run-mates in folders of their own, names the script its "
          "command imports, and leaves the placeholder out",
          "path(tables, stageAs: 'own/*'), path(mates, stageAs: 'run_mates/*')" in module
          and "# imports copy_number_tables.py" in module and "!= 'NO_FILE'" in module)
    wiring = (REPO / "subworkflows" / "local" / "copy_number.nf").read_text()
    call = wiring.split("    COPY_NUMBER_RUN_MATES(", 1)[1].split("\n    )", 1)[0]
    check("6 the run-mates are those of the panel, by the hypothesis selected for each, the sample itself left out, "
          "sorted by sample",
          "panel_segments = COPY_NUMBER_SELECT.out.tables" in wiring and ".combine(panel_segments, by: 0)" in call
          and "pair[0] != meta.id" in call and ".sort    { pair -> pair[0] }" in call and "mates ?: [no_file]" in call)
    others = [name for name in ("COPY_NUMBER_PLOT", "COPY_NUMBER_SELECT", "COPY_NUMBER_CROSSCHECK")
              if "COPY_NUMBER_RUN_MATES" in wiring.split(f"\n    {name}(", 1)[-1].split("\n    )", 1)[0]
              and f"\n    {name}(" in wiring]
    check("6 no step reads the completed tables: they go to the report alone", not others, str(others))
    config = (REPO / "conf" / "modules.config").read_text()
    block = config.split("withName: COPY_NUMBER_FIT {", 1)[1].split("\n    }", 1)[0]
    check("6 the fit no longer publishes the tables this step completes",
          "fn.endsWith('.cn_allele_segments.tsv') || fn.endsWith('.arms.tsv')) ? null : fn" in block
          and re.search(r"withName: '[A-Z_|]*COPY_NUMBER_RUN_MATES[A-Z_|]*'", config) is not None)
    inputs = read_table(REPO / "assets" / "report_inputs.tsv")
    steps = {r["kind"]: r["step"] for r in inputs}
    check("6 the kinds of file name the step that publishes them",
          steps["cn_allele_segments"] == steps["cn_hypothesis_arms"] == "COPY_NUMBER_RUN_MATES")
    listed = {}
    for r in read_table(REPO / "assets" / "report_columns.tsv"):
        listed.setdefault(r["table"], []).append(r["column"])
    check("6 the report lists the columns for both tables",
          all(set(step.COLUMNS) <= set(listed[t]) for t in ("cn_arms", "cn_stretches")))
    workflow = (REPO / "workflows" / "al_awgs.nf").read_text()
    check("6 the report is handed the completed tables",
          re.search(r"cn_hypothesis_arms\s+: cn_ran \? COPY_NUMBER\.out\.arms ", workflow) is not None
          and re.search(r"allele_segments = COPY_NUMBER_RUN_MATES\.out\.allele_segments", wiring) is not None)
    print(f"{passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
