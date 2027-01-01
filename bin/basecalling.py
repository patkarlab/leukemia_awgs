#!/usr/bin/env python3
"""
basecalling.py

How the reads of a sample were basecalled, from the heads of the files the sequencer wrote, beside the normals it is read with.

  basecalling.py --sample ID --reads FOLDER_OR_BAM --rules normal_admission_rules.tsv [--normals basecalling.tsv] --out TABLE

The laboratory compares a sample with healthy people: counts, limits and lists were all made from reads of one basecalling model. Reads
of another model carry other errors, and so other false changes. So the model, the model for the modified bases, the software with its
version, the kit, the type of the flow cell, the reference and the target file are read from the head of every file; what the files do not
name is written "not named in the files". Only these items are written: no run, flow cell, device, library or sample of the head.

The output is one line: what was read, and whether the sample was basecalled as the normals were. Which items decide that and which are only
said are rows of the rules (other_<item>: "not taken" decides, "said" is named beside it). It is a statement: nothing is filtered by it.

tools/normals.py uses the same functions before a healthy person is taken among the normals, and writes the table of the normals.
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import cnv_normals        # noqa: E402

__version__ = "1.0.0"

# item: its name in a sentence
ITEMS = {"basecall_model": "basecalling model", "modified_model": "model for the modified bases", "software": "software", "kit": "kit", "flow_cell_type": "flow cell type",
         "reference": "reference", "target_file": "target file"}
RULES = tuple(f"other_{item}" for item in ITEMS)
NOT_NAMED = "not named in the files"
NORMALS = ("normal", *ITEMS, "files")
COLUMNS = ("sample", "against_normals", "statement", *ITEMS, "files", "normals")
CALLERS = ("minknow", "dorado", "guppy", "bonito")
SAME, OTHER, NOT_COMPARED = "the same", "another", "not compared"


class BasecallingError(cnv_normals.CnvError):
    pass


def of_head(head):
    """{item: value, or None} of the head of one file, given as pysam's dictionary."""
    found = {item: set() for item in ITEMS}
    for group in head.get("RG", []):
        said = dict(word.split("=", 1) for word in group.get("DS", "").split() if "=" in word)
        for item, key in (("basecall_model", "basecall_model"), ("modified_model", "modbase_models")):
            if said.get(key):
                found[item].add(said[key])
    for program in head.get("PG", []):
        name = program.get("PN") or program.get("ID", "")
        if name.lower() in CALLERS:
            found["software"].add(f"{name} {program.get('VN', 'without a version')}")
    # the kit, the flow cell type and the target file have no field of their own: they are taken where a command or a remark names them
    text = " ".join([p.get("CL", "") for p in head.get("PG", [])] + list(head.get("CO", [])))
    found["kit"].update(re.findall(r"\b(?:SQK|EXP)-[A-Z0-9]+(?:-[A-Z0-9]+)*", text))
    found["flow_cell_type"].update(re.findall(r"\bFLO-[A-Z0-9]+", text))
    found["target_file"].update(re.findall(r"([^\s/=\"']+\.bed)\b", text))
    sequences = head.get("SQ", [])
    if sequences:
        found["reference"].add(f"{len(sequences)} sequences from {sequences[0]['SN']}, {sum(int(s['LN']) for s in sequences):,} bases")
    return {item: ", ".join(sorted(values)) or None for item, values in found.items()}


def files_of(reads):
    """The files the pipeline reads for a sample: the BAM files that lie directly in the folder, or the one file."""
    reads = Path(reads)
    found = sorted(reads.glob("*.bam")) if reads.is_dir() else [reads]
    if not found:
        raise BasecallingError("the folder of the sequencer's files holds no BAM file")
    return found


def read(reads):
    """({item: what the files name}, number of files). Files that differ are all named, with how many say so."""
    import pysam
    heads = []
    for path in files_of(reads):
        with pysam.AlignmentFile(str(path), check_sq=False) as bam:
            heads.append(of_head(bam.header.to_dict()))
    return together(heads), len(heads)


def together(heads):
    out = {}
    for item in ITEMS:
        seen = Counter(h[item] or NOT_NAMED for h in heads)
        out[item] = next(iter(seen)) if len(seen) == 1 else "; ".join(f"{value} ({n} of {len(heads)} files)" for value, n in seen.most_common())
    return out


def compare(own, normals, rules):
    """(the same, another or not compared; the items that decide and differ; those that are only said), each difference as a sentence."""
    if not normals:
        return NOT_COMPARED, [], []
    decide, said, unread = [], [], []
    for item, label in ITEMS.items():
        theirs = sorted({r[item] for r in normals})
        decides = rules[f"other_{item}"] == "not taken"
        if NOT_NAMED in (own[item], *theirs):
            unread += [label] if decides else []
        elif theirs != [own[item]]:
            (decide if decides else said).append(f"{label}: {own[item]} here, {' or '.join(theirs)} in the normals")
    return OTHER if decide else NOT_COMPARED if unread else SAME, decide, said


def sentence(verdict, decide, said, normals):
    if not normals:
        return "no normals to compare with"
    if verdict == NOT_COMPARED:
        return "; ".join(["not compared: the files do not name the model", *said])
    return "; ".join((["basecalled as the normals were"] if verdict == SAME else ["not basecalled as the normals were", *decide]) + said)


def read_normals(path):
    _head, columns, rows = cnv_normals.read_table(path, NORMALS)
    return [dict(zip(columns, r)) for r in rows]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sample", required=True)
    ap.add_argument("--reads", required=True, help="the folder of the sequencer's BAM files, or one BAM file")
    ap.add_argument("--rules", required=True)
    ap.add_argument("--normals", help="the same items of the normals; without it nothing is compared")
    ap.add_argument("--out", required=True)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    a = ap.parse_args(argv)
    try:
        rules = cnv_normals.read_rules(a.rules, RULES)
        normals = read_normals(a.normals) if a.normals else []
        own, files = read(a.reads)
        verdict, decide, said = compare(own, normals, rules)
        cnv_normals.write_table(a.out, {}, COLUMNS, [(a.sample, verdict, sentence(verdict, decide, said, normals), *(own[i] for i in ITEMS), files, len(normals))])
    except cnv_normals.CnvError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(f"{files} files read")
    return 0


if __name__ == "__main__":
    sys.exit(main())
