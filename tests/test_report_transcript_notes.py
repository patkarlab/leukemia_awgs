#!/usr/bin/env python3
"""
test_report_transcript_notes.py

Consequence and description of a variant can be of two transcripts: both are named then,
each beside its own (bin/report_builder/transcript_notes.py, rule other_transcript of
assets/report_forms.tsv). Every name is made up.
"""

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "bin" / "report_builder"))
import build_report  # noqa: E402
import column_store  # noqa: E402
import report_config  # noqa: E402
import transcript_notes  # noqa: E402

passed = failed = 0
SAY = "on {transcript}, other transcript"
RULE = {"columns": [("own", ["SELECT", "PLUS", "ID"]), ("tool_a", ["A"]), ("tool_b", ["B"])], "change": "C"}


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
    else:
        failed += 1
        print(f"FAIL  {name}  {detail}")


def one(select=".", plus=".", identity="ENST00000000001", a=".", b=".", change="ENST00000000001.2:c.92C>G"):
    names = ["SELECT", "PLUS", "ID", "A", "B", "C"]
    made = transcript_notes.make(RULE, column_store.table_of(names, dict(zip(names, ([x] for x in (select, plus, identity, a, b, change)))), 1), SAY)
    return made["own"][0], made["tool_a"][0], made["tool_b"][0]


NO = ("none", "none", "none")
check("one transcript under its two names: nothing is said", one(select="NM_000001.4", a="NM_000001.4:c.92C>G", b="chr(NM_000001.4):c.92C>G") == NO)
check("another version of it is no other transcript", one(select="NM_000001.4", a="NM_000001.5:c.95C>G") == NO)
got = one(plus="NM_000002.4", a="NM_000003.2:c.-4+581C>G")
check("two transcripts: each says its own", got == ("on NM_000002.4, other transcript", "on NM_000003.2, other transcript", "none"), got)
got = one(a="NR_000004.1:n.331-7T>C")
check("a consequence without a name of RefSeq is named by its own identifier", got[0] == "on ENST00000000001, other transcript" and got[1] == "on NR_000004.1, other transcript", got)
check("the same change under two names: they can be one transcript, nothing is said", one(a="NM_000003.2:c.92C>G") == NO)
got = one(select="NM_000001.4", a="NM_000001.4:c.92C>G", b="NC_000001.11(NM_000009.1):c.7C>G")
check("the first description decides what is said beside the consequence", got == ("none", "none", "on NM_000009.1, other transcript"), got)
got = one(select="NM_000001.4", b="NC_000001.11(NM_000009.1):c.7C>G")
check("without the first one it is the next", got == ("on NM_000001.4, other transcript", "none", "on NM_000009.1, other transcript"), got)
check("no description, or no transcript: nothing is said", one() == NO and one(identity=".", a="NM_000003.2:c.1A>G") == NO)

cfg = report_config.ReportConfig(REPO / "assets")
wording = build_report.texts(cfg)
for table in ("variants_pass", "variants_all", "germline_candidates"):
    form = cfg.form_of(table)
    made = [n for n, _c in form["other_transcript"]["columns"]]
    listed = {c["column"] for c in cfg.columns[table]}
    said = {n for of in form["remarks"].values() for n in of} - {"partly_covered", "strand_line"}  # the words of the gene: test_partly_covered.py; of the strands: test_normal_reads.py
    check(f"{table}: every column of the rule stands beside a cell and is described", set(made) == said <= listed, (made, said))
    check(f"{table}: the consequence has its own", form["remarks"]["Consequence"] == [made[0]])
check("the words name the transcript", wording["other_transcript"].format(transcript="X") == "on X, other transcript")
try:
    build_report.transcript_cells("t", RULE, column_store.table_of(["ID"], {"ID": ["x"]}, 1), wording)
    check("a table without the columns is refused", False)
except build_report.BuildError as exc:
    check("a table without the columns is refused, by name", "SELECT" in str(exc))

print(f"test_report_transcript_notes: {passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
