#!/usr/bin/env python3
"""
score_oncovi.py

Oncogenicity scoring (OncoVI, the implementation of Horak et al. 2022) for the
selected rows of the all-rows small-variant table. Writes the table again with
four columns added to every row; no row is removed.

  oncovi_points, oncovi_classification, oncovi_criteria
  oncovi_status   "scored", or "not scored: <reason>"
On a row that was not scored the three value columns read "not scored"; no
cell is left empty.

Rows outside the selection read "not scored: not in the selection (...)".
The selected rows are scored in chunks, several at a time. OncoVI stops on
the first row it cannot handle; a chunk that fails is therefore split in two
and each half run again, down to the single row, which then reads
"not scored: OncoVI could not score this row (<its last message>)". A row
OncoVI silently leaves out of its result reads "not scored: OncoVI returned
no result for this row".

OncoVI is a pinned external dependency (--oncovi-dir, a clone with its
resources prepared). Its commit and the date of its resources are written
above the header. The input sheet is described by the columns table
(assets/oncovi_input_columns.tsv). This script needs pandas and openpyxl and
runs in OncoVI's own environment.
"""
from __future__ import annotations

import argparse
import csv
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

__version__ = "0.3.1"
OUT_COLS = ["oncovi_points", "oncovi_classification", "oncovi_criteria", "oncovi_status"]
NOT_SCORED = "not scored"


def key_of(row):
    return (row["chrom"], row["pos"], row["ref"], row["alt"])


def load_columns(path):
    rows = [ln.rstrip("\n").split("\t") for ln in open(path) if ln.strip() and not ln.startswith("#")]
    head = rows[0]
    out = []
    for r in rows[1:]:
        d = dict(zip(head, r + [""] * (len(head) - len(r))))
        out.append((d["oncovi_column"], d["table_column"], d["transform"]))
    return out


def sheet_row(row, columns):
    out = {}
    for name, col, transform in columns:
        v = "" if transform == "blank" else row.get(col, "")
        v = "" if v == "." else v
        if transform == "strip_chr" and v.startswith("chr"):
            v = v[3:]
        out[name] = v
    return out


def identifier(row, columns):
    s = sheet_row(row, columns)
    return f"{s['CHROM']}_{s['POS']}_{s['REF']}_{s['ALT']}"


class Scorer:
    def __init__(self, oncovi_dir, python, columns, workdir):
        self.dir = Path(oncovi_dir).resolve()
        self.python = python
        self.columns = columns
        # Absolute: OncoVI is started from inside the chunk's folder, so a
        # relative working folder (the pipeline passes ".") would give it a
        # sheet path that does not exist from there.
        self.work = Path(workdir).resolve()
        self.n = 0
        self.runs = 0

    def run(self, rows):
        """{key: (points, class, criteria, status)} for these rows."""
        import pandas as pd
        self.n += 1
        tag = f"c{self.n}"
        d = self.work / tag
        d.mkdir(parents=True, exist_ok=True)
        sheet = d / f"{tag}.xlsx"
        frame = pd.DataFrame([sheet_row(r, self.columns) for r in rows])
        frame["POS"] = frame["POS"].astype(int)
        frame.to_excel(sheet, index=False)
        self.runs += 1
        p = subprocess.run([self.python, str(self.dir / "src" / "03_OncoVI_SOP.py"), "-i", str(sheet),
                            "-r", str(self.dir / "resources"), "-d", tag],
                           cwd=d, capture_output=True, text=True)
        result = d / f"{tag}_OncoVI" / f"{tag}_OncoVI_eval.csv"
        if p.returncode != 0 or not result.is_file():
            if len(rows) == 1:
                lines = [ln.strip() for ln in (p.stderr or p.stdout).splitlines() if ln.strip()]
                why = lines[-1][:160].replace("\t", " ") if lines else f"exit {p.returncode}"
                return {key_of(rows[0]): (NOT_SCORED, NOT_SCORED, NOT_SCORED,
                                          f"not scored: OncoVI could not score this row ({why})")}
            half = len(rows) // 2
            out = self.run(rows[:half])
            out.update(self.run(rows[half:]))
            return out
        scored = {}
        with open(result, newline="") as fh:
            for r in csv.DictReader(fh):
                scored[r["new_identifier"]] = (r["Points"], r["Classification"], r["Criteria"], "scored")
        out = {}
        for r in rows:
            out[key_of(r)] = scored.get(identifier(r, self.columns)) or \
                (NOT_SCORED, NOT_SCORED, NOT_SCORED,
                 "not scored: OncoVI returned no result for this row")
        return out


def provenance(oncovi_dir, clone_state=None):
    """clone_state: the line of bin/check_pinned_clone.py, when the step ran it."""
    d = Path(oncovi_dir)
    import datetime
    import os
    quiet = dict(os.environ, GIT_OPTIONAL_LOCKS="0")     # never write to the clone
    if clone_state:
        res = d / "resources"
        newest = max((f.stat().st_mtime for f in res.iterdir() if f.is_file()), default=0)
        date = datetime.date.fromtimestamp(newest).isoformat() if newest else "unknown"
        return f"OncoVI {clone_state}; resources last prepared {date}"
    commit = subprocess.run(["git", "-C", str(d), "log", "-1", "--format=%h %cs"],
                            capture_output=True, text=True, env=quiet).stdout.strip() or "unknown"
    res = d / "resources"
    newest = max((f.stat().st_mtime for f in res.iterdir() if f.is_file()), default=0)
    date = datetime.date.fromtimestamp(newest).isoformat() if newest else "unknown"
    changed = subprocess.run(["git", "-C", str(d), "status", "--short"],
                             capture_output=True, text=True, env=quiet).stdout.strip().splitlines()
    local = f" ({len(changed)} file(s) of the clone differ from that commit)" if changed else ""
    return f"OncoVI commit {commit}{local}; resources last prepared {date}"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--table", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--columns-table", required=True, type=Path)
    ap.add_argument("--oncovi-dir", required=True, type=Path)
    ap.add_argument("--oncovi-python", default=sys.executable)
    ap.add_argument("--chunk-rows", type=int, default=40)
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--workdir", type=Path)
    ap.add_argument("--clone-state", help="result line of check_pinned_clone.py, written into the table's note")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)
    if not (args.oncovi_dir / "src" / "03_OncoVI_SOP.py").is_file():
        sys.stderr.write(f"score_oncovi: no OncoVI under {args.oncovi_dir}\n")
        return 1
    columns = load_columns(args.columns_table)
    comments, rows = [], []
    with open(args.table, newline="") as fh:
        pos = fh.tell()
        line = fh.readline()
        while line.startswith("#"):
            comments.append(line)
            pos = fh.tell()
            line = fh.readline()
        fh.seek(pos)
        reader = csv.DictReader(fh, delimiter="\t")
        fields = reader.fieldnames
        need = {"chrom", "pos", "ref", "alt", "in_selection", "selection_reason"} | \
               {c for _, c, t in columns if t != "blank"}
        missing = sorted(need - set(fields))
        if missing:
            sys.stderr.write(f"score_oncovi: the table lacks: {', '.join(missing)}\n")
            return 1
        selected = [r for r in reader if r["in_selection"] == "yes"]
    with tempfile.TemporaryDirectory(dir=args.workdir) as tmp:
        scorer = Scorer(args.oncovi_dir, args.oncovi_python, columns, tmp)
        chunks = [selected[i:i + args.chunk_rows] for i in range(0, len(selected), args.chunk_rows)]
        results = {}
        with ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
            for part in pool.map(scorer.run, chunks):
                results.update(part)
    n_scored = sum(1 for v in results.values() if v[3] == "scored")
    with open(args.table, newline="") as fh, open(args.out, "w", newline="") as out:
        for c in comments:
            out.write(c)
        out.write(f"# score_oncovi.py {__version__}; {provenance(args.oncovi_dir, args.clone_state)}; "
                  f"scored on the selection only\n")
        for _ in comments:
            fh.readline()
        reader = csv.DictReader(fh, delimiter="\t")
        w = csv.DictWriter(out, fieldnames=fields + OUT_COLS, delimiter="\t", lineterminator="\n")
        w.writeheader()
        for r in reader:
            if r["in_selection"] == "yes":
                v = results.get(key_of(r)) or (NOT_SCORED,) * 3 + ("not scored: no result",)
            else:
                v = (NOT_SCORED,) * 3 + (f"not scored: not in the selection ({r['selection_reason']})",)
            r.update(dict(zip(OUT_COLS, v)))
            w.writerow(r)
    sys.stderr.write(f"score_oncovi: {len(selected)} selected rows, {n_scored} scored, "
                     f"{len(selected) - n_scored} not scored; {scorer.runs} OncoVI runs\n")
    # Gate: the tool stopping with an error on every selected row is a
    # failure of the tool or of the way it is called, not a property of the
    # rows. The step fails instead of delivering a table without a score.
    errors = [v[3] for v in results.values() if v[3].startswith("not scored: OncoVI could not score this row")]
    if selected and n_scored == 0 and len(errors) == len(results):
        sys.stderr.write(f"score_oncovi: ERROR: OncoVI stopped with an error on every one of the "
                         f"{len(selected)} selected rows. First: {errors[0] if errors else 'no result'}\n")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
