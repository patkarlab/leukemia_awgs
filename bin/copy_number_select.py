#!/usr/bin/env python3
"""
copy_number_select.py

The hypothesis of the copy number fit that later steps read, under one fixed
set of file names, with a record of which hypothesis it is and who chose it.

The fit writes every hypothesis as a complete result and names one as the
default of its rule. A reader may take another: the sample sheet then names
it (column copy_number_hypothesis), and this step is run again. Nothing is
computed here and no hypothesis is refused: the step copies the files of the
chosen hypothesis and says, in every file, which one they are.

  <sample>.cn_selected.tsv             one row: the hypothesis, who chose it
                                       (the rule, or the reader in the sample
                                       sheet), the default of the rule and
                                       what decided it, how the chosen one
                                       stands against the default, its
                                       karyotype line, ploidy and purity
  <sample>.cn_selected.segments.tsv    the segment and arm tables of that
  <sample>.cn_selected.arms.tsv        hypothesis, with its number as the
                                       first column of every row
  <sample>.cn_selected.karyotype.json  its karyotype record, with the
  <sample>.cn_selected.karyotype.txt   selection written into it

A step that reads copy state reads these files and writes the column
`hypothesis` (and `selected_by`) into its own table, so that the table says
which hypothesis it rests on and can be made again for another.

A hypothesis that the index does not hold stops the step, with the list of
those it holds.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from copy_number_tables import die, read_table, write_table  # noqa: E402

__version__ = "0.1.0"

BY_RULE = "the rule (default of the fit)"
BY_READER = "the reader (sample sheet)"
SELECTED_COLUMNS = ["sample", "hypothesis", "hypotheses_in_index", "selected_by", "default_hypothesis",
                    "what_decided_the_default", "relation_to_default", "karyotype", "ploidy", "chromosomes",
                    "purity", "purity_interval", "statement"]


def parse_choice(text: str):
    """'' or 'default': the rule's default (None). '3' or 'h3': hypothesis 3."""
    t = str(text or "").strip().lower()
    if t in ("", "default"):
        return None
    if t.startswith("h"):
        t = t[1:]
    if not t.isdigit():
        die(f"copy_number_hypothesis '{text}': give the number of a hypothesis of the index (3 or h3), "
            "or leave it empty for the default of the rule")
    return int(t)


def select(index: list, choice):
    """The chosen row and the default row of the index."""
    defaults = [r for r in index if r["default"] == "yes"]
    if len(defaults) != 1:
        die(f"the index names {len(defaults)} default hypotheses; it must name one")
    default = defaults[0]
    if choice is None:
        return default, default
    for r in index:
        if int(r["hypothesis"]) == choice:
            return r, default
    listed = "; ".join(f"{r['hypothesis']}: {r['karyotype'].split(' [')[0]}"
                       for r in sorted(index, key=lambda r: int(r["hypothesis"])))
    die(f"hypothesis {choice} is not in the index. It holds: {listed}")


def notes_of(path) -> list:
    """Note lines of a table (without the leading '# ')."""
    out = []
    with open(path) as fh:
        for ln in fh:
            if not ln.startswith("#"):
                break
            out.append(ln[1:].strip())
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    ap.add_argument("--sample", required=True)
    ap.add_argument("--index", required=True, type=Path, help="<sample>.cn_hypotheses.tsv")
    ap.add_argument("--fit-dir", required=True, type=Path, help="folder with the files of every hypothesis")
    ap.add_argument("--hypothesis", default="", help="number of the hypothesis to take; empty: the rule's default")
    ap.add_argument("--out-dir", required=True, type=Path)
    args = ap.parse_args(argv)
    index = read_table(args.index)
    if not index:
        die(f"{args.index}: no hypothesis")
    choice = parse_choice(args.hypothesis)
    row, default = select(index, choice)
    k = int(row["hypothesis"])
    by = BY_RULE if choice is None else BY_READER
    if row is default:
        statement = ("the default of the rule" if choice is None
                     else "the reader named the hypothesis that is also the default of the rule")
    else:
        statement = (f"not the default of the rule, which is hypothesis {default['hypothesis']} "
                     f"({default['karyotype'].split(' [')[0]}); this one stands against it as: "
                     f"{row['relation_to_default']}")
    head = f"selected hypothesis {k} of {len(index)}; selected by {by}; {statement}"
    # every file of the hypothesis must be there before anything is written
    for kind in ("segments.tsv", "arms.tsv", "karyotype.json"):
        if not (args.fit_dir / f"{args.sample}.cn_h{k}.{kind}").is_file():
            die(f"hypothesis {k} has no {kind} file in {args.fit_dir}")
    args.out_dir.mkdir(parents=True, exist_ok=True)
    prefix = args.out_dir / f"{args.sample}.cn_selected"
    write_table(Path(f"{prefix}.tsv"), SELECTED_COLUMNS, [{
        "sample": args.sample, "hypothesis": k, "hypotheses_in_index": len(index), "selected_by": by,
        "default_hypothesis": default["hypothesis"], "what_decided_the_default": row["what_decided_the_default"],
        "relation_to_default": row["relation_to_default"], "karyotype": row["karyotype"], "ploidy": row["ploidy"],
        "chromosomes": row["chromosomes"], "purity": row["purity"], "purity_interval": row["purity_interval"],
        "statement": statement,
    }], notes=[f"copy_number_select.py {__version__}; the hypothesis of {args.index.name} that later steps read",
               "a step that reads copy state writes the columns hypothesis and selected_by into its own table"])
    for kind in ("segments", "arms"):
        src = args.fit_dir / f"{args.sample}.cn_h{k}.{kind}.tsv"
        rows = read_table(src)
        columns = ["hypothesis"] + (list(rows[0].keys()) if rows else [])
        write_table(Path(f"{prefix}.{kind}.tsv"), columns, [dict(r, hypothesis=k) for r in rows],
                    notes=[head] + notes_of(src))
    src = args.fit_dir / f"{args.sample}.cn_h{k}.karyotype.json"
    with open(src) as fh:
        record = json.load(fh)
    record.update(selected_by=by, selection_statement=statement, hypotheses_in_index=len(index),
                  default_hypothesis=int(default["hypothesis"]))
    with open(f"{prefix}.karyotype.json", "w") as fh:
        json.dump(record, fh, indent=1, sort_keys=True)
        fh.write("\n")
    src_txt = args.fit_dir / f"{args.sample}.cn_h{k}.karyotype.txt"
    with open(f"{prefix}.karyotype.txt", "w") as fh:
        fh.write(head + "\n")
        if src_txt.is_file():
            fh.write(src_txt.read_text())
        else:
            fh.write(record.get("line", "") + "\n")
    print(f"{args.sample}: hypothesis {k} of {len(index)} selected by {by}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
