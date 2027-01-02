#!/usr/bin/env python3
"""
test_one_allele.py

bin/one_allele.py on made-up sites and reads: the counting, the stretches with what they are called, the words on the second allele, the
genes and variants beside them, the table of the normals, and that the step is wired in and read by nothing but the report.
Also bin/derive_workbook_genes.py on a made-up workbook. No patient and no real gene.
"""
import json
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "bin"))
import one_allele as oa                                      # noqa: E402
from copy_number_tables import Rules, read_table, write_table  # noqa: E402

RULES = REPO / "assets" / "one_allele_rules.tsv"
failed = []


def check(name, ok, more=""):
    print(f"{'ok  ' if ok else 'FAIL'} {name}{'' if ok else ' ' + str(more)[:600]}")
    if not ok:
        failed.append(name)


def made_sites(rng, lengths):
    out = {}
    for chrom, length in lengths.items():
        pos = np.sort(rng.choice(length, length // 600, replace=False))
        out |= {f"{chrom}.pos": pos.astype(np.int32), f"{chrom}.ref": np.full(len(pos), ord("A"), np.uint8), f"{chrom}.alt": np.full(len(pos), ord("G"), np.uint8),
                f"{chrom}.af200": rng.integers(20, 181, len(pos)).astype(np.uint8), f"{chrom}.length": np.array(length)}
    return out


def made_counts(rng, sites, changes, depth=6):
    """Counts of a sample; changes: {chromosome: [(start, end, copies of one parent, copies of the other, share of the cells)]}"""
    out = {}
    for chrom in oa.chromosomes(sites):
        pos, f = sites[chrom + ".pos"], sites[chrom + ".af200"] / 200
        one, two = rng.random(len(pos)) < f, rng.random(len(pos)) < f
        a, b = np.ones(len(pos)), np.ones(len(pos))
        for start, end, m, n, cells in changes.get(chrom, []):
            inside = (pos >= start) & (pos < end)
            a[inside], b[inside] = cells * m + 1 - cells, cells * n + 1 - cells
        reads = [rng.poisson(depth / 2 * x) for x in (a, b)]
        other = sum(rng.binomial(r, np.where(has, 0.997, 0.003)) for r, has in zip(reads, (one, two)))
        out[chrom] = ((reads[0] + reads[1] - other).astype(np.uint16), other.astype(np.uint16))
    return out


def save(path, counts):
    np.savez_compressed(path, **{f"{c}.{k}": v for c, pair in counts.items() for k, v in zip("ra", pair)})


def test_stretches(tmp):
    rng, M = np.random.default_rng(7), 1_000_000
    sites = made_sites(rng, {"chr1": 60 * M, "chr2": 60 * M, "chrX": 20 * M})
    np.savez_compressed(tmp / "sites.npz", **sites)
    changes = {"chr1": [(10 * M, 20 * M, 2, 0, 0.8), (30 * M, 40 * M, 1, 0, 0.8), (46 * M, 49.5 * M, 2, 0, 1.0)],
               "chr2": [(5 * M, 15 * M, 2, 1, 0.8), (22 * M, 25.5 * M, 2, 0, 1.0), (40 * M, 50 * M, 2, 0, 0.3)]}
    counts = made_counts(rng, sites, changes)
    save(tmp / "counts.npz", counts)
    bins = []
    for chrom in ("chr1", "chr2", "chrX"):
        for s in range(0, int(sites[chrom + ".length"]), 100_000):
            amount = 2.0 + sum(cells * (m + n - 2) for a, b, m, n, cells in changes.get(chrom, []) if a <= s < b)
            bins.append(dict(chrom=chrom, start=s, end=s + 100_000, used="yes", log2_ratio=f"{np.log2(amount / 2):.4f}"))
    write_table(tmp / "fine.tsv", list(bins[0]), bins)
    (tmp / "bins.json").write_text(json.dumps({"x_normal_copies": 1}))
    (tmp / "karyotype.json").write_text(json.dumps({"abnormalities": [{"label": "del(1p:30-40 Mb)", "chrom": "chr1", "start": 30 * M, "end": 40 * M}]}))
    write_table(tmp / "selected.tsv", ["hypothesis", "purity", "ploidy"], [dict(hypothesis=1, purity="0.80", ploidy="2.00")])
    (tmp / "genes.bed").write_text("chr1\t12000000\t12100000\tMADEUP1\nchr1\t13000000\t13100000\tMADEUP2\nchr1\t47000000\t47100000\tMADEUP3\nchr2\t23000000\t23100000\tMADEUP4\n")
    marked = ["symbol", "hg38_chrom", "hg38_gene_start", "hg38_gene_end"]
    write_table(tmp / "marked.tsv", marked, [dict(zip(marked, x)) for x in (("MADEUP1", "chr1", 12000000, 12100000), ("MADEUP3", "chr1", 47000000, 47100000))])
    columns = ["Chr", "Start", "Ref", "Alt", "Gene", "VV_HGVSp", "VV_HGVSc", "VAF_pct", "on_panel", "Consequence"]
    write_table(tmp / "variants.tsv", columns, [dict(zip(columns, x)) for x in (
        ("chr1", 12050000, "A", "G", "MADEUP1", "MADEUP_P.1:p.(Ala1Val)", ".", "90", "yes", "missense_variant"), ("chr1", 12060000, "A", "G", "MADEUP1", ".", ".", "88", "yes", "synonymous_variant"),
        ("chr1", 13050000, "A", "T", "MADEUP2", ".", ".", "45", "yes", "missense_variant"), ("chr1", 47050000, "A", "T", "MADEUP3", ".", ".", "45", "no", "missense_variant"))])
    base = [sys.executable, str(REPO / "bin" / "one_allele.py")]
    shared = ["--sites", str(tmp / "sites.npz"), "--rules", str(RULES)]
    save(tmp / "counts2.npz", made_counts(rng, sites, {"chr1": [(8 * M, 21 * M, 2, 0, 1.0)]}))
    save(tmp / "counts3.npz", made_counts(rng, sites, {}))
    got = subprocess.run(base + ["normals", "--counts", *(str(tmp / f"counts{n}.npz") for n in ("", 2, 3)), *shared, "--out", str(tmp / "normals.tsv")], capture_output=True, text=True)
    normals = read_table(tmp / "normals.tsv")
    check("1 the table of the normals names each of them, also one without a stretch", {r["normal"] for r in normals} == {"normal_1", "normal_2", "normal_3"}
          and [r["chrom"] for r in normals if r["normal"] == "normal_3"] == ["."], got.stderr)
    read = base + ["read", "--counts", str(tmp / "counts.npz"), *shared, "--fine-bins", str(tmp / "fine.tsv"), "--bins-record", str(tmp / "bins.json"), "--selected", str(tmp / "selected.tsv"),
                   "--karyotype", str(tmp / "karyotype.json"), "--genes", str(tmp / "genes.bed"), "--json", str(tmp / "r.json")]
    got = subprocess.run(read + ["--marked-genes", str(tmp / "marked.tsv"), "--variants", str(tmp / "variants.tsv"), "--normals", str(tmp / "normals.tsv"), "--out", str(tmp / "r.tsv")], capture_output=True, text=True)
    rows = read_table(tmp / "r.tsv") if got.returncode == 0 else []
    record = json.loads((tmp / "r.json").read_text()) if rows else {}
    near = [(r["chrom"], round(int(r["start"]) / M), round(int(r["end"]) / M + 0.01)) for r in rows]
    check("2 three stretches and the one in a third of the cells; the short one only at a marked gene; no gain", near == [("chr1", 10, 20), ("chr1", 30, 40), ("chr1", 46, 50), ("chr2", 40, 50)]
          and record["left_out"]["gain"] == 1 and record["left_out"]["short"] >= 1, (near, record, got.stderr))
    if len(rows) != 4:
        return
    first, loss, short, part = rows
    rules = Rules(RULES)
    check("3 a loss is told from one copy replaced by the other", [r["kind"] for r in rows] == [rules.s("words_kind_replaced"), rules.s("words_kind_loss"), *[rules.s("words_kind_replaced")] * 2]
          and [r["copies"] for r in rows] == ["2", "1", "2", "2"], [r["kind"] for r in rows])
    check("4 the share of the cells", abs(float(first["cells"]) - 0.8) < 0.04 and abs(float(loss["cells"]) - 0.8) < 0.04 and float(short["cells"]) > 0.97 and abs(float(part["cells"]) - 0.3) < 0.06, [r["cells"] for r in rows])
    check("5 the loss has the name of the chosen hypothesis", [r["named_as"] for r in rows] == ["none", "del(1p:30-40 Mb)", "none", "none"])
    check("6 the rest of the second allele: as expected, missing, more", "as the normal cells would leave it (10 in 100)" in first["second_allele"] and short["second_allele"].startswith("none is seen")
          and "in a part of the tumour cells" in part["second_allele"] and {first["statement"], short["statement"], part["statement"]} == {"none"}, [r["second_allele"] for r in rows])
    check("7 genes, the marked ones, and the variants without the synonymous and those off the panel", first["genes"] == "MADEUP1, MADEUP2" and first["marked_genes"] == "MADEUP1"
          and first["variants"] == "MADEUP1 p.(Ala1Val), 90 %; MADEUP2 A>T, 45 %" and short["variants"] == "none", first["variants"])
    check("8 only a marked gene with a variant of its own goes to the first page", [r["marked_with_variant"] for r in rows] == ["yes", "no", "no", "no"])
    check("9 a normal is not compared with itself", first["normals_with_stretch"] == "1 of 2" and part["normals_with_stretch"] == "0 of 2", first["normals_with_stretch"])
    write_table(tmp / "selected.tsv", ["hypothesis", "purity", "ploidy"], [dict(hypothesis=1, purity="not assessed", ploidy="2.00")])
    got = subprocess.run(read + ["--out", str(tmp / "r2.tsv")], capture_output=True, text=True)
    bare = read_table(tmp / "r2.tsv")
    check("10 without the share of tumour cells, marked genes, variants and normals it says so", got.returncode == 0 and len(bare) >= 3 and all(r["statement"] == rules.s("words_cannot_tell")
          and {r["marked_genes"], r["variants"], r["normals_with_stretch"], r["marked_with_variant"], r["tumour_cells_of_sample"]} == {"not assessed"} for r in bare), got.stderr)
    check("11 X of a sample with one X is not read", not record["x_read"] and not any(r["chrom"] == "chrX" for r in rows + bare))


def test_words():
    rules = Rules(RULES)
    words, settled = oa.second_allele("replaced", 0.0, 0.0, 0.005, 0.995, rules)
    check("12 a rest too small to be seen settles nothing", not settled and "errors of the reads" in words, words)
    words, settled = oa.second_allele("replaced", 0.03, 0.028, 0.032, 0.90, rules)
    check("13 less than expected but not missing settles nothing", not settled or "as the normal cells" in words, words)
    check("14 loss, replaced and gain by depth at one minor share", [oa.kind_of(0.25, c, rules) for c in (1.34, 2.0, 3.9)] == ["loss", "replaced", "gain"] and oa.kind_of(0.0, 4.0, rules) == "replaced")


def test_several():
    """Inherited stretches on many chromosomes: said in their rows, from three chromosomes on, and in no other row."""
    rules = Rules(RULES)

    def said(*rows):
        out = [{"chrom": c} for c, _m in rows]
        oa.say_several(out, [m for _c, m in rows], rules)
        return [r["several"] for r in out]
    words = rules.s("words_several").format(chroms="chr1, chr2, chr4")
    check("22 on three chromosomes, named: said in each of them, and not in one with a rest", said(("chr1", True), ("chr2", True), ("chr3", False), ("chr4", True)) == [words, words, "none", words])
    check("22 three stretches on two chromosomes are not several", said(("chr1", True), ("chr1", True), ("chr2", True)) == ["none"] * 3)
    check("22 nobody is spoken of", not any(w in words for w in ("parent", "mother", "father", "related")) and words.endswith("most likely inherited"), words)
    check("22 a share of tumour cells that is not known says nothing of a rest", not oa.rest_missing("replaced", 0.001, None, rules) and oa.rest_missing("replaced", 0.001, 0.8, rules))


def test_counting(tmp):
    try:
        import pysam
    except ImportError:
        print("skip 15 to 16: no pysam")
        return
    fasta = tmp / "r.fa"
    fasta.write_text(">chr1\n" + "A" * 2000 + "\n")
    pos = np.array([100, 150, 200, 300, 1990])
    sites = {"chr1.pos": pos.astype(np.int32), "chr1.ref": np.full(5, ord("A"), np.uint8), "chr1.alt": np.full(5, ord("G"), np.uint8), "chr1.af200": np.full(5, 100, np.uint8), "chr1.length": np.array(2000)}
    head = {"HD": {"VN": "1.6", "SO": "coordinate"}, "SQ": [{"SN": "chr1", "LN": 2000}]}
    with pysam.AlignmentFile(tmp / "a.bam", "wb", header=head) as out:
        def put(name, start, cigar, changed=(), flag=0, mapq=60, low=()):
            r = pysam.AlignedSegment(out.header)
            n = sum(k for op, k in cigar if op in (0, 1, 4))
            seq, qual = ["A"] * n, [30] * n
            for i, base in changed:
                seq[i] = base
            for i in low:
                qual[i] = 5
            r.query_name, r.flag, r.reference_id, r.reference_start, r.mapping_quality, r.cigartuples = name, flag, 0, start, mapq, cigar
            r.query_sequence, r.query_qualities = "".join(seq), pysam.qualitystring_to_array("".join(chr(q + 33) for q in qual))
            out.write(r)
        put("plain", 50, [(0, 300)], [(50, "G"), (100, "C")])                      # the other base at 100, a third base at 150, the base of GRCh38 at 200 and 300
        put("gap", 50, [(4, 10), (0, 100), (2, 20), (0, 200)], [(10 + 50, "G")])     # a deletion at 150: the site there is not counted; 200 and 300 behind it are
        put("low", 50, [(0, 100)], low=[50])
        put("second", 50, [(0, 300)], flag=256)
        put("far", 50, [(0, 300)], mapq=5)
    pysam.index(str(tmp / "a.bam"))
    rules = Rules(RULES)
    r, a = oa.count(tmp / "a.bam", sites, rules, 2)["chr1"]
    check("15 a read counts at the sites it reads, not beside a gap, not with a poor base", r.tolist() == [0, 0, 2, 2, 0] and a.tolist() == [2, 0, 0, 0, 0], (r.tolist(), a.tolist()))
    save(tmp / "c.npz", {"chr1": (r, a)})
    check("16 the checksum is of the counts, not of the file", oa.sha_of(oa.read_counts(tmp / "c.npz", sites)) == oa.sha_of({"chr1": (r, a)}) != oa.sha_of({"chr1": (a, r)}))


def test_workbook(tmp):
    cells = [["Gene", "Name in the BED files", "Purpose"], ["one", "MADEUP1", "Something else. Anchor for a made-up arm; more"], ["two", "MADEUP2", "Nothing"]]
    sheet = "".join(f'<row r="{i}">' + "".join(f'<c r="{"ABC"[j]}{i}" t="inlineStr"><is><t>{v}</t></is></c>' for j, v in enumerate(row)) + "</row>" for i, row in enumerate(cells, 1))
    main, rel = "http://schemas.openxmlformats.org/spreadsheetml/2006/main", "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    with zipfile.ZipFile(tmp / "b.xlsx", "w") as z:
        z.writestr("xl/workbook.xml", f'<workbook xmlns="{main}" xmlns:r="{rel}"><sheets><sheet name="Genes" sheetId="1" r:id="rId1"/></sheets></workbook>')
        z.writestr("xl/_rels/workbook.xml.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Target="worksheets/sheet1.xml"/></Relationships>')
        z.writestr("xl/worksheets/sheet1.xml", f'<worksheet xmlns="{main}"><sheetData>{sheet}</sheetData></worksheet>')
    (tmp / "g.bed").write_text("chr1\t5\t9\tMADEUP1\nchr1\t15\t19\tMADEUP2\n")
    call = [sys.executable, str(REPO / "bin" / "derive_workbook_genes.py"), "--workbook", str(tmp / "b.xlsx"), "--sheet", "Genes", "--name-column", "Name in the BED files", "--text-column", "Purpose",
            "--genes-bed", str(tmp / "g.bed"), "--out", str(tmp / "g.tsv"), "--text"]
    got = subprocess.run(call + ["Anchor for"], capture_output=True, text=True)
    check("17 the genes of a workbook by what it says of them", got.returncode == 0 and [list(r.values()) for r in read_table(tmp / "g.tsv")] == [["MADEUP1", "Anchor for a made-up arm", "chr1", "5", "9"]], got.stderr)
    check("18 a text no gene has stops it", subprocess.run(call + ["Not there"], capture_output=True).returncode != 0)


def test_wiring():
    flow = (REPO / "workflows" / "al_awgs.nf").read_text()
    step = (REPO / "modules" / "local" / "one_allele.nf").read_text()
    check("19 the report reads the table and no other step does", flow.count("ONE_ALLELE.out.") == 1 and "cn_one_allele           : one_allele_ran ? ONE_ALLELE.out.table" in flow)
    check("20 the sites are checked before they are read", step.count("check_resource_files.py --folder ${params.one_allele_refs}") == 2)
    config = (REPO / "conf" / "panels.config").read_text()
    check("21 the marked genes stand outside the blocks of the panels", config.index("one_allele_genes = [") < config.index("    panels {"))
    columns = [r["column"] for r in read_table(REPO / "assets" / "report_columns.tsv") if r["table"] == "one_allele"]
    check("22 every column has its meaning in the report", sorted(columns) == sorted(oa.COLUMNS), set(columns) ^ set(oa.COLUMNS))


if __name__ == "__main__":
    for test in (test_stretches, test_counting, test_workbook):
        with tempfile.TemporaryDirectory() as folder:
            test(Path(folder))
    test_words()
    test_several()
    test_wiring()
    print("all checks passed" if not failed else f"{len(failed)} FAILED")
    sys.exit(1 if failed else 0)
