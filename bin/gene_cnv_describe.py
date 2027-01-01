#!/usr/bin/env python3
"""
gene_cnv_describe.py

What the gene-level copy number step (bin/call_gene_cnv.py) does when it is
given a rules table (--rules-table). Without the table the step does not use
this file and writes its tables as it always has.

With the table:

  - every table of the step says, in note lines at its head and in the
    columns reference_kind and reference_n, what the reference was: the
    run-mates (the other samples of the same run, panel and enrichment), no
    panel of normals, and that a change in one sample of the run can appear
    inverted in the others. The wording is a row of the rules table;
  - the step writes its per-bin table, <sample>.gene_cnv_bins.tsv.gz: the
    sample's own values, the reference-adjusted values and each run-mate's
    value for every bin of every panel region. A run-mate is a column of
    values; no table names it;
  - no cell of a table is empty;
  - no segment is dropped for where its edges fall. Every window that the
    scan accepts is a row. The row says what the exons say of it (whether it
    covers one, and how far each of its edges lies from the nearest exon
    boundary) and whether it is in the default view. Nothing is gated: a row
    outside the default view stays in the table with the reason;
  - a segment is called from its departure from the level of its own region
    (departure_log2). The level of a region is the median of its
    reference-adjusted bins (region_level_log2); it holds whatever the
    reference adds to the whole region, for instance a chromosome that a
    run-mate has lost. The step without a rules table calls a segment from
    the sum of the two (median_log2, still written), so that a segment below
    the level of its region could read as a gain;
  - the edges of a segment are fitted. The scan of the step tries windows of
    a few fixed sizes, so a change of 51 bins comes back as a window of 50 or
    of 100. Here every accepted window is followed by a fit: the interval of
    any length, within one window length either side, with the highest score
    by the statistic of the scan. That interval is then read for levels: if a
    stretch inside it (or at one end) differs from the rest of it by the two
    conditions of the scan, the interval is written as its parts, each with
    its own level, and so on inside every part. A loss with a deeper loss
    inside it becomes three rows and not one row at a level that no bin
    holds. The scanned window and the fitted interval are written beside the
    edges of every row;
  - every segment says what the sample's own depth reads over its bins,
    without the reference, and what each run-mate's own depth reads there.
    The reference is built from the run-mates, so a loss in one of them is
    a gain in depth divided by the reference for every other sample of the
    run. A segment that the sample's own depth does not show, and that a
    run-mate shows the other way, is named the mirror of a change in a
    run-mate. It stays in the table with that name and is outside the
    default view. A run-mate is a value in a cell; nothing names it;
  - every segment gives the share of its bins that have cover, in the sample
    and in the run-mate with the least. The value of a bin without cover is
    a floor, not a measurement;
  - exons are numbered on a named transcript. The step without a rules
    table numbers them on the longest transcript of the annotation, which
    may be a predicted one with exons that the transcript of a report does
    not have. Here the transcript is the one that the table of reference
    transcripts of the panel names for the gene
    (bin/derive_reference_transcripts.py, --reference-transcripts), when the
    annotation holds it. Every segment names the gene, the transcript and
    what made it the choice; a gene without a named transcript keeps the
    longest and says so.

Nothing here names a gene, a sample or a coordinate; every wording and every
limit comes from the rules table (assets/gene_cnv_rules.tsv).
"""
from __future__ import annotations

import gzip
import hashlib
import io
from pathlib import Path

import numpy as np

import copy_number_tables as cnt
# Reader of the table of SAMPLE_SEX; beside this script in bin/.
import sex_table

__version__ = "0.10.0"

REFERENCE_COLUMNS = ["reference_kind", "reference_n"]
# What the sample is expected to hold at a place, the depth that gives on
# target as a share of what two copies give on the autosomes, and why.
EXPECTED_COLUMNS = ["copies_expected", "depth_share_expected", "copies_expected_basis"]
CHROM_COLUMNS = ["sample", "chrom", "n_regions", "median_log2", "copy_number", "call",
                 "used_as_baseline"] + EXPECTED_COLUMNS
# What was measured over the bins of a region: in the sample, and in every
# run-mate in the order of the other run-mate columns (no name is written).
RUN_MATE_MEASURED_COLUMNS = ["run_mate_depths_over_autosomal_median", "run_mate_covered_shares"]
MEASURED_COLUMNS = ["median_depth", "depth_over_autosomal_median",
                    "covered_share"] + RUN_MATE_MEASURED_COLUMNS
REGION_COLUMNS = ["sample", "region", "chrom", "start", "end", "n_bins", "median_log2",
                  "log2_vs_panel", "chrom_baseline", "ratio", "copy_number", "call",
                  "n_reference_samples"] + EXPECTED_COLUMNS + MEASURED_COLUMNS
SEGMENT_COLUMNS = ["sample", "region", "chrom", "start", "end", "n_bins", "span_bp",
                   "median_log2", "copy_number", "call", "exons", "exon_support", "note"]
# The table of segments when the step is given a rules table.
DESCRIBED_COLUMNS = ["sample", "region", "chrom", "start", "end", "n_bins", "span_bp",
                     "departure_log2", "z", "region_level_log2", "median_log2", "copy_number",
                     "copies_expected",
                     "call", "own_departure_log2", "own_z", "run_mate_departures_log2",
                     "run_mate_z", "own_depth_reading", "covered_share",
                     "covered_share_lowest_run_mate", "no_reads",
                     "scan_start", "scan_end", "fitted_start", "fitted_end",
                     "levels_in_fitted_interval", "transcript_gene", "transcript",
                     "transcript_basis", "exons", "exon_support",
                     "edge_start_to_exon_bp", "edge_end_to_exon_bp", "default_view",
                     "outside_default_view_because", "note"]
NOT_APPLICABLE = "not applicable"
# Window sizes of the scan, in bins, beside the shortest segment and twice
# that: those of segment() in bin/call_gene_cnv.py.
SCAN_SCALES = (5, 10, 20, 50, 100, 200)
# Spread taken for a region whose bins do not vary, as the scan takes it.
SPREAD_WHEN_FLAT = 0.25
# Depth below which the step takes a bin for this depth before the logarithm.
DEPTH_FLOOR = 0.01
UNINFORMATIVE_COLUMNS = (["sample", "region", "chrom", "n_bins", "frac_bins_covered",
                          "median_depth", "autosomal_median_depth"]
                         + RUN_MATE_MEASURED_COLUMNS + ["reason"])
BIN_COLUMNS = ["region", "chrom", "start", "end", "depth", "covered",
               "depth_over_autosomal_median", "log2_own", "reference_value", "reference_used",
               "log2_reference_adjusted"]
NO_VALUE = "none"


def die(msg: str) -> None:
    cnt.die(f"gene-level step: {msg}")


def read_rules(path) -> cnt.Rules:
    """The rules table; a missing row stops the step when it is asked for."""
    return cnt.Rules(path)


def rules_identity(path) -> str:
    """Name and checksum of the rules table, for the head of every table."""
    digest = hashlib.md5(Path(path).read_bytes()).hexdigest()[:8]
    return f"{Path(path).name}, MD5 {digest}"


class Reference:
    """What the tables say of the reference of one run of the step."""

    def __init__(self, rules: cnt.Rules, kind_asked: str, n_given: int, built: bool):
        accepted = rules.s("reference_kind_run_mates")
        if kind_asked != accepted:
            die(f"the reference '{kind_asked}' is not built by this pipeline; the only one is '{accepted}'")
        self.n = int(n_given)
        self.built = bool(built)
        self.kind = accepted if built else rules.s("reference_kind_none")
        key = "statement_run_mates" if built else "statement_no_reference"
        self.statement = rules.s(key).format(n=self.n)

    def cells(self) -> dict:
        return {"reference_kind": self.kind, "reference_n": str(self.n)}


def head_notes(rules: cnt.Rules, reference: Reference, table_note: str, facts: list) -> list:
    """Note lines at the head of a table: the reference first."""
    return [reference.statement, rules.s(table_note)] + list(facts)


def filled(rows: list, columns: list, reference: Reference) -> list:
    """Rows with the two reference columns; a cell without content reads 'none'."""
    out = []
    for r in rows:
        row = {c: (NO_VALUE if str(r.get(c, "")).strip() == "" else r[c]) for c in columns}
        row.update(reference.cells())
        out.append(row)
    return out


def write_tables(prefix, rules: cnt.Rules, reference: Reference, facts: list, chrom_rows: list,
                 region_rows: list, segment_rows: list, uninformative: list) -> None:
    """The tables of the step with the statement of the reference. The table of
    uninformative regions is written only when there is such a region, as before."""
    plan = [
        (".chrom_cnv.tsv", CHROM_COLUMNS, chrom_rows, "note_chromosomes"),
        (".gene_cnv.tsv", REGION_COLUMNS, region_rows, "note_regions"),
        (".gene_cnv_segments.tsv", DESCRIBED_COLUMNS, segment_rows, "note_segments"),
    ]
    if uninformative:
        plan.append((".gene_cnv_uninformative.tsv", UNINFORMATIVE_COLUMNS, uninformative,
                     "note_uninformative"))
    for suffix, columns, rows, note in plan:
        cnt.write_table(f"{prefix}{suffix}", columns + REFERENCE_COLUMNS,
                        filled(rows, columns, reference),
                        notes=head_notes(rules, reference, note, facts))


class Place:
    """What a sample is expected to hold at a region or on a chromosome.

    copies  the copies, as text: a number, or the wording for not determined
    share   the depth those copies give on target, as a share of what two
            copies give on the autosomes; None where the copies are not
            determined and the depth is read as the step always read it
    basis   why, in words
    read    False where no copy is expected: such a region is not read
    unread  the wording that stands for the level of the region where its
            depth has nothing to be read against (the copies are known, the
            share of their reads that reached the alignment is not); empty
            where the depth is read. Such a region keeps its row with what
            was measured; its level, ratio, copies and call are this
            wording, and it has no part in the baseline of its chromosome.
            share is then None and nothing stands in its place: the step
            sets the bins of such a region against the median depth of the
            region itself, which places them against each other only"""

    def __init__(self, copies, share, basis, read=True, unread=""):
        self.copies, self.share, self.basis, self.read = str(copies), share, str(basis), bool(read)
        self.unread = str(unread)
        self.number = int(self.copies) if self.copies.isdigit() else None

    def cells(self, rules: cnt.Rules) -> dict:
        return {"copies_expected": self.copies,
                "depth_share_expected": (self.unread if self.unread else
                                         rules.s("depth_share_own_level") if self.share is None
                                         else f"{self.share:g}"),
                "copies_expected_basis": self.basis}

    def level_cells(self, cells: dict) -> dict:
        """The cells of the level of a region (median_log2, log2_vs_panel,
        ratio, copy_number): as given, or the wording of a region whose
        depth has nothing to be read against."""
        return {k: self.unread for k in cells} if self.unread else dict(cells)

    def copy_number(self, rules: cnt.Rules, copies_of_two: float) -> str:
        """The copies of the sample, from the copies that the same depth
        would mean where two are expected."""
        if self.unread:
            return self.unread
        if self.number is None:
            return rules.s("copies_not_stated")
        # where no copy is expected the depth was read against one copy
        return f"{copies_of_two * max(self.number, 1) / 2.0:.2f}"


# The columns of the table of the quality step on a window of X that Y also
# carries (bin/qc_xy_window.py) that this step reads.
QUALITY_COLUMNS = ("sample", "test", "value", "reading", "reading_rule")


class KeptShare:
    """The share of the reads of a region of X present twice in either sex
    that were kept during sequencing, for one sample, and where the value is
    from.

    Two copies lie in such a region in either sex. A sequencer whose
    reference holds the region on Y too, with an interval file that lists it
    on X only, rejects about half of its reads; a sequencer set up to match
    keeps them all. Which of the two happened is a property of the run of the
    sample, and the quality step QC_XY_WINDOW measures it. Handed the table
    of that step, the share is

      the depth ratio that step measured   where its reading of the two tests
                                           together carries the key named in
                                           the row kept_share_rejected_rule
      two_copy_region_kept_share_kept      where it carries one of the keys of
                                           the row kept_share_kept_rules: the
                                           step reads the reads as kept
      not assessed                         for every other reading

    and, without a table, two_copy_region_kept_share_fallback. source is the
    wording that says which of the four it is, for the row of a region and
    for the head of the tables.

    The measured ratio is the sample's own depth in the window. A change of
    copies of the whole window lies in the same ratio, so the row of such a
    region then reads close to two copies whatever the sample holds there;
    the wording of the row says so.

    Not assessed: the quality step reads the window neither as rejected nor
    as kept (its tests disagree, one lies between its limits, or one was not
    read). No share is then taken in its place: value is None, the depth of
    the region has nothing to be read against, and the row of the region
    reads not assessed, with the reading of that step and of each of its
    tests as the reason."""

    def __init__(self, value, source: str):
        if value is not None and not 0.0 < value <= 1.0:
            die(f"the share of reads kept is {value:g}: a share above 0 and at most 1 is needed")
        self.value, self.source = (None if value is None else float(value)), str(source)
        self.assessed = value is not None

    @classmethod
    def not_assessed(cls, source: str):
        """No share: the quality step does not say what happened to the reads."""
        return cls(None, source)

    @classmethod
    def fallback(cls, rules: cnt.Rules):
        """No table of the quality step: the value of the rules table."""
        return cls(rules.f("two_copy_region_kept_share_fallback"), rules.s("kept_share_source_fallback"))

    @classmethod
    def from_quality_table(cls, rules: cnt.Rules, path, sample: str):
        """The share of one sample from its <sample>.xy_window_qc.tsv."""
        name = Path(path).name
        try:
            rows = cnt.read_table(path)
        except OSError as exc:
            die(f"table of the quality step: {exc}")
        if not rows:
            die(f"{name}: the table of the quality step holds no row")
        missing = [c for c in QUALITY_COLUMNS if c not in rows[0]]
        if missing:
            die(f"{name}: the table of the quality step has no column {', '.join(missing)}")
        if {r["sample"] for r in rows} != {str(sample)}:
            die(f"{name}: the table of the quality step is not that of the sample {sample}")
        by_test = {}
        for r in rows:
            if r["test"] in by_test:
                die(f"{name}: the table of the quality step holds two rows of the test {r['test']}")
            by_test[r["test"]] = r
        reading_row, ratio_row = rules.s("kept_share_reading_row"), rules.s("kept_share_ratio_row")
        for wanted in (reading_row, ratio_row):
            if wanted not in by_test:
                die(f"{name}: the table of the quality step has no row of the test {wanted}")
        together = by_test[reading_row]
        if together["reading_rule"] == rules.s("kept_share_rejected_rule"):
            cell = by_test[ratio_row]["value"]
            try:
                value = float(cell)
            except ValueError:
                die(f"{name}: the window reads rejected and the row {ratio_row} holds no number ({cell})")
            return cls(value, rules.s("kept_share_source_measured").format(reading=together["reading"]))
        if together["reading_rule"] in [k.strip() for k in rules.s("kept_share_kept_rules").split(";")]:
            value = rules.f("two_copy_region_kept_share_kept")
            return cls(value, rules.s("kept_share_source_kept").format(
                share=f"{value:g}", reading=together["reading"]))
        tests = "".join(rules.s("kept_share_test_reading").format(test=r["test"], reading=r["reading"])
                        for r in rows if r["test"] != reading_row)
        return cls.not_assessed(rules.s("kept_share_source_not_assessed").format(
            reading=together["reading"], tests=tests))


class Expected:
    """The copies a sample is expected to hold, place by place: two on an
    autosome; on a sex chromosome what the table of SAMPLE_SEX gives for the
    reference of this alignment. sex is the line of that table as
    bin/sex_table.py reads it, or None when no table was given; label names
    the reference in that table; x and y are the names by which the step
    knows the sex chromosomes of the alignment.

    A region of X present twice in either sex holds two copies. Its depth is
    read against the share of its reads that were kept during sequencing:
    kept, a KeptShare, which is that of the sample where the quality step
    measured it. Without one the fallback of the rules table is used, and
    every row says that it is the fallback. Where the quality step does not
    assess the window the region is not read against any share: its row
    reads not assessed, with the reason."""

    def __init__(self, rules: cnt.Rules, sex, label, x: str, y: str, kept=None):
        self.rules, self.sex, self.label, self.x, self.y = rules, sex, label, x, y
        self.kept = kept if kept is not None else KeptShare.fallback(rules)
        self.source = ""
        if sex is not None:
            if not label or label not in sex["two_copy"]:
                die(f"the sex table holds regions for {', '.join(sorted(sex['two_copy']))}; "
                    f"'{label}' was asked for")
            if (sex["x_chromosome"], sex["y_chromosome"]) != (x, y):
                die(f"the sex table names {sex['x_chromosome']} and {sex['y_chromosome']}; "
                    f"this step reads {x} and {y}")
            self.source = rules.s("sex_source_statement").format(source=sex["sex_source"])

    def statement(self) -> str:
        """One line for the head of the tables."""
        if self.sex is None:
            return ("no table of the sample's sex was given: no copies are expected on the sex "
                    "chromosomes, and none are stated there")
        head = (f"sex of the sample: {self.sex['sex']} ({self.source}); copies expected on the sex "
                f"chromosomes from that table, regions of the reference '{self.label}'; ")
        if not self.kept.assessed:
            return head + self.rules.s("statement_two_copy_region_not_assessed").format(
                x=self.x, source=self.kept.source)
        return (f"{head}a region of "
                f"{self.x} present twice in either sex is read against {self.kept.value:g} of what two "
                f"copies give: {self.kept.source}")

    def _undetermined(self, chrom: str) -> Place:
        # X is then read against the sample's own level of the chromosome
        # (no share), Y against the depth of the autosomes (share 1).
        key = "expected_no_sex_table" if self.sex is None else "expected_not_determined"
        return Place(self.rules.s("copies_expected_not_determined"), None if chrom == self.x else 1.0,
                     self.rules.s(key).format(source=self.source))

    def _by_count(self, chrom: str, copies: str, masked: bool = False) -> Place:
        if copies == "0":
            key = "expected_none_masked" if masked else "expected_none_sex"
            return Place("0", 0.5, self.rules.s(key).format(sex=self.sex["sex"], source=self.source),
                         read=False)
        if copies in ("1", "2"):
            return Place(copies, int(copies) / 2.0, self.rules.s("expected_sex_chromosome").format(
                sex=self.sex["sex"], source=self.source))
        return self._undetermined(chrom)

    def at(self, chrom: str, start: int, end: int) -> Place:
        """A region (0-based start, end exclusive)."""
        if chrom not in (self.x, self.y):
            return Place("2", 1.0, self.rules.s("expected_autosome"))
        if self.sex is None:
            return self._undetermined(chrom)
        first, last = int(start) + 1, int(end)
        if chrom == self.x and any(c == chrom and a <= last and b >= first
                                   for c, a, b in self.sex["two_copy"][self.label]):
            if not self.kept.assessed:
                return Place("2", None, self.rules.s("expected_two_copy_region_not_assessed").format(
                    source=self.kept.source), unread=self.rules.s("level_not_assessed"))
            return Place("2", self.kept.value, self.rules.s("expected_two_copy_region").format(
                share=f"{self.kept.value:g}", source=self.kept.source))
        copies = sex_table.copies(self.sex, chrom, start, end, self.label)
        masked = (chrom == self.y and copies == "0" and self.sex["y_copies"] != "0")
        return self._by_count(chrom, copies, masked)

    def chromosome(self, chrom: str) -> Place:
        """A whole chromosome, outside its regions present twice or masked."""
        if chrom not in (self.x, self.y):
            return Place("2", 1.0, self.rules.s("expected_autosome"))
        if self.sex is None:
            return self._undetermined(chrom)
        return self._by_count(chrom, self.sex["x_copies" if chrom == self.x else "y_copies"])


class Transcript:
    """The exons of one gene as (start, end, number), numbered in the order
    of the transcript named, and what made that transcript the choice."""

    def __init__(self, gene, accession, basis, exons):
        self.gene, self.accession, self.basis = str(gene), str(accession), str(basis)
        self.exons = list(exons)


def read_reference_transcripts(path) -> dict:
    """gene -> (transcript, tag) from the table of reference transcripts of a
    panel (bin/derive_reference_transcripts.py). A gene whose row names no
    transcript is left out."""
    named = {}
    for row in cnt.read_table(path):
        for column in ("gene", "transcript", "tag"):
            if not row.get(column):
                die(f"{path}: a row without {column}")
        if row["transcript"] != NO_VALUE:
            named[row["gene"].upper()] = (row["transcript"], row["tag"])
    return named


def load_transcripts(rules: cnt.Rules, gff, wanted, named) -> dict:
    """gene -> [Transcript, ...] for the genes wanted: the exons of one
    transcript of the annotation each. named is what
    read_reference_transcripts() gives, or None when no table was given.

    The transcript is the one named for the gene, when the annotation holds
    it; the same accession in another version, when only that is there; and
    otherwise the longest transcript of the annotation, which is the choice
    of the step without a rules table. The basis of the entry says which. An
    annotation may hold a named transcript at more than one place (a gene
    present twice in the assembly): every place is an entry, and
    region_transcripts() takes the one that lies in the region."""
    if not gff or not Path(gff).exists():
        return {}
    want = {str(w).upper() for w in wanted}
    records = {}                 # gene -> {record id: [accession, [(start, end, strand)]]}
    opener = gzip.open if str(gff).endswith(".gz") else open
    with opener(gff, "rt") as fh:
        for line in fh:
            if not line or line[0] == "#":
                continue
            f = line.rstrip("\n").split("\t")
            if len(f) < 9 or f[2] not in ("mRNA", "exon", "transcript"):
                continue
            attrs = dict(kv.split("=", 1) for kv in f[8].rstrip(";").split(";") if "=" in kv)
            gene = (attrs.get("gene") or attrs.get("Name") or "").upper()
            if gene not in want:
                continue
            if f[2] == "exon":
                record = records.get(gene, {}).get(attrs.get("Parent", ""))
                if record is not None:
                    record[1].append((int(f[3]) - 1, int(f[4]), f[6]))
            else:
                rid = attrs.get("ID", "")
                accession = attrs.get("transcript_id") or (rid[4:] if rid.startswith("rna-") else rid)
                records.setdefault(gene, {}).setdefault(rid, [accession, []])

    def numbered(exons):
        ordered = sorted(exons, key=lambda e: e[0], reverse=(exons[0][2] == "-"))
        return [(s, e, i + 1) for i, (s, e, _) in enumerate(ordered)]

    out = {}
    for gene, by_id in records.items():
        usable = [v for v in by_id.values() if v[1]]
        if not usable:
            continue
        name = named.get(gene) if named is not None else None
        chosen, basis = [], ""
        if name:
            chosen, basis = [v for v in usable if v[0] == name[0]], name[1]
            if not chosen:
                stem = name[0].split(".")[0]
                chosen = [v for v in usable if v[0].split(".")[0] == stem]
                basis = rules.s("transcript_basis_other_version").format(transcript=name[0])
        if not chosen:
            # The first of the longest, as the step without a rules table takes it.
            chosen = [max(usable, key=lambda v: sum(e - s for s, e, _ in v[1]))]
            basis = rules.s("transcript_basis_no_table" if named is None else
                            "transcript_basis_absent" if name else
                            "transcript_basis_not_named").format(transcript=name[0] if name else NO_VALUE)
        out[gene] = [Transcript(gene, v[0], basis, numbered(v[1])) for v in chosen]
    return out


def region_transcripts(by_gene: dict, tokens, start: int, end: int) -> list:
    """The transcripts of the genes that a region names, in the order of its
    tokens. Where the annotation holds a transcript at more than one place,
    the place with the most exon bases inside the region is taken, and the
    first of them when none lies in it."""
    out = []
    for token in tokens:
        places = by_gene.get(str(token).upper(), [])
        if places:
            out.append(max(places, key=lambda t: sum(max(0, min(e, end) - max(s, start))
                                                     for s, e, _ in t.exons)))
    return out


class Region:
    """One panel region as the step holds it: the positions of its bins, the
    sample's own values, the reference-adjusted values and the transcripts of
    its genes (Transcript); which of its bins have cover in the sample; and for
    every run-mate its own values over the same bins and which of them have
    cover. A run-mate is a list of values: nothing names it. Without the
    last three every bin counts as covered and there is no run-mate."""

    def __init__(self, sample, name, chrom, positions, own, adjusted, exons,
                 covered=None, mates=(), mates_covered=(), copies_expected="2"):
        self.sample, self.name, self.chrom = sample, name, chrom
        self.copies_expected = str(copies_expected)
        self.positions, self.own, self.adjusted = positions, own, adjusted
        self.exons = list(exons)
        self.covered = (np.ones(len(positions), dtype=bool) if covered is None
                        else np.asarray(covered, dtype=bool))
        self.mates = [np.asarray(m, dtype=float) for m in mates]
        self.mates_covered = [np.asarray(c, dtype=bool) for c in mates_covered]
        if len(self.mates) != len(self.mates_covered):
            die(f"region {name}: {len(self.mates)} run-mate(s) with values and "
                f"{len(self.mates_covered)} with cover")


def measured_cells(rules: cnt.Rules, depths, autosomal_median: float, covered_fraction: float,
                   mates: list, medians: list, chrom: str, positions) -> dict:
    """What was measured over the bins of a region. In the sample: the
    median depth of its bins, that depth over the sample's autosomal median,
    and the share of the bins that have cover. In every run-mate: the last
    two, each against the run-mate's own autosomal median. mates are depths
    keyed by (chrom, start); a run-mate without a value over these bins, or
    without an autosomal median, reads as not assessed."""
    not_assessed = rules.s("depth_not_assessed")
    mate_depths, mate_shares = [], []
    for mate, median in zip(mates, medians):
        depth = np.array([mate.get((chrom, int(p)), np.nan) for p in positions], dtype=float)
        if not median > 0 or np.all(np.isnan(depth)):
            mate_depths.append(not_assessed)
            mate_shares.append(not_assessed)
            continue
        mate_depths.append(f"{float(np.nanmedian(depth)) / median:.3f}")
        with np.errstate(invalid="ignore"):
            mate_shares.append(f"{float(np.mean(depth >= median * covered_fraction)):.3f}")
    depths = np.asarray(depths, dtype=float)
    return {
        "median_depth": f"{float(np.median(depths)):.1f}",
        "depth_over_autosomal_median": f"{float(np.median(depths)) / autosomal_median:.3f}",
        "covered_share": f"{float(np.mean(depths >= autosomal_median * covered_fraction)):.3f}",
        "run_mate_depths_over_autosomal_median": ";".join(mate_depths) or NOT_APPLICABLE,
        "run_mate_covered_shares": ";".join(mate_shares) or NOT_APPLICABLE,
    }


def run_mate_values(mates: list, medians: list, chrom: str, positions, covered_fraction: float):
    """Every run-mate's own values over the bins of a region, as the step
    computes the sample's own (log2 of the depth of the bin over the autosomal
    median, the depth floored), and which of the bins have cover in it. mates
    are depths keyed by (chrom, start). The dosage of chrX is left in: every
    reading below is a departure from the level of the region, which does not
    hold a factor common to its bins. A run-mate without a value, or without
    an autosomal median, gives no number."""
    values, covered = [], []
    for mate, median in zip(mates, medians):
        depth = np.array([mate.get((chrom, int(p)), np.nan) for p in positions], dtype=float)
        if not median > 0:
            depth = np.full(len(depth), np.nan)
            median = 1.0
        with np.errstate(invalid="ignore"):
            values.append(np.log2(np.maximum(depth, DEPTH_FLOOR) / median))
            covered.append(depth >= median * covered_fraction)
    return values, covered


class Scan:
    """The settings of the scan, which stay parameters of the pipeline."""

    def __init__(self, min_z, min_effect, min_bins, binsize, purity, exon_edge_tol):
        self.min_z, self.min_effect, self.min_bins = float(min_z), float(min_effect), int(min_bins)
        self.binsize, self.purity, self.exon_edge_tol = int(binsize), float(purity), int(exon_edge_tol)


def exon_numbers(numbers) -> str:
    """Exon numbers as '4-7' or '2,5,9'; 'none' when there is none."""
    hit = sorted(numbers)
    if not hit:
        return NO_VALUE
    runs, run = [], [hit[0]]
    for n in hit[1:]:
        if n == run[-1] + 1:
            run.append(n)
        else:
            runs.append(run)
            run = [n]
    runs.append(run)
    return ",".join(f"{r[0]}-{r[-1]}" if len(r) > 1 else str(r[0]) for r in runs)


def exon_reading(rules: cnt.Rules, transcripts: list, start: int, end: int, tol: int):
    """What the exons say of a segment: (wording, distance of the start to the
    nearest exon boundary, distance of the end, exon numbers, whether an exon
    is covered or the region has no annotation). The exon numbers are one
    entry per transcript with exons, in the order given, joined by ';'.
    Nothing is decided here."""
    transcripts = [t for t in transcripts if t.exons]
    if not transcripts:
        return rules.s("exon_support_unannotated"), NOT_APPLICABLE, NOT_APPLICABLE, NO_VALUE, True
    numbers = [exon_numbers([n for s, e, n in t.exons if s < end and start < e]) for t in transcripts]
    covered = any(n != NO_VALUE for n in numbers)
    boundaries = [x for t in transcripts for s, e, _ in t.exons for x in (s, e)]
    d_start = min(abs(start - x) for x in boundaries)
    d_end = min(abs(end - x) for x in boundaries)
    if not covered:
        key = "exon_support_none"
    elif min(d_start, d_end) <= tol:
        key = "exon_support_near"
    else:
        key = "exon_support_far"
    return rules.s(key).format(tol=f"{tol:,}"), str(d_start), str(d_end), ";".join(numbers), covered


def spread(values) -> float:
    """Median absolute deviation as a standard deviation, as the scan takes it."""
    a = np.asarray(values, dtype=float)
    a = a[~np.isnan(a)]
    if a.size == 0:
        return 0.0
    return 1.4826 * float(np.median(np.abs(a - np.median(a))))


def scan_hits(departures, sd: float, scan: Scan):
    """Every window that meets the two conditions of the scan, strongest
    first, as (z, first bin, last bin, mean departure, bins), and the running
    sum of the departures. Statistic and window sizes are those of segment()
    in bin/call_gene_cnv.py."""
    n = len(departures)
    scales = sorted(set(SCAN_SCALES) | {scan.min_bins, scan.min_bins * 2})
    scales = [s for s in scales if scan.min_bins <= s <= n] or [scan.min_bins]
    sums = np.concatenate([[0.0], np.nancumsum(departures)])
    hits = []
    for w in scales:
        if w > n:
            continue
        means = (sums[w:] - sums[:-w]) / w
        se = sd / np.sqrt(w)
        z = means / se if se > 0 else np.zeros_like(means)
        for i in np.where((np.abs(z) >= scan.min_z) & (np.abs(means) >= scan.min_effect))[0]:
            hits.append((abs(z[i]), int(i), int(i + w - 1), float(means[i]), w))
    hits.sort(reverse=True)
    return hits, sums


def scanned_windows(adjusted, positions, scan: Scan) -> list:
    """The windows of the scan alone, as segment() of the step returns them:
    (position of the first bin, of the last bin, level, bins). Kept so that a
    test can hold this module's scan against the scan of the step."""
    values = np.asarray(adjusted, dtype=float)
    if len(values) < scan.min_bins:
        return []
    level = float(np.nanmedian(values))
    hits, _ = scan_hits(values - level, spread(values) or SPREAD_WHEN_FLAT, scan)
    taken, out = [], []
    for _z, i, j, mean, w in hits:
        if any(not (j < a or i > b) for a, b in taken):
            continue
        taken.append((i, j))
        out.append((int(positions[i]), int(positions[j]), mean + level, w))
    out.sort(key=lambda r: r[0])
    return out


def best_interval(sums, i: int, j: int, lo: int, hi: int, sign: int, scan: Scan):
    """The interval of bins within lo..hi that overlaps the window i..j and has
    the highest score: its mean departure in the direction of the window times
    the root of its length, the statistic of the scan without the spread. It
    holds at least the shortest segment and its mean meets the effect the scan
    asks for; the window itself is such an interval."""
    first = np.arange(lo, j + 1)[:, None]
    last = np.arange(i, hi + 1)[None, :]
    length = last - first + 1
    safe = np.maximum(length, 1)
    total = sign * (sums[last + 1] - sums[first])
    allowed = (length >= scan.min_bins) & (total / safe >= scan.min_effect)
    score = np.where(allowed, total / np.sqrt(safe), -np.inf)
    k = int(np.argmax(score))
    row, col = divmod(k, score.shape[1])
    if not np.isfinite(score[row, col]):
        return i, j
    return int(first[row, 0]), int(last[0, col])


def levels(departures, a: int, b: int, sd: float, scan: Scan, max_depth: int, depth: int = 0) -> list:
    """The interval a..b as its levels. The stretch inside it, or at one of its
    ends, whose mean differs most clearly from the mean of the rest is taken
    out if the difference meets the two conditions of the scan (the effect,
    and the z of a difference of two means); then the same inside every part.
    Returns the parts in order; one part when nothing is taken out."""
    n = b - a + 1
    if n < 2 * scan.min_bins or depth >= max_depth:
        return [(a, b)]
    sums = np.concatenate([[0.0], np.nancumsum(np.asarray(departures[a:b + 1], dtype=float))])
    first = np.arange(n)[:, None]
    last = np.arange(n)[None, :]
    inside = last - first + 1
    outside = n - inside
    allowed = ((inside >= scan.min_bins) & (outside >= scan.min_bins)
               & ((first == 0) | (first >= scan.min_bins))
               & ((last == n - 1) | (n - 1 - last >= scan.min_bins)))
    total = sums[1:][None, :] - sums[:-1][:, None]
    difference = total / np.maximum(inside, 1) - (sums[-1] - total) / np.maximum(outside, 1)
    z = (np.abs(difference) * np.sqrt(np.maximum(inside, 0) * np.maximum(outside, 0) / n) / sd)
    z = np.where(allowed & (np.abs(difference) >= scan.min_effect), z, -np.inf)
    row, col = divmod(int(np.argmax(z)), n)
    if not np.isfinite(z[row, col]) or z[row, col] < scan.min_z:
        return [(a, b)]
    parts = ([(0, row - 1)] if row > 0 else []) + [(row, col)] + ([(col + 1, n - 1)] if col < n - 1 else [])
    out = []
    for u, v in parts:
        out.extend(levels(departures, a + u, a + v, sd, scan, max_depth, depth + 1))
    return out


def fitted_segments(adjusted, scan: Scan, span_windows: int, max_depth: int):
    """The segments of a region in bins: every accepted window with its fitted
    interval and the levels of that interval. Returns the list (each a dict
    with the bins of the part, of the scanned window and of the fitted
    interval, the number of levels, the mean departure and its z), the level
    of the region and the spread of its bins."""
    values = np.asarray(adjusted, dtype=float)
    n = len(values)
    level = float(np.nanmedian(values)) if n else 0.0
    if n < scan.min_bins:
        return [], level, SPREAD_WHEN_FLAT
    departures = values - level
    sd = spread(values) or SPREAD_WHEN_FLAT
    hits, sums = scan_hits(departures, sd, scan)
    taken, out = [], []

    def part(pa, pb, i, j, a, b, n_levels):
        mean = float((sums[pb + 1] - sums[pa]) / (pb - pa + 1))
        return {"first": pa, "last": pb, "scan_first": i, "scan_last": j, "fitted_first": a,
                "fitted_last": b, "levels": n_levels, "departure": mean,
                "z": abs(mean) * float(np.sqrt(pb - pa + 1)) / sd}

    for _z, i, j, mean, w in hits:
        if any(not (j < a or i > b) for a, b in taken):
            continue
        # The edges may move by so many window lengths, and not into a segment already taken.
        lo, hi = max(0, i - span_windows * w), min(n - 1, j + span_windows * w)
        for a, b in taken:
            if b < i:
                lo = max(lo, b + 1)
            if a > j:
                hi = min(hi, a - 1)
        a, b = best_interval(sums, i, j, lo, hi, 1 if mean > 0 else -1, scan)
        taken.append((a, b))
        parts = levels(departures, a, b, sd, scan, max_depth)
        kept = [part(pa, pb, i, j, a, b, len(parts)) for pa, pb in parts]
        if len(parts) > 1:
            # A part is a segment by the conditions of the scan, like any other.
            kept = [p for p in kept if p["last"] - p["first"] + 1 >= scan.min_bins
                    and abs(p["departure"]) >= scan.min_effect and p["z"] >= scan.min_z]
        # No part is a segment by itself: the fitted interval is the row.
        out.extend(kept or [part(a, b, i, j, a, b, len(parts))])
    out.sort(key=lambda p: p["first"])
    return out, level, sd


def depth_reading(values, first: int, last: int):
    """What one sample's own depth reads over the bins first..last of a
    region: their mean against the level of the region (the median of its
    bins), and the z of that departure by the statistic of the scan. None
    where the sample has no value in those bins."""
    values = np.asarray(values, dtype=float)
    part = values[first:last + 1]
    n = int(np.sum(~np.isnan(part)))
    if n == 0:
        return None
    departure = float(np.nanmean(part) - np.nanmedian(values))
    return departure, abs(departure) * float(np.sqrt(n)) / (spread(values) or SPREAD_WHEN_FLAT)


def segment_counts(rules: cnt.Rules, rows: list) -> str:
    """One line for the log of the step: the segments, those in the default
    view, and those of each reading of own depth."""
    readings = [rules.s(k) for k in ("own_reading_shown", "own_reading_mirror", "own_reading_not_shown")]
    text = [f"{len(rows):,} segment(s)",
            f"{sum(1 for r in rows if r['default_view'] == 'yes'):,} in the default view"]
    text += [f"{sum(1 for r in rows if r['own_depth_reading'] == w):,} {w}" for w in readings]
    return "; ".join(text)


class NoReads:
    """Which bins of a region have no reads, or almost none, in the sample although a run-mate has its usual
    depth there: no fault of the place, a finding."""

    def __init__(self, rules: cnt.Rules, region: Region):
        try:
            expected = float(region.copies_expected)
        except ValueError:
            expected = 2.0          # not determined: the limit of a bin with cover
        self.min_share = rules.f("no_reads_min_bin_share")
        self.said = rules.s("no_reads_said_one_copy" if expected == 1 else "no_reads_said")
        empty = np.asarray(region.own, dtype=float) < np.log2(rules.f("no_reads_max_depth_share") * (expected or 2.0) / 2.0)
        usual = np.zeros(len(empty), dtype=int)
        for own, covered in zip(region.mates, region.mates_covered):
            level = np.nanmedian(own) if np.isfinite(own).any() else np.nan
            with np.errstate(invalid="ignore"):
                usual += covered & (own >= level + np.log2(rules.f("no_reads_usual_share")))
        readable = usual >= rules.i("no_reads_min_samples")
        self.found = empty & readable
        # what still holds a segment back: a bin without cover, in the sample or in a run-mate, that no run-mate has its usual
        # depth at. At the edge of a loss a bin has part of its reads: it is without cover and not empty, and the place can be read
        self.holds_back = ~region.covered
        for covered in region.mates_covered:
            self.holds_back = self.holds_back | ~covered
        self.holds_back = self.holds_back & ~readable

    def reads(self, first: int, last: int) -> bool:
        """Whether a loss over these bins reads as one without reads."""
        return float(np.mean(self.found[first:last + 1])) > self.min_share

    def explains(self, first: int, last: int) -> bool:
        """Whether every bin without cover in it is explained."""
        return self.reads(first, last) and not self.holds_back[first:last + 1].any()


def region_segments(rules: cnt.Rules, region: Region, scan: Scan, copies_of) -> list:
    """The segments of one region as rows; copies_of turns a log2 ratio into
    copies at the purity given: a number, or the words that stand for it where
    the copies expected at the region are not determined."""

    def copies(log2: float) -> str:
        value = copies_of(log2, scan.purity)
        return value if isinstance(value, str) else f"{value:.2f}"

    rows = []
    n_region = len(region.adjusted)
    exon_needed = rules.s("default_view_exon_needed") == "yes"
    own_needed = rules.s("default_view_own_depth_needed") == "yes"
    own_min, own_min_z = rules.f("own_shows_min_log2"), rules.f("own_shows_min_z")
    mate_min, mate_min_z = rules.f("mate_shows_min_log2"), rules.f("mate_shows_min_z")
    min_share, min_z = rules.f("default_view_min_covered_share"), rules.f("default_view_min_z")
    not_assessed = rules.s("depth_not_assessed")
    annotated = [t for t in region.exons if t.exons]
    transcript_cells = {
        "transcript_gene": ";".join(t.gene for t in annotated) or NO_VALUE,
        "transcript": ";".join(t.accession for t in annotated) or NO_VALUE,
        "transcript_basis": ";".join(t.basis for t in annotated) or rules.s("exon_support_unannotated"),
    }
    # The level of the region is what the scan measures every window against.
    found, region_level, _sd = fitted_segments(region.adjusted, scan, rules.i("fit_span_windows"),
                                               rules.i("levels_max_depth"))
    positions = region.positions
    no_reads = NoReads(rules, region)
    for seg in found:
        n_bins = seg["last"] - seg["first"] + 1
        if n_bins == n_region:
            continue        # the whole region: that is its row in the table of regions
        start, end = int(positions[seg["first"]]), int(positions[seg["last"]]) + scan.binsize
        departure = seg["departure"]
        level = departure + region_level
        wording, d_start, d_end, numbers, exon_or_unannotated = exon_reading(
            rules, region.exons, start, end, scan.exon_edge_tol)
        # What the sample's own depth and each run-mate's own depth read over the same bins.
        direction = 1 if departure > 0 else -1
        own = depth_reading(region.own, seg["first"], seg["last"])
        mates = [depth_reading(m, seg["first"], seg["last"]) for m in region.mates]
        shown = own is not None and own[0] * direction >= own_min and own[1] >= own_min_z
        mirrored = not shown and any(m is not None and -m[0] * direction >= mate_min and m[1] >= mate_min_z
                                     for m in mates)
        share = float(np.mean(region.covered[seg["first"]:seg["last"] + 1]))
        mate_shares = [float(np.mean(c[seg["first"]:seg["last"] + 1])) for c in region.mates_covered]
        outside = []
        if exon_needed and not exon_or_unannotated:
            outside.append(rules.s("outside_no_exon"))
        if own_needed and not shown:
            outside.append(rules.s("outside_mirror" if mirrored else "outside_not_own"))
        lost = direction < 0 and no_reads.reads(seg["first"], seg["last"])
        if min(mate_shares + [share]) < min_share and not (lost and no_reads.explains(seg["first"], seg["last"])):
            outside.append(rules.s("outside_not_covered"))
        if seg["z"] < min_z:
            outside.append(rules.s("outside_low_z").format(z=f"{min_z:g}"))
        rows.append({
            "sample": region.sample, "region": region.name, "chrom": region.chrom,
            "start": start, "end": end, "n_bins": n_bins, "span_bp": end - start,
            "departure_log2": f"{departure:.3f}", "z": f"{seg['z']:.1f}",
            "region_level_log2": f"{region_level:.3f}",
            "median_log2": f"{level:.3f}",
            "scan_start": int(positions[seg["scan_first"]]),
            "scan_end": int(positions[seg["scan_last"]]) + scan.binsize,
            "fitted_start": int(positions[seg["fitted_first"]]),
            "fitted_end": int(positions[seg["fitted_last"]]) + scan.binsize,
            "levels_in_fitted_interval": seg["levels"],
            "copy_number": copies(departure),
            "copies_expected": region.copies_expected,
            "call": "LOSS" if departure < 0 else "GAIN",
            "own_departure_log2": f"{own[0]:.3f}" if own else not_assessed,
            "own_z": f"{own[1]:.1f}" if own else not_assessed,
            "run_mate_departures_log2": ";".join(f"{m[0]:.3f}" if m else not_assessed for m in mates)
                                        or NOT_APPLICABLE,
            "run_mate_z": ";".join(f"{m[1]:.1f}" if m else not_assessed for m in mates) or NOT_APPLICABLE,
            "own_depth_reading": rules.s("own_reading_shown" if shown else "own_reading_mirror" if mirrored
                                         else "own_reading_not_shown"),
            "covered_share": f"{share:.3f}",
            "covered_share_lowest_run_mate": f"{min(mate_shares):.3f}" if mate_shares else NOT_APPLICABLE,
            "no_reads": no_reads.said if lost else NO_VALUE,
            **transcript_cells,
            "exons": numbers, "exon_support": wording,
            "edge_start_to_exon_bp": d_start, "edge_end_to_exon_bp": d_end,
            "default_view": "no" if outside else "yes",
            "outside_default_view_because": "; ".join(outside) if outside else NO_VALUE,
            "note": rules.s("segment_note"),
        })
    return rows


def write_gz_table(path, columns: list, rows, notes=()) -> None:
    """A compressed table whose bytes do not depend on the time of writing."""
    with open(path, "wb") as raw:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as gz:
            with io.TextIOWrapper(gz, encoding="utf-8", newline="\n") as out:
                for n in notes:
                    out.write(f"# {n}\n")
                out.write("\t".join(columns) + "\n")
                for cells in rows:
                    if len(cells) != len(columns) or any(str(c) == "" for c in cells):
                        die(f"{path}: a row with an empty cell or a wrong number of cells")
                    out.write("\t".join(str(c) for c in cells) + "\n")


def write_bins(path, rules: cnt.Rules, reference: Reference, facts: list, by_region: dict,
               depths: dict, autosomal_median: float, covered_fraction: float, binsize: int,
               reference_values: dict, mates: list, mate_medians: list, unread=None) -> int:
    """The per-bin table. by_region: region -> [(chrom, start, log2 own, log2
    reference-adjusted)], as the step holds it; depths and reference_values are
    keyed by (chrom, start); mates are the run-mates' depths in the same keys,
    in an order that the caller has made independent of any sample name.
    unread: region -> the wording that stands for its level, for the regions
    whose depth has nothing to be read against; their own values are that
    wording, and so is a reference-adjusted value that no reference value
    was used for, which is the own value."""
    unread = unread or {}
    columns = (BIN_COLUMNS + [f"run_mate_{i + 1}" for i in range(len(mates))] + REFERENCE_COLUMNS)
    tail = [reference.kind, str(reference.n)]
    order = sorted(by_region, key=lambda name: (cnt.chrom_key(by_region[name][0][0]),
                                                by_region[name][0][0],
                                                min(v[1] for v in by_region[name]), name))

    def rows():
        for name in order:
            for chrom, start, own, adjusted in sorted(by_region[name], key=lambda v: v[1]):
                key = (chrom, int(start))
                depth = depths[key]
                ref_value = reference_values.get(key)
                used = ref_value is not None and ref_value > 0
                word = unread.get(name, "")
                cells = [name, chrom, int(start), int(start) + binsize, f"{depth:.2f}",
                         "yes" if depth >= autosomal_median * covered_fraction else "no",
                         cnt.fmt(depth / autosomal_median), word or cnt.fmt(own),
                         cnt.fmt(ref_value) if used else "not available",
                         "yes" if used else "no", word if word and not used else cnt.fmt(adjusted)]
                for mate, median in zip(mates, mate_medians):
                    value = mate.get(key)
                    cells.append(cnt.fmt(value / median)
                                 if value is not None and median > 0 else "not assessed")
                yield cells + tail

    n = sum(len(v) for v in by_region.values())
    write_gz_table(path, columns, rows(), notes=head_notes(rules, reference, "note_bins", facts))
    return n
