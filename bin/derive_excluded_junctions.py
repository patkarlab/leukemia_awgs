#!/usr/bin/env python3
"""
derive_excluded_junctions.py

Derives the list of artefact junctions from a cohort's own annotated tables
and writes assets/excluded_junctions.derived.tsv. Ported from
mm-awgs-nextflow/bin/derive_excluded_junctions.py; what differs is listed
under "Differences" below.

The criterion
-------------
A junction is an artefact when BOTH breakends agree within the distance
at which two rows are one junction (junction_tolerance_bp of the evidence
rules, --rules; --tolerance gives another value for a trial) in at least
--min-patients unrelated patients. Somatic breakpoints
do not recur to the base between people: repair at a real junction is
imprecise, so two patients who share a rearrangement share the intron, not
the base. Agreement this tight across unrelated people is a property of the
reference, the aligner or the germline, not of the leukaemias.

Recurrence of a gene pair is never the criterion and this script cannot be
used to make it one: it never looks at gene names to decide, and analyses
of one patient count once.

Two limits, which the output header repeats
-------------------------------------------
1. RAG-mediated breakpoints DO recur to the base between patients
   (STIL::TAL1, P2RY8::CRLF2, V(D)J joints, CDKN2A deletions). So:
     * a junction that any input row names by the dictionary, or reports as
       a lesion-table deletion, is written INACTIVE, and becomes active
       only when the marks table says "exclude";
     * every junction that touches an anchor or an anchor window is printed
       for a person to read, active or not.
2. A region is only as well covered as the cohort: a region enriched on
   aWGS_AL_v2 alone has been seen in three samples. The header states how
   many patients the list rests on.

Marks
-----
--marks names a hand-kept table (assets/excluded_junctions.marks.tsv) with
the columns CHROM_A, POS_A, CHROM_B, POS_B, MARK, DECIDED, NOTE. MARK is
"exclude" or "keep". "exclude" activates a named junction; "keep"
deactivates any junction. A mark that matches no derived junction is an
error: the table cannot outlive what it decides.

Input
-----
--annotated: annotated fusion tables (the annotator's columns chrom_a,
pos_a, chrom_b, pos_b, known_pair, lesion, anchor, gene_a, gene_b). They
must have been annotated WITHOUT this derived list, or what it removed
could never be derived again. --patient-column names the column that
identifies the patient; several names may be given and the first one a
table has is used, so stored replays (column "patient") and pipeline tables
(column "sample") can be mixed. --patient-groups declares identifiers that
belong to one patient.

No identifier is written to the output: a row carries the number of
patients, as in the hand list.

Differences from the myeloma script
-----------------------------------
  * same-chromosome junctions are considered when the breakends lie
    --min-intra-span (100 kb) or more apart; smaller ones are germline
    variation and alignment noise, a population-frequency problem;
  * rows are written active, not commented out, except as limit 1 says;
  * a named row is not dropped before clustering but carried, so that the
    list shows it and a mark can activate it;
  * the count is of patients, never of analyses.

Usage
-----
  derive_excluded_junctions.py \\
      --annotated tables/*.tsv --patient-column patient,sample \\
      --min-patients 2 \\
      --anchor-windows assets/aWGS_AL_v2_anchor_windows.tsv \\
      --marks assets/excluded_junctions.marks.tsv \\
      --output assets/excluded_junctions.derived.tsv
"""

from __future__ import annotations

import argparse
import csv
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evidence_rules  # noqa: E402

__version__ = "0.3.0"

RULES_TABLE = Path(__file__).resolve().parent.parent / "assets" / "al_evidence_rules.tsv"

OUT_COLUMNS = ["CHROM_A", "POS_A", "CHROM_B", "POS_B", "TOLERANCE",
               "SEEN_IN", "NOTE", "NAMED", "MARK"]
MARKS = ("exclude", "keep")


class DeriveError(Exception):
    pass


def load_groups(path):
    """Identifier -> group. An identifier in no group is its own patient."""
    groups = {}
    if path is None:
        return groups
    with open(path) as fh:
        for i, line in enumerate(fh):
            if not line.strip() or line.startswith("#"):
                continue
            for sid in line.replace(",", "\t").split("\t"):
                if sid.strip():
                    groups[sid.strip()] = f"group{i}"
    return groups


def load_windows(path):
    """[(anchor, chrom, gene_start, gene_end, window_start, window_end)]."""
    out = []
    if path is None:
        return out
    with open(path) as fh:
        for r in csv.DictReader((l for l in fh if not l.startswith("#")),
                                delimiter="\t"):
            s, e = int(r["gene_start"]), int(r["gene_end"])
            out.append((r["anchor"], r["chrom"], s, e,
                        s - int(r["window_left_bp"]),
                        e + int(r["window_right_bp"])))
    return out


def window_touch(windows, chrom, pos):
    """'ANCHOR window, N bp from the gene' for a breakend in a window and
    outside the gene; '' otherwise."""
    for anchor, c, gs, ge, ws, we in windows:
        if c == chrom and ws <= pos <= we and not gs <= pos <= ge:
            dist = gs - pos if pos < gs else pos - ge
            return f"{anchor} window, {dist} bp from the gene"
    return ""


def load_marks(path):
    out = []
    if path is None:
        return out
    with open(path) as fh:
        for n, line in enumerate(fh, 1):
            if not line.strip() or line.startswith("#"):
                continue
            f = line.rstrip("\n").split("\t")
            if len(f) < 6 or f[4] not in MARKS or not f[5].strip():
                raise DeriveError(
                    f"{path}:{n}: a mark needs CHROM_A, POS_A, CHROM_B, "
                    f"POS_B, MARK ({' or '.join(MARKS)}) and DECIDED")
            out.append({"ca": f[0], "pa": int(f[1]), "cb": f[2],
                        "pb": int(f[3]), "mark": f[4], "decided": f[5],
                        "line": n, "used": False})
    return out


def read_observations(paths, patient_columns, groups, min_intra_span):
    """(chrom_a, chrom_b) -> [observation], canonical orientation."""
    obs = defaultdict(list)
    n_rows = 0
    patients = set()
    for path in paths:
        with open(path) as fh:
            reader = csv.DictReader(fh, delimiter="\t")
            col = next((c for c in patient_columns
                        if c in (reader.fieldnames or [])), None)
            if col is None:
                raise DeriveError(
                    f"{path}: none of the patient columns "
                    f"{', '.join(patient_columns)}")
            for r in reader:
                n_rows += 1
                sid = (r.get(col) or "").strip()
                if not sid:
                    raise DeriveError(f"{path}: a row without a patient")
                patient = groups.get(sid, sid)
                patients.add(patient)
                ca, cb = r.get("chrom_a"), r.get("chrom_b")
                try:
                    pa, pb = int(r.get("pos_a")), int(r.get("pos_b"))
                except (TypeError, ValueError):
                    continue
                if not ca or not cb:
                    continue
                if ca == cb and abs(pa - pb) < min_intra_span:
                    continue
                ga, gb = r.get("gene_a", ""), r.get("gene_b", "")
                if (ca, pa) > (cb, pb):
                    ca, pa, cb, pb, ga, gb = cb, pb, ca, pa, gb, ga
                named = (r.get("known_pair") or "").strip()
                lesion = (r.get("lesion") or "").strip()
                obs[(ca, cb)].append({
                    "pa": pa, "pb": pb, "patient": patient, "ga": ga,
                    "gb": gb,
                    "named": named or (f"lesion: {lesion}" if lesion else ""),
                    "anchor": (r.get("anchor") or "").strip()})
    return obs, n_rows, patients


def cluster(obs, tolerance, min_patients):
    """Seeded clusters: every member within the tolerance of the seed on
    both breakends, so the median is within it of every member."""
    out = []
    for (ca, cb), pts in obs.items():
        pts.sort(key=lambda o: (o["pa"], o["pb"]))
        used = [False] * len(pts)
        for i, seed in enumerate(pts):
            if used[i]:
                continue
            members = [seed]
            used[i] = True
            for j in range(i + 1, len(pts)):
                if pts[j]["pa"] - seed["pa"] > tolerance:
                    break
                if used[j] or abs(pts[j]["pb"] - seed["pb"]) > tolerance:
                    continue
                members.append(pts[j])
                used[j] = True
            who = {m["patient"] for m in members}
            if len(who) < min_patients:
                continue
            sas = sorted(m["pa"] for m in members)
            sbs = sorted(m["pb"] for m in members)
            out.append({
                "ca": ca, "pa": sas[len(sas) // 2],
                "cb": cb, "pb": sbs[len(sbs) // 2],
                "n": len(who),
                "genes": f"{seed['ga'] or '.'} x {seed['gb'] or '.'}",
                "named": "; ".join(sorted({m["named"] for m in members
                                           if m["named"]})),
                "anchor": ", ".join(sorted({m["anchor"] for m in members
                                            if m["anchor"]})),
                "spread": f"{sas[-1] - sas[0]}/{sbs[-1] - sbs[0]} bp"})
    out.sort(key=lambda p: (-p["n"], p["ca"], p["pa"], p["cb"], p["pb"]))
    return out


def apply_marks(junctions, marks, tolerance):
    for j in junctions:
        j["mark"] = ""
        for m in marks:
            same = (m["ca"], m["cb"]) == (j["ca"], j["cb"]) and \
                abs(m["pa"] - j["pa"]) <= tolerance and \
                abs(m["pb"] - j["pb"]) <= tolerance
            flip = (m["cb"], m["ca"]) == (j["ca"], j["cb"]) and \
                abs(m["pb"] - j["pa"]) <= tolerance and \
                abs(m["pa"] - j["pb"]) <= tolerance
            if same or flip:
                m["used"] = True
                j["mark"] = f"{m['mark']} ({m['decided']})"
        j["active"] = (j["mark"].startswith("exclude")
                       or (not j["named"] and not j["mark"]))
    unused = [m for m in marks if not m["used"]]
    if unused:
        raise DeriveError(
            "mark(s) that match no derived junction, line(s) "
            + ", ".join(str(m["line"]) for m in unused))


def render(junctions, args, n_rows, n_patients) -> str:
    n_active = sum(1 for j in junctions if j["active"])
    head = [
        "# excluded_junctions.derived.tsv",
        "#",
        "# Artefact junctions derived from the cohort's own annotated tables.",
        "# GENERATED by bin/derive_excluded_junctions.py; do not edit by",
        "# hand. A decision on a row goes into the marks table",
        f"# ({args.marks.name if args.marks else 'none given'}), and the "
        "list is derived again.",
        "#",
        f"# Criterion: both breakends within {args.tolerance} bp in at least",
        f"# {args.min_patients} unrelated patients. Somatic breakpoints do not",
        "# recur to the base between people; a gene pair recurring at",
        "# different coordinates is never listed. Analyses of one patient",
        "# count once. Same-chromosome junctions are considered when the",
        f"# breakends lie {args.min_intra_span} bp or more apart.",
        "#",
        f"# Derived from {len(args.annotated)} table(s), {n_rows} rows,",
        f"# {n_patients} patients. {len(junctions)} junctions, {n_active} "
        "active.",
        "#",
        "# LIMITS",
        "# 1. RAG-mediated breakpoints do recur to the base between patients.",
        "#    A junction the dictionary names or the lesion table reports",
        "#    (column NAMED) is INACTIVE unless MARK says exclude; a row",
        "#    whose MARK says keep is inactive whatever it is.",
        "# 2. A region enriched on aWGS_AL_v2 alone has been seen in three",
        "#    samples only.",
        "#",
        "# Positions are 1-based on T2T-CHM13v2.0; TOLERANCE is the distance",
        "# in bp within which a call is the same junction; both orientations",
        "# match. SEEN_IN is a number of patients, never an identifier.",
        "#",
        "# " + "\t".join(OUT_COLUMNS),
    ]
    body = []
    for j in junctions:
        note = [j["genes"], f"spread {j['spread']}"]
        if j["anchor"]:
            note.append(f"anchor {j['anchor']}")
        note += [t for t in (j["touch_a"], j["touch_b"]) if t]
        body.append("\t".join([
            j["ca"], str(j["pa"]), j["cb"], str(j["pb"]),
            str(args.tolerance), f"{j['n']} of {n_patients} patients",
            "; ".join(note), j["named"], j["mark"]]))
    return "\n".join(head + body) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--annotated", required=True, nargs="+", type=Path)
    ap.add_argument("--patient-column", default="sample",
                    help="Column(s) naming the patient, comma separated; "
                         "the first one a table has is used [sample].")
    ap.add_argument("--patient-groups", type=Path, default=None,
                    help="Identifiers of one patient, one group per line.")
    ap.add_argument("--min-patients", type=int, required=True,
                    help="Unrelated patients that must carry the junction.")
    ap.add_argument("--tolerance", type=int, default=None,
                    help="Both breakends agree within this many bp. Without "
                         "it: junction_tolerance_bp of --rules, the distance "
                         "at which two rows are one junction.")
    ap.add_argument("--rules", type=Path, default=RULES_TABLE,
                    help="The evidence rules [assets/al_evidence_rules.tsv].")
    ap.add_argument("--min-intra-span", type=int, default=100000)
    ap.add_argument("--anchor-windows", type=Path, default=None)
    ap.add_argument("--marks", type=Path, default=None)
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--check", action="store_true",
                    help="Derive and compare with --output; write nothing.")
    ap.add_argument("--version", action="version",
                    version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)

    if args.min_patients < 2:
        sys.stderr.write("derive_excluded_junctions: --min-patients below 2 "
                         "would list every junction of every patient\n")
        return 1
    if args.tolerance is None:
        try:
            args.tolerance = evidence_rules.load(args.rules)["junction_tolerance_bp"]
        except evidence_rules.RulesError as exc:
            sys.stderr.write(f"derive_excluded_junctions: {exc}\n")
            return 1
    try:
        obs, n_rows, patients = read_observations(
            args.annotated,
            [c for c in args.patient_column.split(",") if c],
            load_groups(args.patient_groups), args.min_intra_span)
        junctions = cluster(obs, args.tolerance, args.min_patients)
        apply_marks(junctions, load_marks(args.marks), args.tolerance)
    except DeriveError as exc:
        sys.stderr.write(f"derive_excluded_junctions: {exc}\n")
        return 1
    windows = load_windows(args.anchor_windows)
    for j in junctions:
        j["touch_a"] = window_touch(windows, j["ca"], j["pa"])
        j["touch_b"] = window_touch(windows, j["cb"], j["pb"])

    text = render(junctions, args, n_rows, len(patients))
    touching = [j for j in junctions
                if j["anchor"] or j["touch_a"] or j["touch_b"] or j["named"]]
    print(f"{len(junctions)} junction(s) in {args.min_patients} or more of "
          f"{len(patients)} patients; "
          f"{sum(1 for j in junctions if j['active'])} active; "
          f"{len(touching)} named or touching an anchor or a window:")
    for j in touching:
        where = "; ".join(t for t in (
            f"anchor {j['anchor']}" if j["anchor"] else "",
            j["touch_a"], j["touch_b"]) if t)
        print(f"  {'EXCLUDED' if j['active'] else 'kept    '}  "
              f"{j['n']} patients  {j['ca']}:{j['pa']} x {j['cb']}:{j['pb']}"
              f"  {j['genes']}  [{where}]"
              + (f"  named: {j['named']}" if j["named"] else "")
              + (f"  mark: {j['mark']}" if j["mark"] else ""))

    if args.check:
        if not args.output.is_file() or args.output.read_text() != text:
            sys.stderr.write(f"derive_excluded_junctions: {args.output} "
                             f"differs from the derivation\n")
            return 1
        return 0
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
