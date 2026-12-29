#!/usr/bin/env python3
"""
test_panel_consistency.py

Tests bin/check_panel_consistency.py, the first gate of a run.

No patient data and no real gene: a made-up panel of four entries on two
contigs, with its two T2T BEDs, its hg38 BED, its per-gene BEDs and small
fusion tables. The untouched fixture has no finding. Each case then breaks
one thing and expects the one finding that names it.

Cases
-----
Files
  1. untouched fixture                               no finding, exit 0
  2. NC_ BED with a changed label                    chr_nc_differ
  3. NC_ BED shifted, same base count                chr_nc_differ
  4. entry on hg38 only / on T2T only                not_sequenced /
                                                     not_analysed
  5. a contig covered on one reference only          coverage_drift
  6. missing BED, empty BED                          exit 1 even without
                                                     --strict; not acceptable
Per-gene BED
  7. a name on two features                          gene_model_duplicate
  8. a feature outside every interval                gene_outside_interval
  9. a feature in an interval that does not name it  gene_not_named_by_interval
 10. a label constituent with no feature             label_constituent_unknown
 11. the same four on the hg38 pair                  items prefixed hg38:
Fusion tables
 12. partner_b off panel, no band                    dictionary_not_callable
     partner_b off panel, with band                  no finding
     partner_a off panel, with band                  dictionary_not_callable
 13. both partners in one interval, no min_span_bp   dictionary_no_min_span
 14. a pair listed twice, once reversed              dictionary_duplicate_pair
     a row with an empty name                        dictionary_no_name
 15. anchor listed twice; anchor off panel           anchor_duplicate,
                                                     anchor_off_panel
 16. lesion target not on the panel                  lesion_gene_unknown
 17. disease scope: a faulty AML row                 found under AML and ANY,
                                                     not under ALL
Exceptions and exit status
 18. an accepted finding                             exit 0 under --strict,
                                                     reason printed
 19. an exception that matches nothing               exception_unused
 20. an exception without a reason                   error
 21. an exception for another panel                  ignored
 22. without --strict                                findings, exit 0
 23. --out                                           one row per finding
Legacy form
 24. --panel X --assets DIR --dictionary             files found by name
Names against positions (--cytobands)
 25. every name fits where its partners lie          no finding; one band,
                                                     two bands
 26. a name on the wrong chromosome or arm           dictionary_name_position
 27. one alternative of a '/' name does not fit      dictionary_name_position
 28. an off-panel partner_b, placed by its band      dictionary_name_position
 29. a name that states no chromosome                no finding, counted
 30. without --cytobands                             not checked, and said so
 31. chromosomes of a name out of ISCN order         dictionary_name_order,
                                                     with and without
                                                     --cytobands
Anchor windows (--anchor-windows)
 32. every anchor of the class has a fitting window  no finding, rows counted
 33. a window that leaves the merged interval        anchor_window_off_panel
 34. an anchor of the class without a row            anchor_window_missing
 35. a row for something that is no anchor           anchor_window_unknown
 36. gene coordinates not those of the gene BED      anchor_window_gene
 37. class not that of the anchor table              anchor_window_class
 38. a row for an anchor of another class            no finding

Usage
-----
    python3 tests/test_panel_consistency.py
Exit status 0 when every check passes, 1 otherwise.
"""

from __future__ import annotations

import csv
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "bin" / "check_panel_consistency.py"

FAILURES = []
PASSES = 0

# The made-up panel. Labels follow the two conventions the checker must
# read: a comma-joined merged interval and a *_LOCUS entry.
MERGED_T2T = [("chr1", 1000, 5000, "GENEA"),
              ("chr1", 10000, 30000, "GENEB,GENEC"),
              ("chr2", 1000, 9000, "LOC_LOCUS")]
GENES_T2T = [("chr1", 2000, 4000, "GENEA"),
             ("chr1", 12000, 15000, "GENEB"),
             ("chr1", 20000, 25000, "GENEC"),
             ("chr2", 2000, 8000, "LOC_LOCUS")]
MERGED_HG38 = [("chr1", 1100, 5100, "GENEA"),
               ("chr1", 10100, 30100, "GENEB,GENEC"),
               ("chr2", 1100, 9100, "LOC_LOCUS")]
GENES_HG38 = [("chr1", 2100, 4100, "GENEA"),
              ("chr1", 12100, 15100, "GENEB"),
              ("chr1", 20100, 25100, "GENEC"),
              ("chr2", 2100, 8100, "LOC_LOCUS")]
NC = {"chr1": "NC_000001.1", "chr2": "NC_000002.1", "chr3": "NC_000003.1"}

DICT_HEADER = ["partner_a", "partner_b", "name", "disease", "tier",
               "frequency", "entity", "partner_b_band", "references", "notes",
               "min_span_bp"]
DICTIONARY = [
    {"partner_a": "GENEA", "partner_b": "GENEB", "disease": "BOTH",
     "tier": "defining"},
    {"partner_a": "GENEB", "partner_b": "GENEC", "disease": "ALL",
     "tier": "risk", "min_span_bp": "1000"},
    {"partner_a": "LOC_locus", "partner_b": "OFFGENE", "disease": "ALL",
     "tier": "defining", "partner_b_band": "9q34"},
]
ANCHORS = [{"anchor": "GENEA", "anchor_class": "x", "disease": "BOTH",
            "partner_policy": "any", "notes": ""},
           {"anchor": "LOC_locus", "anchor_class": "x", "disease": "ALL",
            "partner_policy": "any", "notes": ""}]
LESIONS = [{"gene": "GENEC", "disease": "ALL", "reference": "t2t",
            "mode": "deletion"}]

# Arms for the made-up panel: GENEA on 1p, GENEB and GENEC on 1q, LOC_LOCUS
# on 2p. OFFGENE is off the panel and placed by its band, 9q34.
CYTOBANDS = [("chr1", 0, 8000, "p11"), ("chr1", 8000, 40000, "q11"),
             ("chr2", 0, 10000, "p11"), ("chr2", 10000, 20000, "q11")]
FITTING = ["inv(1)(p11q11)", "del(1)(q11q11)", "t(2;9)(p11;q34)"]


def check(name, condition, detail=""):
    global PASSES
    if condition:
        PASSES += 1
        print(f"  ok    {name}")
    else:
        FAILURES.append(name)
        print(f"  FAIL  {name}" + (f"\n        {detail}" if detail else ""))


def write_bed(path, rows, rename=None):
    with open(path, "w") as fh:
        for c, s, e, n in rows:
            fh.write(f"{(rename or {}).get(c, c)}\t{s}\t{e}\t{n}\n")


def named(rows):
    """Made-up dictionary rows get a name unless a case sets one itself."""
    return [r if "name" in r else dict(r, name="t(1;2)(made;up)") for r in rows]


def write_table(path, header, rows, comment=""):
    with open(path, "w") as fh:
        fh.write(comment)
        fh.write("\t".join(header) + "\n")
        for r in rows:
            fh.write("\t".join(str(r.get(h, "")) for h in header) + "\n")


class Fixture:
    """One directory holding one variant of the made-up panel."""

    def __init__(self, root, tag, **over):
        self.dir = root / tag
        self.dir.mkdir()
        self.merged = over.get("merged", MERGED_T2T)
        self.nc = over.get("nc", self.merged)
        self.genes = over.get("genes", GENES_T2T)
        self.merged_h = over.get("merged_h", MERGED_HG38)
        self.genes_h = over.get("genes_h", GENES_HG38)
        d = self.dir
        write_bed(d / "t2t_chr.bed", self.merged)
        write_bed(d / "t2t_nc.bed", self.nc, rename=NC)
        write_bed(d / "hg38.bed", self.merged_h)
        write_bed(d / "genes_t2t.bed", self.genes)
        write_bed(d / "genes_hg38.bed", self.genes_h)
        with open(d / "cytobands.bed", "w") as fh:
            for c, s, e, band in CYTOBANDS:
                fh.write(f"{c}\t{s}\t{e}\t{band}\tgneg\n")
        write_table(d / "dictionary.tsv", DICT_HEADER,
                    named(over.get("dictionary", DICTIONARY)))
        write_table(d / "anchors.tsv",
                    ["anchor", "anchor_class", "disease", "partner_policy",
                     "notes"],
                    over.get("anchors", ANCHORS), comment="# made up\n")
        write_table(d / "lesions.tsv",
                    ["gene", "disease", "reference", "mode"],
                    over.get("lesions", LESIONS), comment="# made up\n")

    def run(self, *extra, scope="ANY", strict=True, panel="TOY",
            exceptions=None, out=True, tables=True, cyto=False):
        d = self.dir
        cmd = [sys.executable, str(SCRIPT), "--panel", panel,
               "--t2t-chr", str(d / "t2t_chr.bed"),
               "--t2t-nc", str(d / "t2t_nc.bed"),
               "--hg38", str(d / "hg38.bed"),
               "--gene-model", str(d / "genes_t2t.bed"),
               "--hg38-gene-model", str(d / "genes_hg38.bed")]
        if tables:
            cmd += ["--disease-scope", scope,
                    "--dictionary-table", str(d / "dictionary.tsv"),
                    "--anchors", str(d / "anchors.tsv"),
                    "--lesion-targets", str(d / "lesions.tsv")]
            if cyto:
                cmd += ["--cytobands", str(d / "cytobands.bed")]
        if strict:
            cmd.append("--strict")
        if exceptions is not None:
            path = d / "exceptions.tsv"
            write_table(path, ["panel", "check", "item", "reason"],
                        exceptions, comment="# made up\n")
            cmd += ["--exceptions", str(path)]
        report = d / "report.tsv"
        if out:
            cmd += ["--out", str(report)]
        cmd += list(extra)
        p = subprocess.run(cmd, capture_output=True, text=True)
        rows = []
        if out and report.exists():
            with open(report) as fh:
                rows = list(csv.DictReader(fh, delimiter="\t"))
            report.unlink()
        return p, rows


def findings(rows, status="open"):
    return sorted((r["check"], r["item"]) for r in rows
                  if r["status"] == status)


def expect(root, tag, wanted, **over):
    """A variant of the fixture must raise exactly `wanted`, and exit 1."""
    run_args = {k: over.pop(k) for k in ("scope", "cyto") if k in over}
    p, rows = Fixture(root, tag, **over).run(**run_args)
    got = findings(rows)
    check(f"{tag}: {', '.join(c for c, _ in wanted) or 'no finding'}",
          got == sorted(wanted) and p.returncode == (1 if wanted else 0),
          f"exit {p.returncode}; got {got}")


def main() -> int:
    root = Path(tempfile.mkdtemp(prefix="panel_consistency_"))

    print("Files")
    p, rows = Fixture(root, "untouched").run()
    check("untouched fixture: no finding, exit 0",
          p.returncode == 0 and rows == []
          and "All descriptions of this panel agree." in p.stdout,
          p.stdout[-400:] + p.stderr[-400:])

    nc = [MERGED_T2T[0], ("chr1", 10000, 30000, "GENEB,OTHER"), MERGED_T2T[2]]
    expect(root, "nc_label", [("chr_nc_differ", "t2t_nc.bed")], nc=nc)
    nc = [MERGED_T2T[0], ("chr1", 10500, 30500, "GENEB,GENEC"), MERGED_T2T[2]]
    expect(root, "nc_shift", [("chr_nc_differ", "t2t_nc.bed")], nc=nc)

    expect(root, "hg38_only",
           [("not_sequenced", "LOC_LOCUS"), ("coverage_drift", "chr2"),
            ("dictionary_not_callable", "LOC_locus::OFFGENE (ALL)"),
            ("anchor_off_panel", "LOC_locus")],
           merged=MERGED_T2T[:2], genes=GENES_T2T[:3])
    expect(root, "t2t_only",
           [("not_analysed", "LOC_LOCUS"), ("coverage_drift", "chr2")],
           merged_h=MERGED_HG38[:2], genes_h=GENES_HG38[:3])

    f = Fixture(root, "missing")
    (f.dir / "hg38.bed").unlink()
    p, rows = f.run(strict=False, exceptions=[
        {"panel": "TOY", "check": "bed_missing", "item": "hg38.bed",
         "reason": "an attempt to accept it"}])
    check("missing BED: exit 1 without --strict, and it cannot be accepted",
          p.returncode == 1 and ("bed_missing", "hg38.bed") in findings(rows),
          f"exit {p.returncode}; {findings(rows)}")
    f = Fixture(root, "empty")
    (f.dir / "t2t_chr.bed").write_text("")
    p, rows = f.run(strict=False)
    check("empty BED: exit 1 without --strict",
          p.returncode == 1 and ("bed_empty", "t2t_chr.bed") in findings(rows),
          f"exit {p.returncode}; {findings(rows)}")

    print("Per-gene BED")
    expect(root, "gene_dup", [("gene_model_duplicate", "GENEA")],
           genes=GENES_T2T + [("chr1", 2500, 3500, "GENEA")])
    expect(root, "gene_outside", [("gene_outside_interval", "GENEA")],
           genes=[("chr1", 4000, 6000, "GENEA")] + GENES_T2T[1:])
    expect(root, "gene_unnamed",
           [("gene_not_named_by_interval", "GENEA"),
            ("gene_not_named_by_interval", "GENEB")],
           genes=[("chr1", 12000, 13000, "GENEA"),
                  ("chr1", 2000, 4000, "GENEB")] + GENES_T2T[2:])
    merged = [MERGED_T2T[0], ("chr1", 10000, 30000, "GENEB,GENEC,GENEX"),
              MERGED_T2T[2]]
    expect(root, "constituent",
           [("label_constituent_unknown", "GENEX")], merged=merged)
    expect(root, "hg38_gene_dup",
           [("gene_model_duplicate", "hg38:GENEA")],
           genes_h=GENES_HG38 + [("chr1", 2600, 3600, "GENEA")])

    print("Fusion tables")
    off = {"partner_a": "GENEA", "partner_b": "NOWHERE", "disease": "ALL"}
    expect(root, "dict_off_b",
           [("dictionary_not_callable", "GENEA::NOWHERE (ALL)")],
           dictionary=DICTIONARY + [off])
    expect(root, "dict_off_b_band", [],
           dictionary=DICTIONARY + [dict(off, partner_b_band="1p36")])
    expect(root, "dict_off_a_band",
           [("dictionary_not_callable", "NOWHERE::GENEA (ALL)")],
           dictionary=DICTIONARY + [
               {"partner_a": "NOWHERE", "partner_b": "GENEA",
                "disease": "ALL", "partner_b_band": "1p36"}])
    expect(root, "dict_no_span",
           [("dictionary_no_min_span", "GENEB::GENEC (ALL)")],
           dictionary=[DICTIONARY[0],
                       dict(DICTIONARY[1], min_span_bp=""), DICTIONARY[2]])
    expect(root, "dict_dup",
           [("dictionary_duplicate_pair", "GENEA::GENEB")],
           dictionary=DICTIONARY + [
               {"partner_a": "GENEB", "partner_b": "GENEA",
                "disease": "ALL", "tier": "risk"}])
    expect(root, "dict_no_name",
           [("dictionary_no_name", "GENEA::GENEB (BOTH)")],
           dictionary=[dict(DICTIONARY[0], name=" ")] + DICTIONARY[1:])
    expect(root, "anchors",
           [("anchor_duplicate", "GENEA"), ("anchor_off_panel", "NOWHERE")],
           anchors=ANCHORS + [
               {"anchor": "GENEA", "disease": "ALL"},
               {"anchor": "NOWHERE", "disease": "BOTH"}])
    expect(root, "lesion", [("lesion_gene_unknown", "NOWHERE")],
           lesions=LESIONS + [{"gene": "NOWHERE", "disease": "ALL"}])

    aml_row = {"partner_a": "GENEA", "partner_b": "NOWHERE", "disease": "AML"}
    bad = [("dictionary_not_callable", "GENEA::NOWHERE (AML)")]
    expect(root, "scope_any", bad, dictionary=DICTIONARY + [aml_row],
           scope="ANY")
    expect(root, "scope_aml", bad, dictionary=DICTIONARY + [aml_row],
           scope="AML")
    expect(root, "scope_all", [], dictionary=DICTIONARY + [aml_row],
           scope="ALL")

    print("Exceptions and exit status")
    f = Fixture(root, "accepted", dictionary=DICTIONARY + [off])
    accept = {"panel": "TOY", "check": "dictionary_not_callable",
              "item": "GENEA::NOWHERE (ALL)", "reason": "made-up reason 17"}
    p, rows = f.run(exceptions=[accept])
    check("an accepted finding passes --strict",
          p.returncode == 0 and findings(rows) == []
          and findings(rows, "accepted")
          == [("dictionary_not_callable", "GENEA::NOWHERE (ALL)")],
          f"exit {p.returncode}; {rows}")
    check("its reason is printed and written",
          "made-up reason 17" in p.stdout
          and rows and rows[0]["reason"] == "made-up reason 17")

    p, rows = Fixture(root, "unused").run(exceptions=[accept])
    check("an exception that matches nothing is a finding",
          p.returncode == 1 and findings(rows) == [
              ("exception_unused",
               "dictionary_not_callable: GENEA::NOWHERE (ALL)")],
          f"exit {p.returncode}; {findings(rows)}")

    p, rows = f.run(exceptions=[dict(accept, reason="")])
    check("an exception without a reason is refused",
          p.returncode != 0 and "gives no reason" in p.stderr, p.stderr)

    p, rows = f.run(exceptions=[dict(accept, panel="OTHER")])
    check("an exception for another panel excuses nothing here",
          p.returncode == 1 and findings(rows)
          == [("dictionary_not_callable", "GENEA::NOWHERE (ALL)")],
          f"exit {p.returncode}; {findings(rows)}")

    p, rows = f.run(strict=False)
    check("without --strict: finding reported, exit 0",
          p.returncode == 0 and len(findings(rows)) == 1
          and "FINDINGS (1)" in p.stdout)
    check("--out has one row per finding, with the documented columns",
          len(rows) == 1 and list(rows[0]) == ["panel", "check", "item",
                                               "status", "detail", "reason"])

    p, _ = f.run("--disease-scope", "ANY", tables=False, out=False)
    p2 = subprocess.run(
        [sys.executable, str(SCRIPT), "--panel", "TOY",
         "--t2t-chr", str(f.dir / "t2t_chr.bed"),
         "--t2t-nc", str(f.dir / "t2t_nc.bed"),
         "--hg38", str(f.dir / "hg38.bed"),
         "--dictionary-table", str(f.dir / "dictionary.tsv")],
        capture_output=True, text=True)
    check("a fusion table without a disease scope is refused for a panel "
          "not named AML or ALL",
          p.returncode == 0 and p2.returncode != 0
          and "--disease-scope is required" in p2.stderr, p2.stderr[-300:])

    print("Legacy form")
    legacy = root / "legacy_assets"
    legacy.mkdir()
    write_bed(legacy / "ALL_panel_t2t_chr.bed", MERGED_T2T)
    write_bed(legacy / "ALL_panel_t2t_NC.bed", MERGED_T2T, rename=NC)
    write_bed(legacy / "ALL_panel_hg38.bed", MERGED_HG38)
    write_table(legacy / "al_fusion_dictionary.tsv", DICT_HEADER,
                named(DICTIONARY + [off]))
    p = subprocess.run(
        [sys.executable, str(SCRIPT), "--panel", "ALL", "--assets",
         str(legacy), "--dictionary", "--strict"],
        capture_output=True, text=True)
    check("files found by the <PANEL>_panel_* naming, scope from the name",
          p.returncode == 1 and "GENEA::NOWHERE (ALL)" in p.stdout
          and "ALL panel (disease scope ALL)" in p.stdout,
          p.stdout[-500:] + p.stderr[-300:])
    p = subprocess.run(
        [sys.executable, str(SCRIPT), "--panel", "ALL", "--assets",
         str(legacy)], capture_output=True, text=True)
    check("and without --dictionary the tables are not read",
          p.returncode == 0
          and "All descriptions of this panel agree." in p.stdout,
          p.stdout[-300:])

    print("Names against positions")

    def with_names(*names):
        return [dict(row, name=name) for row, name in zip(DICTIONARY, names)]

    def wrong(tag, index, name):
        names = list(FITTING)
        names[index] = name
        row = DICTIONARY[index]
        expect(root, tag,
               [("dictionary_name_position",
                 f"{row['partner_a']}::{row['partner_b']} ({row['disease']})")],
               dictionary=with_names(*names), cyto=True)

    def right(tag, index, name):
        names = list(FITTING)
        names[index] = name
        expect(root, tag, [], dictionary=with_names(*names), cyto=True)

    f = Fixture(root, "name_fits", dictionary=with_names(*FITTING))
    p, rows = f.run(cyto=True)
    check("every name fits where its partners lie: no finding, and the "
          "report counts the rows checked",
          p.returncode == 0 and rows == []
          and "3 of 3 dictionary rows checked" in p.stdout,
          p.stdout[-400:] + p.stderr[-300:])
    right("name_one_band", 1, "del(1)(q11)")
    right("name_no_band", 0, "inv(1)")
    # The chromosomes the other way round still fit the positions, and are
    # refused for their order alone.
    row = DICTIONARY[2]
    item = f"{row['partner_a']}::{row['partner_b']} ({row['disease']})"
    names = list(FITTING)
    names[2] = "t(9;2)(q34;p11)"
    expect(root, "name_reversed", [("dictionary_name_order", item)],
           dictionary=with_names(*names), cyto=True)
    expect(root, "name_reversed_no_cytobands",
           [("dictionary_name_order", item)],
           dictionary=with_names(*names))
    sys.path.insert(0, str(SCRIPT.parent))
    import check_panel_consistency as cpc
    check("ISCN order: a sex chromosome first, X before Y, then the "
          "autosomes by number",
          all(cpc.iscn_order(c) for c in (["X", "11"], ["Y", "14"],
                                          ["X", "Y"], ["9", "22"],
                                          ["14", "14"], ["3"]))
          and not any(cpc.iscn_order(c) for c in (["11", "X"],
                                                  ["13", "6"],
                                                  ["Y", "X"],
                                                  ["22", "9"])))
    right("name_same_chromosome_t", 0, "t(1;1)(p11;q11)")
    wrong("name_chromosome", 0, "t(1;2)(p11;q11)")
    wrong("name_arm", 1, "del(1)(p11p11)")
    wrong("name_one_band_arm", 0, "del(1)(p11)")
    wrong("name_arms_swapped", 2, "t(2;9)(q11;q34)")
    wrong("name_alternative", 0, "inv(1)(p11q11)/t(1;3)")
    wrong("name_band_place", 2, "t(2;8)(p11;q34)")

    f = Fixture(root, "name_no_chromosome",
                dictionary=with_names("episomal amplification", *FITTING[1:]))
    p, rows = f.run(cyto=True)
    check("a name that states no chromosome: no finding, counted",
          p.returncode == 0 and rows == []
          and "2 of 3 dictionary rows checked; 1 state no chromosome"
          in p.stdout, p.stdout[-400:])
    f = Fixture(root, "name_not_checked",
                dictionary=with_names("t(1;2)(p11;q11)", *FITTING[1:]))
    p, rows = f.run()
    check("without --cytobands the names are not checked, and the report "
          "says so",
          p.returncode == 0 and rows == []
          and "names against positions: not checked" in p.stdout,
          p.stdout[-400:])

    print("Anchor windows")
    win_header = ["anchor", "anchor_class", "chrom", "gene_start", "gene_end",
                  "window_left_bp", "window_right_bp"]
    good = [{"anchor": "GENEA", "anchor_class": "x", "chrom": "chr1",
             "gene_start": 2000, "gene_end": 4000,
             "window_left_bp": 1000, "window_right_bp": 1000},
            {"anchor": "LOC_locus", "anchor_class": "x", "chrom": "chr2",
             "gene_start": 2000, "gene_end": 8000,
             "window_left_bp": 1000, "window_right_bp": 500}]

    def windows(tag, rows, wanted, classes="x", counted=None):
        f = Fixture(root, tag)
        write_table(f.dir / "windows.tsv", win_header, rows,
                    comment="# made up\n")
        p, out = f.run("--anchor-windows", str(f.dir / "windows.tsv"),
                       "--window-classes", classes)
        got = findings(out)
        ok = got == sorted(wanted) and p.returncode == (1 if wanted else 0)
        if counted is not None:
            ok = ok and f"anchor windows: {counted} rows checked" in p.stdout
        check(f"{tag}: {', '.join(c for c, _ in wanted) or 'no finding'}",
              ok, f"exit {p.returncode}; got {got}; {p.stdout[-200:]}")

    windows("windows_fit", good, [], counted=2)
    windows("windows_too_wide",
            [dict(good[0], window_left_bp=1001), good[1]],
            [("anchor_window_off_panel", "GENEA")])
    windows("windows_row_missing", good[:1],
            [("anchor_window_missing", "LOC_locus")])
    windows("windows_no_anchor", good + [dict(good[0], anchor="NOPE")],
            [("anchor_window_unknown", "NOPE")])
    windows("windows_gene_moved", [dict(good[0], gene_start=2001), good[1]],
            [("anchor_window_gene", "GENEA")])
    windows("windows_class", [dict(good[0], anchor_class="y"), good[1]],
            [("anchor_window_class", "GENEA")])
    windows("windows_other_class", good[:1], [], classes="y", counted=1)

    print(f"\n{PASSES} passed, {len(FAILURES)} failed")
    for f_ in FAILURES:
        print(f"  FAILED: {f_}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
