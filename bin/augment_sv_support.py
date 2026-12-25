#!/usr/bin/env python3
"""
augment_sv_support.py

The SURVIVOR-merged VCF drops per-caller read support (it keeps only SUPP/
SUPP_VEC and coordinates), so support_reads cannot be recovered from the merged
file or from leukemia_annotated.tsv. This script layers the real per-caller support
back on, read directly from each caller's own VCF:

  Sniffles : INFO/SUPPORT
  CuteSV   : INFO/RE
  Severus  : FORMAT/DV   (fallback INFO/SUPP_READS first colon-field)

For every row in an leukemia_annotated.tsv it matches the junction (orientation-
agnostic, within --tol bp on BOTH breakpoints to absorb the few-bp shifts
SURVIVOR introduces) against each caller's calls and writes:

  support_sniffles, support_cutesv, support_severus   per-caller read counts
  support_reads (overwritten)                          = max of those present

Matching is by coordinate only; no specific variants or findings are hardcoded.
Same-chromosome SV types (DEL/DUP/INV/INS) are matched on the primary breakpoint
plus END; translocations (TRA/BND) on both breakends.

Two options, each switched on by a panel block. Without them the step is as
described above.

--merged: the caller's records the merge put into the row
---------------------------------------------------------
The search above starts from the row's position, which is the position of one
of the records SURVIVOR merged, and takes the nearest record of each caller
within --tol. Where the merged records lie further apart than that (SURVIVOR
merges up to its own distance, some hundreds of bases), a listed caller's
record is not found and its cell is empty, or a nearer record of another kind
is taken in its place. The merged file says which records went into each row:
for every input file, FORMAT/CO lists the coordinates of its records. With
--merged a listed caller's reads are read from exactly those records, found
by their two ends in the caller's own file (an insertion written without an
END by its position). Where a row holds several records of one caller, the
one with the most reads is shown. A record that cannot be found falls back
to the search by position, and is counted on stderr. The step stops when no
row of the table is in the merged file, or when none of a caller's records
is found: the files are then not of one run.

--match-type: a record of the row's own kind
--------------------------------------------
Where the search by position is still used (the confirming method, which is
not part of the merge, and the fallback above), the record must describe
what the row describes: a deletion row is not confirmed by an inversion the
confirming method reports at the same two positions. A caller's record is
read as the merge was given it: a typed record by its type, a breakend
within one chromosome by its orientation
(bin/type_breakends_by_orientation.py); a row by its orientation where it
has one, as the annotator's type check reads it. Two kinds of row are
searched by position alone, with the option as without it: a row that states
neither type nor orientation, and an insertion (written at one position by
a caller, at two by the merge).

--orientation-columns: each caller's own orientation for the row
----------------------------------------------------------------
The columns strands and orientation of the table come from the merged
record, which the merge tool writes; for a junction between two chromosomes
that is the tool's default or its own reading, and no rule reads it. With
this option (and --merged, which says which records are in the row) the
table gains one column per caller of the merge with the orientation that
caller's own records state, and one column that says whether the callers
agree. The column names, how each caller's breakends are read, every
wording and the lines written at the head of the table come from the table
given with the option (assets/caller_orientation_columns.tsv). The merge is
not changed, and nothing reads these columns: they describe.

Lines at the head of the input that begin with # are carried to the output,
before the lines of this step.

Standard-library only.

Usage:
  python3 augment_sv_support.py \\
      --annotated  <sample>.leukemia_annotated.tsv \\
      --sniffles   <sample>.sniffles.t2t.vcf.gz \\
      --cutesv     <sample>.cutesv.t2t.vcf.gz \\
      --severus    <sample>.severus.vcf \\
      --output     <sample>.leukemia_annotated.tsv      (in place is fine)
      [--tol 25]
"""

import argparse
import csv
import gzip
import os
import re
import sys
from typing import Dict, List, Optional, Tuple

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import type_breakends_by_orientation as breakends  # noqa: E402


def open_any(path):
    return gzip.open(path, "rt") if str(path).endswith(".gz") else open(path, "rt")


def chrom_key(chrom):
    name = chrom[3:] if chrom.lower().startswith("chr") else chrom
    if name.isdigit():
        return (0, int(name), "")
    return (1, {"X": 0, "Y": 1, "M": 2, "MT": 2}.get(name.upper(), 99), name.upper())


def parse_info(info_field):
    d = {}
    for part in info_field.split(";"):
        if "=" in part:
            k, v = part.split("=", 1)
            d[k] = v
        elif part:
            d[part] = "True"
    return d


def parse_bnd_alt(alt):
    for opener, closer in (("]", "]"), ("[", "[")):
        if opener in alt:
            try:
                inner = alt.split(opener)[1].split(closer)[0]
                c, p = inner.rsplit(":", 1)
                return c, int(p)
            except (IndexError, ValueError):
                continue
    return None, None


def canon(ca, pa, cb, pb):
    """Canonical orientation-agnostic ordering of the two ends."""
    ka, kb = (chrom_key(ca), pa), (chrom_key(cb), pb)
    return (ca, pa, cb, pb) if ka <= kb else (cb, pb, ca, pa)


def caller_support(value_kind, info, fmt, sample):
    """Extract this caller's own support count from one of its records."""
    if value_kind == "RE":
        v = info.get("RE", "")
        return int(v) if str(v).isdigit() else None
    if value_kind == "SUPPORT":
        v = info.get("SUPPORT", "")
        return int(v) if str(v).isdigit() else None
    if value_kind == "DV":
        if fmt and sample:
            f = dict(zip(fmt.split(":"), sample.split(":")))
            dv = f.get("DV", "")
            if dv.isdigit():
                return int(dv)
        sr = info.get("SUPP_READS", "")
        first = sr.split(":")[0] if sr else ""
        return int(first) if first.isdigit() else None
    if value_kind == "TUMOUR_READ_SUPPORT":
        # SAVANA: an INFO field, like RE and SUPPORT.
        v = info.get("TUMOUR_READ_SUPPORT", "")
        return int(v) if str(v).isdigit() else None
    return None


def load_caller(path, value_kind, keep_endless=False):
    """Return a list of (canon_a_chrom, a_pos, b_chrom, b_pos, support,
    filter, class) for every SV record in a caller VCF. The class is what
    the record describes (breakends.record_class). A record that is not a
    breakend and has no END is left out, as it always was, unless
    keep_endless: it is then kept with its position as its end."""
    out = []
    if not path or not os.path.isfile(path):
        return out
    with open_any(path) as fh:
        for line in fh:
            if not line or line.startswith("#"):
                continue
            cols = line.rstrip("\n").split("\t")
            if len(cols) < 8:
                continue
            chrom, pos, _id, _ref, alt, _q, filt, info_field = cols[:8]
            pos = int(pos)
            info = parse_info(info_field)
            svtype = info.get("SVTYPE", "")
            fmt = cols[8] if len(cols) > 8 else ""
            sample = cols[9] if len(cols) > 9 else ""
            sup = caller_support(value_kind, info, fmt, sample)
            if sup is None:
                continue
            if svtype in ("BND", "TRA"):
                mc, mp = parse_bnd_alt(alt)
                if mc is None:
                    mc, end = info.get("CHR2"), info.get("END")
                    mp = int(end) if (end and end.isdigit()) else None
                if mc is None or mp is None:
                    continue
                ca, pa, cb, pb = canon(chrom, pos, mc, mp)
            else:
                end = info.get("END")
                if not (end and end.isdigit()):
                    if not keep_endless:
                        continue
                    end = str(pos)
                ca, pa, cb, pb = canon(chrom, pos, chrom, int(end))
            out.append((ca, pa, cb, pb, sup, filt,
                        breakends.record_class(svtype, chrom, pos, alt)))
    return out


# What nanomonsv did with a junction (column nanomonsv_state).
NANO_CONFIRMED, NANO_REJECTED, NANO_NOT_REPORTED = ("confirmed", "rejected",
                                                    "not reported")


def load_nanomonsv(path):
    """(canonical ends, supporting reads, Is_Filter) for every row of a
    nanomonsv result.txt. Columns are read by header name. Dir_1 and Dir_2
    give the class of the junction (the last value), which is used only
    with --match-type; without it the match is on position, whatever the
    orientation. Filtered rows are kept, so a junction nanomonsv saw and
    filtered can be told from one it never reported."""
    out = []
    if not path or not os.path.isfile(path):
        return out
    with open_any(path) as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            try:
                c1, p1 = row["Chr_1"], int(row["Pos_1"])
                c2, p2 = row["Chr_2"], int(row["Pos_2"])
            except (KeyError, TypeError, ValueError):
                continue
            sup = row.get("Supporting_Read_Num_Tumor", "")
            if not str(sup).isdigit():
                continue
            filt = (row.get("Is_Filter") or "").strip() or "PASS"
            ca, pa, cb, pb = canon(c1, p1, c2, p2)
            # Dir is + where the piece left of the position is kept and -
            # where the piece right of it is: the signs of a breakend.
            d1, d2 = (row.get("Dir_1") or "").strip(), (row.get("Dir_2") or "").strip()
            code = d1 + d2 if (ca, pa) == (c1, p1) else d2 + d1
            # An inserted sequence longer than the stretch between the two
            # positions is an insertion, whatever the signs say.
            seq = (row.get("Inserted_Seq") or "").strip().strip("-")
            if c1 != c2:
                klass = "TRA"
            elif code == "+-" and len(seq) > abs(p2 - p1):
                klass = "INS"
            else:
                klass = breakends.ORIENTATION_TYPE.get(code, "")
            out.append((ca, pa, cb, pb, int(sup), filt, klass))
    return out


# Classes of row whose record is searched by position alone (see the head).
POSITION_ONLY = ("INS",)

# --orientation-columns ------------------------------------------------------
WORDING_TABLE = ["kind", "key", "value", "status", "basis"]
WORDING_KINDS = ("column", "reading", "word", "note")
READINGS = ("breakend_alt", "bracket_direction")
WORDS = ("not_in_row", "not_found", "same_strand", "strand_flip", "inversion",
         "insertion", "unread", "agree_yes", "agree_no", "agree_one", "agree_none")
AGREE = "agree"
ONE_STRAND = frozenset(("+-", "-+"))
OPPOSITE_STRANDS = frozenset(("++", "--"))
TYPE_ORIENTATION = {t: code for code, t in breakends.ORIENTATION_TYPE.items()
                    if t != "INV"}


class Wording:
    """The table given with --orientation-columns: the columns in their
    order, the reading of each caller's breakends, the wordings and the
    lines for the head of the table."""

    def __init__(self, path):
        self.path = path
        self.held = {kind: {} for kind in WORDING_KINDS}
        with open(path) as fh:
            rows = [ln.rstrip("\n").split("\t") for ln in fh
                    if ln.strip() and not ln.startswith("#")]
        if not rows or rows[0] != WORDING_TABLE:
            sys.exit(f"augment_sv_support.py: {path}: the header must be "
                     f"{' '.join(WORDING_TABLE)}")
        for r in rows[1:]:
            if len(r) != len(WORDING_TABLE):
                sys.exit(f"augment_sv_support.py: {path}: a row has {len(r)} "
                         f"cells, not {len(WORDING_TABLE)}")
            kind, key, value = r[0], r[1], r[2]
            if kind not in self.held:
                sys.exit(f"augment_sv_support.py: {path}: '{key}' has kind "
                         f"'{kind}', not one of {', '.join(WORDING_KINDS)}")
            if not all(cell.strip() for cell in r):
                sys.exit(f"augment_sv_support.py: {path}: {kind} '{key}' has "
                         "an empty cell")
            if key in self.held[kind]:
                sys.exit(f"augment_sv_support.py: {path}: {kind} '{key}' is "
                         "listed twice")
            self.held[kind][key] = value
        callers = [k for k in self.held["column"] if k != AGREE]
        if AGREE not in self.held["column"] or not callers:
            sys.exit(f"augment_sv_support.py: {path}: the rows of kind column "
                     f"must name the callers and '{AGREE}'")
        if sorted(self.held["reading"]) != sorted(callers):
            sys.exit(f"augment_sv_support.py: {path}: every caller with a "
                     "column needs one row of kind reading, and no other "
                     "caller has one")
        bad = [v for v in self.held["reading"].values() if v not in READINGS]
        if bad:
            sys.exit(f"augment_sv_support.py: {path}: reading '{bad[0]}' is "
                     f"not one of {', '.join(READINGS)}")
        if sorted(self.held["word"]) != sorted(WORDS):
            sys.exit(f"augment_sv_support.py: {path}: the rows of kind word "
                     f"must be {', '.join(WORDS)}")
        if len(set(self.held["column"].values())) != len(self.held["column"]):
            sys.exit(f"augment_sv_support.py: {path}: two columns have one name")
        self.callers = callers

    def column(self, key):
        return self.held["column"][key]

    def columns(self):
        return list(self.held["column"].values())

    def reading(self, caller):
        return self.held["reading"][caller]

    def word(self, key):
        return self.held["word"][key]

    def notes(self):
        """The lines for the head of the table, in the order of their keys."""
        named = {"columns": ", ".join(self.column(c) for c in self.callers),
                 "agree": self.column(AGREE)}
        try:
            return [f"# {self.held['note'][k].format(**named)}\n"
                    for k in sorted(self.held["note"],
                                    key=lambda k: (not k.isdigit(), int(k) if k.isdigit() else 0, k))]
        except (KeyError, IndexError, ValueError) as exc:
            sys.exit(f"augment_sv_support.py: {self.path}: a note names a "
                     f"field this step does not fill ({exc})")


def record_orientation(svtype, chrom, pos, alt, reading):
    """What one record of a caller states: (text, allowed). text is the two
    signs with the canonical first end first, or the key of a wording;
    allowed is the set of orientations the record states or allows (empty
    where it states none)."""
    t = (svtype or "").upper()
    if t in ("BND", "TRA"):
        seen = breakends.read_breakend(alt or "")
        if seen is None:
            return "unread", frozenset()
        mate_chrom, mate_pos, here, there = seen
        if reading == "bracket_direction":
            return (("same_strand", ONE_STRAND) if "[" in alt
                    else ("strand_flip", OPPOSITE_STRANDS))
        first = canon(chrom, pos, mate_chrom, mate_pos)[:2] == (chrom, pos)
        code = here + there if first else there + here
        return code, frozenset((code,))
    if t.startswith("INS"):
        return "insertion", frozenset()
    if t.startswith("INV"):
        return "inversion", OPPOSITE_STRANDS
    for kind, code in TYPE_ORIENTATION.items():
        if t.startswith(kind):
            return code, frozenset((code,))
    return "unread", frozenset()


def load_orientations(path, reading):
    """The look-ups of index_records, holding what each record of one
    caller's file states (record_orientation) instead of its reads. Every
    record is kept, with or without a read count."""
    by_ends, insertion_at = {}, {}
    if not path or not os.path.isfile(path):
        return by_ends, insertion_at
    with open_any(path) as fh:
        for line in fh:
            if not line or line.startswith("#"):
                continue
            cols = line.rstrip("\n").split("\t")
            if len(cols) < 8:
                continue
            chrom, pos, alt, info = cols[0], int(cols[1]), cols[4], parse_info(cols[7])
            svtype = info.get("SVTYPE", "")
            stated = record_orientation(svtype, chrom, pos, alt, reading)
            if svtype in ("BND", "TRA"):
                mc, mp = parse_bnd_alt(alt)
                if mc is None:
                    mc, end = info.get("CHR2"), info.get("END")
                    mp = int(end) if (end and end.isdigit()) else None
                if mc is None or mp is None:
                    continue
                ends = canon(chrom, pos, mc, mp)
            else:
                end = info.get("END")
                ends = canon(chrom, pos, chrom,
                             int(end) if (end and end.isdigit()) else pos)
            by_ends.setdefault(ends, []).append(stated)
            if breakends.record_class(svtype, chrom, pos, alt) == "INS":
                insertion_at.setdefault((chrom, pos), []).append(stated)
    return by_ends, insertion_at


def turned(code):
    return code[::-1] if len(code) == 2 and set(code) <= set("+-") else code


def stated_by_caller(coords, index, turn):
    """(texts, allowed) of one caller for one row: what its records at the
    coordinates the merge recorded state, with end a of the row first.
    None where none of the records is in the caller's file."""
    by_ends, insertion_at = index
    texts, allowed, found = [], set(), False
    for c1, p1, c2, p2 in coords:
        for text, codes in by_ends.get(canon(c1, p1, c2, p2)) or insertion_at.get((c1, p1)) or ():
            found = True
            if turn:
                text, codes = turned(text), frozenset(turned(c) for c in codes)
            if text not in texts:
                texts.append(text)
            allowed |= codes
    return (texts, allowed) if found else None


def agreement(stated):
    """The key of the wording for the callers of one row: `stated` holds the
    allowed orientations of every caller that states one."""
    if not stated:
        return "agree_none"
    if len(stated) == 1:
        return "agree_one"
    return "agree_yes" if frozenset.intersection(*map(frozenset, stated)) else "agree_no"


def leading_notes(fh):
    """The lines beginning with # at the head of a table; the handle is left
    at the line with the column names."""
    notes = []
    while True:
        at = fh.tell()
        line = fh.readline()
        if not line.startswith("#"):
            fh.seek(at)
            return notes
        notes.append(line)

# One record of one input file in FORMAT/CO of the merged file.
_MEMBER = re.compile(r"^(.+)_(\d+)-(.+)_(\d+)$")


def load_members(path, order):
    """sv_id -> {caller: [(chrom, pos, chrom, pos), ...]}: for every record
    of the merged file, the coordinates of the records of each input file
    that went into it (FORMAT/CO, comma-separated; NAN for a file with
    none). `order` names the input files in the order the merge was given
    them, which is the order of the sample columns and of SUPP_VEC."""
    out = {}
    with open_any(path) as fh:
        for line in fh:
            if line.startswith("#"):
                continue
            cols = line.rstrip("\n").split("\t")
            if len(cols) < 10:
                continue
            keys = cols[8].split(":")
            if "CO" not in keys:
                continue
            at = keys.index("CO")
            per_caller = {}
            for name, sample in zip(order, cols[9:]):
                values = sample.split(":")
                if len(values) <= at:
                    continue
                found = []
                for one in values[at].split(","):
                    m = _MEMBER.match(one)
                    if m:
                        found.append((m.group(1), int(m.group(2)),
                                      m.group(3), int(m.group(4))))
                if found:
                    per_caller[name] = found
            out[cols[2]] = per_caller
    return out


def index_records(records):
    """Two look-ups for the records of one caller: by both ends, and, for
    an insertion, by its position (callers differ in the END they give an
    insertion, and some give none)."""
    by_ends, insertion_at = {}, {}
    for rec in records:
        by_ends.setdefault(rec[:4], []).append(rec)
        if rec[6] == "INS":
            insertion_at.setdefault((rec[0], rec[1]), []).append(rec)
    return by_ends, insertion_at


def from_members(coords, index):
    """(support, filter) of one caller's records at the coordinates the
    merge recorded for one row; of the record with the most reads where the
    row holds several. (None, None) where none of them is in the file."""
    by_ends, insertion_at = index
    best = None
    for c1, p1, c2, p2 in coords:
        for rec in by_ends.get(canon(c1, p1, c2, p2)) or insertion_at.get((c1, p1)) or ():
            if best is None or rec[4] > best[4]:
                best = rec
    return (best[4], best[5]) if best else (None, None)


def confirm(spots, nano, tol, want):
    """The confirming method's junction for a row, searched at each of
    `spots`: the row's own position and, where they are known, the positions
    of the records merged into it. A PASS junction before a filtered one,
    then the one with the most reads. With one spot this is best_match."""
    best = (None, None)
    for ca, pa, cb, pb in spots:
        sup, filt = best_match(ca, pa, cb, pb, nano, tol, want)
        if sup is None:
            continue
        if best[0] is None or (filt == "PASS", sup) > (best[1] == "PASS", best[0]):
            best = (sup, filt)
    return best


def best_match(ca, pa, cb, pb, records, tol, want=None):
    """Support of the NEAREST caller record whose BOTH ends fall within tol bp
    (sum of per-end distances minimised). Nearest, not max, so that in dense
    loci where a caller emits several breakends a few bp apart, the count is
    attributed to the corresponding breakpoint rather than the strongest nearby
    one. Ties in distance are broken by higher support. With `want`, only a
    record of that class is taken."""
    best_sup = None
    best_filt = None
    best_dist = None
    for (rca, rpa, rcb, rpb, sup, filt, klass) in records:
        if want and klass != want:
            continue
        if rca == ca and rcb == cb and abs(rpa - pa) <= tol and abs(rpb - pb) <= tol:
            dist = abs(rpa - pa) + abs(rpb - pb)
            if (best_dist is None or dist < best_dist
                    or (dist == best_dist and (best_sup is None or sup > best_sup))):
                best_dist, best_sup, best_filt = dist, sup, filt
    return best_sup, best_filt


def main():
    ap = argparse.ArgumentParser(description="Layer per-caller read support onto leukemia_annotated.tsv.")
    ap.add_argument("--annotated", required=True)
    ap.add_argument("--sniffles", default=None)
    ap.add_argument("--cutesv", default=None)
    ap.add_argument("--severus", default=None)
    ap.add_argument("--output", required=True)
    ap.add_argument("--tol", type=int, default=25, help="bp tolerance per breakpoint (default 25).")
    ap.add_argument("--savana", default=None,
                    help="SAVANA classified VCF (the unfiltered one). Adds "
                         "support_savana and filter_savana; the latter is "
                         "SAVANA's class (PASS or PREDICTED_NOISE), an "
                         "annotation that filters nothing and does not "
                         "enter filter_worst. Without this argument the two "
                         "columns are not written.")
    ap.add_argument("--nanomonsv", default=None,
                    help="nanomonsv result.txt. Adds support_nanomonsv, "
                         "filter_nanomonsv, nanomonsv_confirmed and "
                         "nanomonsv_state (confirmed, rejected: nanomonsv "
                         "has a record of the junction and filtered it, or "
                         "not reported). A confirmation beside the callers: "
                         "it changes neither support_reads nor filter_worst. "
                         "Without this argument the four columns are not "
                         "written.")
    ap.add_argument("--merged", default=None,
                    help="The merged file of SURVIVOR the table was made "
                         "from. A listed caller's reads are then read from "
                         "the caller's records that the merge put into the "
                         "row (FORMAT/CO), not from the nearest record.")
    ap.add_argument("--merged-order", default="sniffles,cutesv,severus,savana",
                    help="The callers in the order their files were given "
                         "to the merge (the order of SUPP_VEC).")
    ap.add_argument("--match-type", action="store_true",
                    help="In the search by position, take only a record "
                         "that describes what the row describes (deletion, "
                         "duplication, inversion, or a junction between two "
                         "chromosomes). Without it the search is by "
                         "position alone, as it always was.")
    ap.add_argument("--orientation-columns", default=None,
                    help="The table of columns and wordings for each "
                         "caller's own orientation "
                         "(assets/caller_orientation_columns.tsv). Adds one "
                         "column per caller and one that says whether the "
                         "callers agree, and writes the table's notes at the "
                         "head of the output. Needs --merged. Without this "
                         "argument the columns and the notes are not written.")
    ap.add_argument("--nanomonsv-tol", type=int, default=100,
                    help="bp tolerance per breakend for the confirmation "
                         "(default 100: SURVIVOR shifts positions, nanomonsv "
                         "does not).")
    args = ap.parse_args()
    wording = None
    if args.orientation_columns:
        if not args.merged:
            sys.exit("augment_sv_support.py: --orientation-columns needs "
                     "--merged, which says which records are in a row")
        wording = Wording(args.orientation_columns)
    nano = load_nanomonsv(args.nanomonsv)
    sav = load_caller(args.savana, "TUMOUR_READ_SUPPORT")
    sav_cols = ["support_savana", "filter_savana"] if args.savana else []
    nano_cols = (["support_nanomonsv", "filter_nanomonsv", "nanomonsv_confirmed",
                  "nanomonsv_state"] if args.nanomonsv else [])

    snf = load_caller(args.sniffles, "SUPPORT")
    cut = load_caller(args.cutesv, "RE")
    sev = load_caller(args.severus, "DV")
    sys.stderr.write(f"loaded support records: sniffles={len(snf)} cutesv={len(cut)} severus={len(sev)}\n")
    members, index, tally = None, {}, {}
    if args.merged:
        order = [x.strip().lower() for x in args.merged_order.split(",") if x.strip()]
        members = load_members(args.merged, order)
        index = {"sniffles": index_records(load_caller(args.sniffles, "SUPPORT", True)),
                 "cutesv": index_records(load_caller(args.cutesv, "RE", True)),
                 "severus": index_records(load_caller(args.severus, "DV", True)),
                 "savana": index_records(load_caller(args.savana, "TUMOUR_READ_SUPPORT", True))}
        tally = {name: [0, 0] for name in index}
    stated_index, ori_cols = {}, []
    if wording is not None:
        files = {"sniffles": args.sniffles, "cutesv": args.cutesv,
                 "severus": args.severus, "savana": args.savana}
        unknown = [c for c in wording.callers if c not in files]
        if unknown:
            sys.exit(f"augment_sv_support.py: {args.orientation_columns}: "
                     f"'{unknown[0]}' is not a caller of this step")
        # a column for every caller the merge was given, in the table's order
        in_merge = [c for c in wording.callers if c in order]
        stated_index = {c: load_orientations(files[c], wording.reading(c))
                        for c in in_merge}
        ori_cols = [wording.column(c) for c in in_merge] + [wording.column(AGREE)]
    n_known = 0

    with open(args.annotated, newline="") as fh:
        notes = leading_notes(fh)
        reader = csv.DictReader(fh, delimiter="\t")
        in_cols = list(reader.fieldnames or [])
        rows = [dict(r) for r in reader]

    new_cols = ["support_sniffles", "support_cutesv", "support_severus",
                "filter_sniffles", "filter_cutesv", "filter_severus",
                "filter_worst"]
    out_cols = in_cols + [c for c in new_cols + sav_cols + nano_cols + ori_cols
                          if c not in in_cols]
    n_agree = {}

    n_pop = 0
    for r in rows:
        ca_, pa_ = r.get("chrom_a", ""), r.get("pos_a", "")
        cb_, pb_ = r.get("chrom_b", ""), r.get("pos_b", "")
        if not (ca_ and pa_ and cb_ and pb_ and pa_.lstrip("-").isdigit() and pb_.lstrip("-").isdigit()):
            for c in new_cols + sav_cols + nano_cols:
                r[c] = ""
            if wording is not None:
                named = {x.strip().lower() for x in (r.get("callers") or "").split(",")
                         if x.strip()}
                for c in stated_index:
                    r[wording.column(c)] = wording.word("not_found" if c in named
                                                        else "not_in_row")
                r[wording.column(AGREE)] = wording.word("agree_none")
            continue
        ca, pa, cb, pb = canon(ca_, int(pa_), cb_, int(pb_))
        # Gate on the callers the merge already established for this junction
        # (from SUPP_VEC). Coordinate-matching only fetches that caller's read
        # count; it never credits a caller absent from this row, which prevents
        # a different nearby breakend in a dense locus from bleeding across.
        listed = {x.strip().lower() for x in (r.get("callers") or "").split(",") if x.strip()}
        want = (breakends.row_class(r.get("sv_type"), ca_, cb_, r.get("strands"))
                if args.match_type else None) or None
        if want in POSITION_ONLY:
            want = None
        merged_in = members.get(r.get("sv_id") or "") if members is not None else None
        if merged_in is not None:
            n_known += 1
        def gated(name, recs):
            if listed and name not in listed:
                return (None, None)
            if merged_in and name in merged_in:
                got = from_members(merged_in[name], index[name])
                tally[name][got[0] is None] += 1
                if got[0] is not None:
                    return got
            return best_match(ca, pa, cb, pb, recs, args.tol, want)
        s, sf = gated("sniffles", snf)
        c, cf = gated("cutesv", cut)
        v, vf = gated("severus", sev)
        r["support_sniffles"] = str(s) if s is not None else ""
        r["support_cutesv"]   = str(c) if c is not None else ""
        r["support_severus"]  = str(v) if v is not None else ""
        r["filter_sniffles"]  = sf or ""
        r["filter_cutesv"]    = cf or ""
        r["filter_severus"]   = vf or ""
        a = None
        if sav_cols:
            a, af = gated("savana", sav)
            r["support_savana"] = str(a) if a is not None else ""
            r["filter_savana"] = af or ""
        present = [x for x in (s, c, v, a) if x is not None]
        if present:
            r["support_reads"] = str(max(present))
            n_pop += 1
        # Worst FILTER across the callers that saw this junction. SURVIVOR
        # stamps PASS on every merged record, so the merged filter column
        # carries no quality information; this one does.
        seen = [f for f in (sf, cf, vf) if f]
        nonpass = sorted({f for f in seen if f != "PASS"})
        r["filter_worst"] = ";".join(nonpass) if nonpass else ("PASS" if seen else "")
        # nanomonsv. Not gated on the callers column: it is an independent
        # method. "yes" needs a PASS nanomonsv junction within the tolerance
        # on both ends; a filtered one is "no" with its filter recorded; no
        # match is "no" with both other columns blank. "no" means not
        # confirmed; it rejects nothing in this table. nanomonsv_state
        # says which of the two it is, in one cell that is never empty:
        # "confirmed", "rejected" (nanomonsv has a record of the junction
        # and filtered it itself; its filter is in filter_nanomonsv) or
        # "not reported" (nanomonsv has no record of it).
        if nano_cols:
            spots = [(ca, pa, cb, pb)]
            for coords in (merged_in or {}).values():
                spots += [canon(*one) for one in coords]
            ns, nf = confirm(spots, nano, args.nanomonsv_tol, want)
            r["support_nanomonsv"] = str(ns) if ns is not None else ""
            r["filter_nanomonsv"] = nf or ""
            r["nanomonsv_confirmed"] = ("yes" if ns is not None and nf == "PASS"
                                        else "no")
            r["nanomonsv_state"] = (NANO_NOT_REPORTED if ns is None else
                                    NANO_CONFIRMED if nf == "PASS" else
                                    NANO_REJECTED)
        # Each caller's own orientation, from its records in the row.
        if wording is not None:
            turn = (ca, pa) != (ca_, int(pa_))
            stated = []
            for name, idx in stated_index.items():
                if name not in listed:
                    cell = wording.word("not_in_row")
                else:
                    got = stated_by_caller((merged_in or {}).get(name, ()), idx, turn)
                    if got is None:
                        cell = wording.word("not_found")
                    else:
                        cell = "; ".join(t if set(t) <= set("+-") else wording.word(t)
                                         for t in got[0])
                        if got[1]:
                            stated.append(got[1])
                r[wording.column(name)] = cell
            verdict = agreement(stated)
            n_agree[verdict] = n_agree.get(verdict, 0) + 1
            r[wording.column(AGREE)] = wording.word(verdict)

    if members is not None:
        sys.stderr.write(f"rows found in the merged file: {n_known}/{len(rows)}\n")
        for name, (found, missing) in tally.items():
            sys.stderr.write(f"  {name}: reads from the merged records of {found} "
                             f"row(s); not found, searched by position: {missing}\n")
        if rows and not n_known:
            sys.exit("augment_sv_support.py: no row of the table is a record of "
                     "the file given with --merged; the two are not of one run")
        lost = [name for name, (found, missing) in tally.items()
                if not found and missing >= 20]
        if lost:
            sys.exit("augment_sv_support.py: none of the merged records of "
                     f"{', '.join(lost)} is in that caller's file; the files "
                     "are not of one run")

    with open(args.output, "w", newline="") as out:
        out.writelines(notes)
        if wording is not None:
            out.writelines(wording.notes())
        w = csv.DictWriter(out, fieldnames=out_cols, delimiter="\t",
                           extrasaction="ignore", restval="", lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow(r)
    if wording is not None:
        sys.stderr.write("callers' own orientations: "
                         + "; ".join(f"{wording.word(k)}: {n}"
                                     for k, n in sorted(n_agree.items())) + "\n")

    sys.stderr.write(f"populated support_reads on {n_pop}/{len(rows)} rows -> {args.output}\n")


if __name__ == "__main__":
    main()
