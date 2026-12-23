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
  - no cell of a table is empty.

Nothing here names a gene, a sample or a coordinate; every wording and every
limit comes from the rules table (assets/gene_cnv_rules.tsv).
"""
from __future__ import annotations

import gzip
import hashlib
import io
from pathlib import Path

import copy_number_tables as cnt

__version__ = "0.1.0"

REFERENCE_COLUMNS = ["reference_kind", "reference_n"]
CHROM_COLUMNS = ["sample", "chrom", "n_regions", "median_log2", "copy_number", "call",
                 "used_as_baseline"]
REGION_COLUMNS = ["sample", "region", "chrom", "start", "end", "n_bins", "median_log2",
                  "log2_vs_panel", "chrom_baseline", "ratio", "copy_number", "call",
                  "n_reference_samples"]
SEGMENT_COLUMNS = ["sample", "region", "chrom", "start", "end", "n_bins", "span_bp",
                   "median_log2", "copy_number", "call", "exons", "exon_support", "note"]
UNINFORMATIVE_COLUMNS = ["sample", "region", "chrom", "n_bins", "frac_bins_covered",
                         "median_depth", "autosomal_median_depth", "reason"]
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
        (".gene_cnv_segments.tsv", SEGMENT_COLUMNS, segment_rows, "note_segments"),
    ]
    if uninformative:
        plan.append((".gene_cnv_uninformative.tsv", UNINFORMATIVE_COLUMNS, uninformative,
                     "note_uninformative"))
    for suffix, columns, rows, note in plan:
        cnt.write_table(f"{prefix}{suffix}", columns + REFERENCE_COLUMNS,
                        filled(rows, columns, reference),
                        notes=head_notes(rules, reference, note, facts))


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
               reference_values: dict, mates: list, mate_medians: list) -> int:
    """The per-bin table. by_region: region -> [(chrom, start, log2 own, log2
    reference-adjusted)], as the step holds it; depths and reference_values are
    keyed by (chrom, start); mates are the run-mates' depths in the same keys,
    in an order that the caller has made independent of any sample name."""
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
                cells = [name, chrom, int(start), int(start) + binsize, f"{depth:.2f}",
                         "yes" if depth >= autosomal_median * covered_fraction else "no",
                         cnt.fmt(depth / autosomal_median), cnt.fmt(own),
                         cnt.fmt(ref_value) if used else "not available",
                         "yes" if used else "no", cnt.fmt(adjusted)]
                for mate, median in zip(mates, mate_medians):
                    value = mate.get(key)
                    cells.append(cnt.fmt(value / median)
                                 if value is not None and median > 0 else "not assessed")
                yield cells + tail

    n = sum(len(v) for v in by_region.values())
    write_gz_table(path, columns, rows(), notes=head_notes(rules, reference, "note_bins", facts))
    return n
