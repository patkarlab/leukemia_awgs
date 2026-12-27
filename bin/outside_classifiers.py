#!/usr/bin/env python3
"""
outside_classifiers.py

One table of what the outside classifiers of the multiome tool said of a case,
from the files the tool wrote: which classifiers, which files and which columns
are rows of assets/multiome_outside_classifiers.tsv. A classifier that was left
out has its row too, with the reason.

Read: classifiers/r_classifiers_status.json and the classifiers' own tables
under the tool's folder, and r_classifier_calls of the tool's summary, which
holds the results the tool shows on its page for the lineage it reads the
sample in.

Written: <case>.outside_classifiers.tsv with the columns sample, tool, result,
status, call, score, detail, shown_by_tool, reason, use_note.
  status         assessed; not assessed (the tool did not finish it, reason
                 says how it ended); not run (left out, reason says why)
  shown_by_tool  yes or no: the tool shows the row on its page. A classifier
                 of one lineage is run on every sample; its answer means
                 nothing for a sample of another lineage, and the tool leaves
                 it off its page.
No cell is empty. The result feeds no rule.

Usage
-----
  outside_classifiers.py --case ID --folder ID.sparsh_multiome --summary FILE \\
      --table assets/multiome_outside_classifiers.tsv --use-note TEXT --out FILE
"""

import argparse
import csv
import json
import sys
from pathlib import Path

__version__ = "0.1.1"

TABLE_COLUMNS = ("order", "tool", "result", "run", "file", "status_key", "call", "score", "detail", "shown_as",
                 "reason", "note")
OUT_COLUMNS = ("sample", "tool", "result", "status", "call", "score", "detail", "shown_by_tool", "reason", "use_note")
NONE, BY_CALL, NO_CALL, NOT_APPLICABLE = "none", "named by the call", "no call", "not applicable"
NO_SCORE_FOR = BY_CALL + ", none for "       # and then the answer that has no column of its own
STATUS_FILE = "r_classifiers_status.json"


class OutsideError(Exception):
    pass


def read_table(path) -> list:
    with open(path) as fh:
        rows = [ln.rstrip("\n").split("\t") for ln in fh if ln.strip() and not ln.startswith("#")]
    if not rows or tuple(rows[0]) != TABLE_COLUMNS or any(len(r) != len(TABLE_COLUMNS) or "" in r for r in rows):
        raise OutsideError(f"{path}: the columns are {', '.join(TABLE_COLUMNS)}, and no cell is empty")
    out = [dict(zip(TABLE_COLUMNS, r)) for r in rows[1:]]
    if any(r["run"] not in ("yes", "no") or (r["run"] == "no") != (r["reason"] != NONE) for r in out):
        raise OutsideError(f"{path}: run is yes or no, and a classifier that is left out has a reason")
    return sorted(out, key=lambda r: int(r["order"]))


def first_row(path) -> dict:
    """The one row of a table a classifier wrote, its names without quotes."""
    with open(path, newline="") as fh:
        rows = [r for r in csv.reader(fh, delimiter="\t") if r]
    if len(rows) != 2 or len(rows[0]) != len(rows[1]):
        raise OutsideError(f"{path.name}: a header and one row are expected")
    return dict(zip(rows[0], rows[1]))


def stated(text) -> bool:
    return str(text).strip() not in ("", "NA", "nan", "None")


def short(text) -> str:
    """A number with at most four digits after the point; any other text as it is."""
    try:
        return f"{float(text):.4f}".rstrip("0").rstrip(".")
    except ValueError:
        return " ".join(str(text).split())


def result_of(row, folder, status, shown) -> dict:
    ended = str(status.get(row["status_key"], "no entry in the tool's status file"))
    path = folder / "classifiers" / row["file"]
    if not ended.startswith("completed") or not path.is_file():
        said = ended if path.is_file() or not ended.startswith("completed") else f"{ended}, and no file {row['file']}"
        return {"status": "not assessed", "call": NOT_APPLICABLE, "score": NOT_APPLICABLE, "detail": NOT_APPLICABLE,
                "shown_by_tool": "no", "reason": f"the tool says: {' '.join(said.split())}"}
    cells = first_row(path)
    details = [] if row["detail"] == NONE else [d.partition("=")[::2] for d in row["detail"].split("|")]
    calls = row["call"].split("|")
    absent = [c for c in calls + [c for _l, c in details] if c not in cells]
    if absent:
        raise OutsideError(f"{row['file']}: no column {', '.join(absent)}")
    call = next((cells[c] for c in calls if stated(cells[c])), None)
    wanted = row["score"]
    if wanted.startswith(NO_SCORE_FOR):
        wanted = NONE if call == wanted[len(NO_SCORE_FOR):] else BY_CALL
    if wanted == NONE:
        score = NOT_APPLICABLE
    else:
        column = call if wanted == BY_CALL else wanted
        if call is not None and column not in cells:
            raise OutsideError(f"{row['file']}: no column {column}")
        score = short(cells[column]) if call is not None and stated(cells[column]) else NOT_APPLICABLE
    return {"status": "assessed", "call": call if call is not None else NO_CALL, "score": score,
            "detail": "; ".join(f"{label} {short(cells[c])}" for label, c in details if stated(cells[c])) or NONE,
            "shown_by_tool": "yes" if row["shown_as"] in shown else "no", "reason": NOT_APPLICABLE}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--case", required=True)
    ap.add_argument("--folder", required=True, type=Path)
    ap.add_argument("--summary", required=True, type=Path)
    ap.add_argument("--table", required=True, type=Path)
    ap.add_argument("--use-note", required=True)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)
    try:
        table = read_table(args.table)
        status_file = args.folder / "classifiers" / STATUS_FILE
        status = json.loads(status_file.read_text()) if status_file.is_file() else {}
        shown = json.loads(args.summary.read_text()).get("r_classifier_calls") or {}
        rows = []
        for row in table:
            made = {"status": "not run", "call": NOT_APPLICABLE, "score": NOT_APPLICABLE, "detail": NOT_APPLICABLE,
                    "shown_by_tool": "no", "reason": row["reason"]} if row["run"] == "no" \
                else result_of(row, args.folder, status, shown)
            rows.append(dict(made, sample=args.case, tool=row["tool"], result=row["result"], use_note=args.use_note))
        with open(args.out, "w") as out:
            out.write(f"# outside_classifiers.py {__version__}; run by the multiome tool on the expression it predicts "
                      f"from methylation, not on measured expression; the result feeds no rule\n")
            out.write("\t".join(OUT_COLUMNS) + "\n")
            for row in rows:
                out.write("\t".join(row[c] for c in OUT_COLUMNS) + "\n")
    except (OutsideError, OSError, ValueError) as exc:
        sys.stderr.write(f"outside_classifiers.py: {exc}\n")
        return 1
    # what the status row and the log say: how many ran, and which were left out
    ran = list(dict.fromkeys(r["tool"] for r in rows if r["status"] == "assessed"))
    failed = [t for t in dict.fromkeys(r["tool"] for r in rows if r["status"] == "not assessed") if t not in ran]
    left = list(dict.fromkeys(r["tool"] for r in rows if r["status"] == "not run"))
    print(f"outside classifiers run by the tool on its predicted expression: {', '.join(ran) or 'none'}"
          + (f"; not assessed: {', '.join(failed)}" if failed else "") + f"; not run: {', '.join(left) or 'none'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
