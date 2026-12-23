#!/usr/bin/env python3
"""
copy_number_iscn.py

Two lines in the notation of the International System for Human Cytogenomic
Nomenclature (ISCN) for one hypothesis of the copy number fit, written from
its karyotype record (copy_number_karyotype.py) and a cytoband table:

  karyotype style   chromosome count, sex chromosomes and one term per change,
                    with cytogenetic bands and no base coordinates:
                    46,XY,del(4)(q32.2)
  sequence based    a prefix with the genome build, then for every change its
                    band range, first and last base, copies, and the share of
                    cells in square brackets:
                    sseq[GRCh38] 4q32.2q35.2(163000001_190000000)x1[0.76]
                    The prefix is a row of the table of terms. The copy number
                    is read from sequencing, not from an array; the items are
                    written as the array notation writes them. (Until version
                    0.2.0 the line was called "array style".)

Every pattern, every keyword of a rule and every sentence comes from
assets/karyotype_iscn_terms.tsv. The bands come from the cytoband table of the
genome build (params.copy_number_cytobands). Nothing here names a gene, a
lesion or a sample, and no rule of the pipeline reads a line.

How a record of the karyotype becomes a term (general rules):

  what is written   the changes of the karyotype record, one for one: this
                    script decides nothing about the genome. A whole chromosome
                    is one term for every copy gained or lost. A change of an
                    arm or of a part of an arm is a deletion, or a gain named
                    by the copies gained (rows gain_one_copy and following).
  bands             the band that holds the first base of the change and the
                    band that holds its last base; for a change of an arm,
                    bands of that arm. A deletion that reaches the
                    end of its arm (the outermost bin that was read) is
                    written with the one band nearest the centromere; every
                    other change with both bands, in the order of the row
                    band_order_karyotype.
  against what      as in the karyotype record: a chromosome against the copies
                    expected, an arm against its chromosome, a part against its
                    arm or chromosome. The sequence-based line writes the
                    copies themselves.
  sex chromosomes   those of a cell of the sample's sex at the level of the
                    hypothesis: the copies of X and of Y that the karyotype
                    record carries (x_copies_expected, y_copies_expected),
                    which it has from assets/karyotype_sex_complement.tsv. A
                    gained X is a term; a lost X is taken out of the sex
                    chromosomes and written as a term. Y is not fitted.
  one parent        the number of copies unchanged and all of them from one
                    parent: the sequence-based line marks it (row
                    sequence_one_parent);
                    the karyotype-style line follows the row
                    one_parent_karyotype.
  share of cells    the value the fit read from the depth of the change's bins
                    (keys cell_fraction of the record); where there is none,
                    the wording of the row
                    sequence_cell_fraction_not_estimable.
  order             sex chromosomes first or last (row sex_chromosomes_listed),
                    then by chromosome; in the karyotype-style line whole
                    chromosomes before the other terms of that chromosome, and
                    those in the order of the row structural_terms_order; in
                    the sequence-based line from the short arm end to the long
                    arm end.
  no change         the sequence-based line of a genome without change names
                    the chromosomes and their copies (rows sequence_genome_*).
                    Where most of the genome holds another number of copies
                    than two, that level is written first, with the purity. X
                    and Y of a male are written together where the same number
                    of each is expected, and apart where it is not (row
                    sequence_genome_male_unequal).

As a command, the script writes the two lines of a karyotype record again,
for example with another table of terms:

  copy_number_iscn.py --karyotype <sample>.cn_h<k>.karyotype.json \\
      --cytobands assets/hg38_cytobands_ucsc.bed \\
      --terms assets/karyotype_iscn_terms.tsv --genome-build GRCh38
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from copy_number_tables import chrom_key, die, open_text, read_table  # noqa: E402

__version__ = "0.2.0"

TERM_COLUMNS = ["term", "text", "status", "basis", "source"]
TERMS = [
    "ploidy_level", "whole_gain", "whole_loss", "deletion_terminal", "deletion_interstitial", "gain_one_copy",
    "gain_two_copies", "gain_three_copies", "gain_more_copies", "copies_suffix", "one_parent_karyotype",
    "band_order_karyotype", "structural_terms_order", "sex_chromosomes_listed", "sequence_prefix",
    "sequence_change", "sequence_whole_chromosome", "sequence_one_parent", "sequence_cell_fraction",
    "sequence_cell_fraction_not_estimable", "sequence_genome_male", "sequence_genome_male_unequal",
    "sequence_genome_female", "sequence_genome_sex_not_determined", "band_order_sequence",
    "note_one_parent", "note_cell_fraction", "note_genome_level", "note_sex", "note_sex_not_determined",
    "not_written"]
KEYWORDS = {
    "band_order_karyotype": ("centromere first", "pter to qter"),
    "band_order_sequence": ("centromere first", "pter to qter"),
    "structural_terms_order": ("symbol then position", "position"),
    "sex_chromosomes_listed": ("first", "last"),
}
NOT_WRITTEN = "not written"
ARMS = ("p", "q")


def read_terms(path) -> dict:
    """The table of notation and wording: term -> text. A missing row, a row the script does not
    know, a keyword it does not know, or a row without status or basis stops the step."""
    rows = read_table(path)
    if not rows or list(rows[0].keys()) != TERM_COLUMNS:
        die(f"{path}: the header must be {' '.join(TERM_COLUMNS)}")
    terms = {}
    for r in rows:
        if r["term"] in terms:
            die(f"{path}: the term '{r['term']}' is given twice")
        if not r["text"].strip() or not r["status"].strip() or not r["basis"].strip():
            die(f"{path}: the term '{r['term']}' has no text, no status or no basis")
        terms[r["term"]] = r["text"]
    missing = [t for t in TERMS if t not in terms]
    unknown = [t for t in terms if t not in TERMS]
    if missing or unknown:
        die(f"{path}: missing term(s) {missing or 'none'}; term(s) this script does not know {unknown or 'none'}")
    for term, allowed in KEYWORDS.items():
        if terms[term] not in allowed:
            die(f"{path}: the term '{term}' must be one of: {'; '.join(allowed)}")
    return terms


def read_cytobands(path) -> dict:
    """Cytoband table (chromosome, start, end, band, stain; starts count from 0):
    chromosome -> bands in order, each (start, end, band). A band begins with its arm. Rows
    without a band (sequences that are not placed) are passed over. The bands of a chromosome
    must begin at 0 and follow one another without a gap."""
    table = {}
    with open_text(path) as fh:
        for ln in fh:
            if not ln.strip() or ln.startswith("#"):
                continue
            p = ln.rstrip("\n").split("\t")
            if len(p) < 4:
                die(f"{path}: a row has fewer than four columns")
            if not p[3].strip():
                continue
            if p[3][0] not in ARMS:
                die(f"{path}: the band '{p[3]}' of {p[0]} does not begin with p or q")
            table.setdefault(p[0], []).append((int(p[1]), int(p[2]), p[3]))
    if not table:
        die(f"{path}: no band")
    for chrom, bands in table.items():
        bands.sort()
        if bands[0][0] != 0 or any(b[0] != a[1] for a, b in zip(bands, bands[1:])):
            die(f"{path}: the bands of {chrom} do not begin at 0 or do not follow one another")
    return table


def band_at(cyto: dict, chrom: str, base: int) -> str:
    """The band that holds a base (counted from 1). A base beyond the last band is read as lying
    in the last band: a bin table may run past the end of the chromosome by less than a bin."""
    if chrom not in cyto:
        die(f"the cytoband table has no chromosome {chrom}: the table and the genome build of the bins "
            "must go together")
    for start, end, band in cyto[chrom]:
        if start < base <= end:
            return band
    if base > cyto[chrom][-1][1]:
        return cyto[chrom][-1][2]
    die(f"no band holds base {base} of {chrom}")


def band_in_arm(cyto: dict, chrom: str, base: int, arm: str) -> str:
    """The band of a base of a change that lies in one arm. Where the bin table and the cytoband
    table put the centromere a little apart, the base of the last bin of an arm can fall in a band
    of the other arm: the band of the change's own arm next to the centromere is written then."""
    band = band_at(cyto, chrom, base)
    if arm in ARMS and band[0] != arm:
        of_arm = [b for _, _, b in cyto[chrom] if b[0] == arm]
        if not of_arm:
            die(f"the cytoband table has no band on arm {arm} of {chrom}")
        return of_arm[-1] if arm == "p" else of_arm[0]
    return band


def band_pair(cyto: dict, chrom: str, start0: int, end: int, order: str, arm: str = "") -> tuple:
    """The bands of the first and the last base of a stretch (start counted from 0, end the last
    base), in the order asked for. 'centromere first' turns two bands of the short arm round.
    With `arm`, the stretch is a change of that arm and both bands are bands of it."""
    first, last = band_in_arm(cyto, chrom, start0 + 1, arm), band_in_arm(cyto, chrom, end, arm)
    if order == "centromere first" and first[0] == "p" and last[0] == "p":
        return last, first
    return first, last


def short_name(chrom: str) -> str:
    return chrom[3:] if chrom.startswith("chr") else chrom


def fraction_of(value):
    """A share of cells as a number, or None where the record gives a reason instead."""
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def lines(k: dict, cyto: dict, terms: dict, build: str) -> dict:
    """
    The two lines of one karyotype record. Read from the record: chromosomes, baseline_copies,
    x_chromosome, x_copies_expected, y_copies_expected, sex, sex_source, purity, and of every
    abnormality chrom, scope, arm, kind, total_copies, copies_changed, start, end,
    reaches_end_of_arm and cell_fraction.
    """
    base = int(k["baseline_copies"])
    x_name = k["x_chromosome"]
    sex = k["sex"]
    sex_first = terms["sex_chromosomes_listed"] == "first"

    def chrom_rank(chrom):
        is_sex = chrom == x_name
        return (0 if is_sex == sex_first else 1, chrom_key(chrom))

    def bracket(value):
        v = fraction_of(value)
        if v is None:
            return terms["sequence_cell_fraction_not_estimable"]
        return terms["sequence_cell_fraction"].format(fraction=f"{v:.2f}")

    def bands_text(chrom, start0, end, arm):
        first, last = band_pair(cyto, chrom, start0, end, terms["band_order_sequence"], arm)
        return first if first == last else first + last

    kar, arr, per_change = [], [], []
    x_lost, one_parent_left_out = 0, 0
    for r in k["abnormalities"]:
        chrom, name = r["chrom"], short_name(r["chrom"])
        start0, end = int(r["start"]), int(r["end"])
        n = int(r["copies_changed"])
        kind, scope = r["kind"], r["scope"]
        arm = "" if scope == "whole" else r["arm"]
        fill = {"chrom": name, "bands": bands_text(chrom, start0, end, arm), "start": start0 + 1, "end": end,
                "copies": int(r["total_copies"])}
        # sequence based: the copies themselves, and the share of cells
        if kind == "one parent":
            a_term = terms["sequence_one_parent"].format(**fill)
        elif scope == "whole":
            a_term = terms["sequence_whole_chromosome"].format(**fill)
        else:
            a_term = terms["sequence_change"].format(**fill)
        a_term += bracket(r.get("cell_fraction"))
        arr.append(((chrom_rank(chrom), start0, 0 if scope == "whole" else 1, end), a_term))
        # karyotype style
        k_terms = []
        if kind == "one parent":
            if terms["one_parent_karyotype"] == NOT_WRITTEN:
                one_parent_left_out += 1
            else:
                k_terms = [terms["one_parent_karyotype"].format(**fill)]
        elif scope == "whole":
            k_terms = [terms["whole_gain" if kind == "gain" else "whole_loss"].format(chrom=name)] * n
            if chrom == x_name and kind == "loss":
                x_lost += n
        else:
            first, last = band_pair(cyto, chrom, start0, end, terms["band_order_karyotype"], arm)
            if kind == "loss":
                if r["reaches_end_of_arm"] == "yes":
                    # the one break lies at the end of the change nearest the centromere
                    inner = band_in_arm(cyto, chrom, end if arm == "p" else start0 + 1, arm)
                    term = terms["deletion_terminal"].format(chrom=name, band=inner)
                else:
                    term = terms["deletion_interstitial"].format(chrom=name, first=first, last=last)
                if n > 1:
                    term += terms["copies_suffix"].format(n=n)
            else:
                key = {1: "gain_one_copy", 2: "gain_two_copies", 3: "gain_three_copies"}.get(n, "gain_more_copies")
                term = terms[key].format(chrom=name, first=first, last=last)
            k_terms = [term]
        for t in k_terms:
            structural = scope != "whole"
            symbol = t.split("(")[0] if structural and terms["structural_terms_order"] == "symbol then position" else ""
            kar.append(((chrom_rank(chrom), 1 if structural else 0, symbol, start0, end), t))
        per_change.append({"label": r["label"], "karyotype_style": ",".join(k_terms) if k_terms else NOT_WRITTEN,
                           "sequence_based": a_term})

    # sex chromosomes of a cell of this sex at the level of the hypothesis, as the karyotype record
    # has them from the table of sex complements; a lost X is taken out
    x_const, y_const = int(k["x_copies_expected"]), int(k["y_copies_expected"])
    sex_text = "X" * max(0, x_const - x_lost) + "Y" * y_const
    level = "" if base == 2 else terms["ploidy_level"].format(n=base)
    head = [f"{int(k['chromosomes'])}{level}"] + ([sex_text] if sex_text else [])
    karyotype_line = ",".join(head + [t for _, t in sorted(kar, key=lambda x: x[0])])

    items = [t for _, t in sorted(arr, key=lambda x: x[0])]
    if base != 2 or not items:
        if sex == "male" and x_const == y_const:
            genome = terms["sequence_genome_male"].format(sex_copies=x_const, copies=base)
        elif sex == "male":
            genome = terms["sequence_genome_male_unequal"].format(x_copies=x_const, y_copies=y_const, copies=base)
        elif sex == "female":
            if x_const != base:
                die(f"the table of sex complements gives a female cell at {base} copies {x_const} X: the table "
                    "of terms has no pattern for a female cell whose X differ in number from the autosomes")
            genome = terms["sequence_genome_female"].format(copies=base)
        else:
            genome = terms["sequence_genome_sex_not_determined"].format(copies=base)
        if base != 2:
            genome += bracket(k.get("purity"))
        items.insert(0, genome)
    sequence_line = terms["sequence_prefix"].format(build=build) + " " + ",".join(items)

    notes = []
    if sex in ("male", "female"):
        notes.append(terms["note_sex"].format(sex=sex, source=k.get("sex_source", "source not recorded")))
    else:
        notes.append(terms["note_sex_not_determined"].format(source=k.get("sex_source", "source not recorded")))
    if base != 2:
        notes.append(terms["note_genome_level"].format(n=base))
    if one_parent_left_out:
        notes.append(terms["note_one_parent"].format(n=one_parent_left_out))
    if k["abnormalities"]:
        notes.append(terms["note_cell_fraction"])
    return {"iscn_karyotype": karyotype_line, "iscn_sequence_based": sequence_line, "iscn_notes": notes,
            "iscn_terms_of_changes": per_change, "iscn_genome_build": build, "iscn_version": __version__}


def not_written(terms) -> dict:
    """What the record holds where no cytoband table was given: the reason, never an empty cell."""
    text = terms["not_written"] if terms else "not written: no cytoband table and no table of terms were given"
    return {"iscn_karyotype": text, "iscn_sequence_based": text, "iscn_notes": [text], "iscn_terms_of_changes": [],
            "iscn_genome_build": "not given", "iscn_version": __version__}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    ap.add_argument("--karyotype", required=True, type=Path, help="<sample>.cn_h<k>.karyotype.json")
    ap.add_argument("--cytobands", required=True, type=Path)
    ap.add_argument("--terms", required=True, type=Path)
    ap.add_argument("--genome-build", required=True)
    args = ap.parse_args(argv)
    with open(args.karyotype) as fh:
        k = json.load(fh)
    for key in ("x_chromosome", "sex", "baseline_copies", "chromosomes", "abnormalities", "x_copies_expected",
                "y_copies_expected"):
        if key not in k:
            die(f"{args.karyotype}: the record has no '{key}': it was written before the two ISCN lines, or "
                "before the table of sex complements")
    out = lines(k, read_cytobands(args.cytobands), read_terms(args.terms), args.genome_build)
    print(out["iscn_karyotype"])
    print(out["iscn_sequence_based"])
    for n in out["iscn_notes"]:
        print(f"# {n}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
