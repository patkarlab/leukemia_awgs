#!/usr/bin/env python3
"""
test_copy_number_bins.py

bin/copy_number_bins.py and the rules table of the copy number steps.

  1. the rules table: every row has status and basis; every rule a script reads
     is a row; every row is read by a script; a row without basis stops the step
  2. bases of intervals per bin, overlapping intervals counted once
  3. reads are counted at their leftmost base; duplicate, secondary and
     supplementary reads are left out; reads of the Y window are counted
  4. normalisation removes the rise with GC and with the enriched bases; a
     single X of a male reads zero; bins of the exclusion list are left out
     before the fit
  5. sex: that of the table of SAMPLE_SEX where the step is given one, with
     the step's own reading from the reads on Y written beside it and
     compared, deciding nothing; without the table, the sample sheet where it
     gives a sex, otherwise the reads on Y. The source holds no bracket (the
     fit reads it from between brackets). Through the command: the notes of
     the bin table and the record; the table together with a sheet value,
     and a table that cannot be read, are refused
  6. candidate reference-artefact bins: low against their own arm in every
     sample of the run, equally low or not; one sample is not enough
"""
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import copy_number_sim as sim  # noqa: E402
import copy_number_bins as cnb  # noqa: E402
from copy_number_tables import read_table, write_table  # noqa: E402

REPO = sim.REPO
passed = failed = 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
    else:
        failed += 1
        print(f"FAIL  {name}  {detail}")


rules = sim.rules()
bins = sim.synthetic_bins()

# ---- 1. the rules table
rows = [ln.rstrip("\n").split("\t") for ln in open(sim.RULES) if ln.strip() and not ln.startswith("#")]
keys = [r[0] for r in rows[1:]]
check("every rule has a status and a basis", all(r[2] in ("provisional", "calibrated", "definition") and r[3].strip()
                                                  for r in rows[1:]))
check("a rule without a recorded basis says so in words",
      all(r[3].strip() != "" for r in rows[1:]) and any(r[3].startswith("No basis recorded") for r in rows[1:]))
scripts = sorted((REPO / "bin").glob("copy_number_*.py")) + sorted((REPO / "tools").glob("copy_number_*.py"))
text = "\n".join(p.read_text() for p in scripts)
read_keys = set(re.findall(r"rules\.(?:f|i|s|floats|has)\(\s*\"([A-Za-z0-9_.]+)\"", text))
prefixes = set(re.findall(r"rules\.(?:f|i|s|floats)\(f\"([A-Za-z0-9_.]+)\{", text))
check("every rule that a script reads is a row of the table", read_keys <= set(keys), str(sorted(read_keys - set(keys))))
unread = [k for k in keys if k not in read_keys and not any(k.startswith(p) for p in prefixes)]
check("every row of the table is read by a script", not unread, str(unread))
with tempfile.TemporaryDirectory() as tmp:
    bad = Path(tmp) / "rules.tsv"
    lines = open(sim.RULES).read().split("\n")
    i = next(n for n, ln in enumerate(lines) if ln.startswith("bin_size_bp\t"))
    cells = lines[i].split("\t")
    cells[3] = " "
    lines[i] = "\t".join(cells)
    bad.write_text("\n".join(lines))
    p = subprocess.run([sim.PYTHON, "-c", "import sys; sys.path.insert(0, sys.argv[1]); "
                        "from copy_number_tables import Rules; Rules(sys.argv[2])", str(REPO / "bin"), str(bad)],
                       capture_output=True, text=True)
    check("a rule without basis stops the step", p.returncode != 0 and "has no basis" in p.stderr, p.stderr[-200:])

# ---- 2. bases per bin
small = {"chrom": np.array(["chr1"] * 3, dtype=object), "start": np.array([0, 1_000_000, 2_000_000]),
         "end": np.array([1_000_000, 2_000_000, 3_000_000])}
got = cnb.bases_per_bin(small, [("chr1", 900_000, 1_100_000, "a"), ("chr1", 1_050_000, 1_200_000, "b"),
                                ("chr2", 0, 500, "c")])
check("intervals are split at bin edges and overlaps counted once", list(got) == [100_000, 200_000, 0], str(list(got)))

# ---- 3. counting
with tempfile.TemporaryDirectory() as tmp:
    import pysam

    header = {"HD": {"VN": "1.6", "SO": "coordinate"},
              "SQ": [{"SN": ch, "LN": mb * 1_000_000} for ch, (mb, _) in sim.SHAPE_MB.items()]
              + [{"SN": "chrY", "LN": 57_000_000}]}
    hdr = pysam.AlignmentHeader.from_dict(header)
    recs = []

    def add(tid, pos, flag=0, mapq=60):
        a = pysam.AlignedSegment(hdr)
        a.query_name = f"r{len(recs)}"
        a.flag, a.reference_id, a.reference_start, a.mapping_quality = flag, tid, pos, mapq
        a.query_sequence = "A" * 30
        a.cigartuples = [(0, 30)]
        a.query_qualities = pysam.qualitystring_to_array("5" * 30)
        recs.append((tid, pos, a))

    for k in range(5):
        add(0, 2_000_100 + k)                # five reads in the third bin of chr1
    add(0, 2_999_990)                        # starts in the third bin, ends in the fourth
    add(0, 2_500_000, flag=1024)             # duplicate
    add(0, 2_500_100, flag=256)              # secondary
    add(0, 2_500_200, flag=2048)             # supplementary
    add(0, 2_500_300, mapq=0)                # counted for depth, not for the sex reading
    for k in range(7):
        add(23, 15_000_000 + k)              # Y window
    add(23, 1_000_000)                       # Y outside the window
    recs.sort(key=lambda r: (r[0], r[1]))
    bam = Path(tmp) / "t.bam"
    with pysam.AlignmentFile(str(bam), "wb", header=hdr) as out:
        for _, _, a in recs:
            out.write(a)
    pysam.index(str(bam))
    c = cnb.count_reads(bam, bins, rules, threads=2)
    third = int(np.where((bins["chrom"] == "chr1") & (bins["start"] == 2_000_000))[0][0])
    check("reads counted at their leftmost base; duplicate, secondary, supplementary left out",
          c["counts"][third] == 7 and c["counts"].sum() == 7, f"{c['counts'][third]} of {c['counts'].sum()}")
    check("reads of the Y window", c["y_window_reads"] == 7 and c["y_contig_found"], str(c["y_window_reads"]))
    check("reads for the sex reading are those at or above its mapping quality", c["autosomal_reads_for_sex"] == 6,
          str(c["autosomal_reads_for_sex"]))

# ---- 4. normalisation
n = len(bins["chrom"])
rng = np.random.default_rng(3)
panel_bp = np.where(rng.random(n) < 0.15, rng.integers(20_000, 900_000, n), 0)
cn = sim.copies(bins, True, {})
counts = sim.simulate_counts(bins, cn, True, 0.5, 21, 320.0, panel_bp=panel_bp, gc_slope=2.0)
excluded = np.zeros(n, dtype=bool)
excluded[10:14] = True
norm = cnb.normalise_bins(bins, counts, panel_bp, excluded, 1, rules)
auto = norm["valid"] & (bins["chrom"] != "chrX")
ratio = norm["log2_ratio"]
off = auto & (panel_bp == 0)
check("normalised", norm["status"] == "ok")
check("the rise with GC is in the counts", np.corrcoef(bins["gc"][off], np.log2(counts[off]))[0, 1] > 0.5,
      str(np.corrcoef(bins["gc"][off], np.log2(counts[off]))[0, 1]))
check("and gone from the ratio", abs(np.corrcoef(bins["gc"][auto], ratio[auto])[0, 1]) < 0.08,
      str(np.corrcoef(bins["gc"][auto], ratio[auto])[0, 1]))
with_panel = auto & (panel_bp > 0)
check("bins with enriched bases read as the others",
      abs(float(np.median(ratio[with_panel]) - np.median(ratio[auto & (panel_bp == 0)]))) < 0.03,
      str(float(np.median(ratio[with_panel]) - np.median(ratio[auto & (panel_bp == 0)]))))
check("a flat genome is flat", float(np.std(ratio[auto])) < 0.12, str(float(np.std(ratio[auto]))))
x = norm["valid"] & (bins["chrom"] == "chrX")
check("the single X of a male reads zero", abs(float(np.median(ratio[x]))) < 0.05, str(float(np.median(ratio[x]))))
norm2 = cnb.normalise_bins(bins, counts, panel_bp, excluded, 2, rules)
check("read against two copies the same X reads one copy lost",
      abs(float(np.median(norm2["log2_ratio"][x])) + 1.0) < 0.05, str(float(np.median(norm2["log2_ratio"][x]))))
check("bins of the exclusion list are left out and say so",
      not norm["valid"][10:14].any() and set(norm["used"][10:14]) == {"exclusion list"})
check("centromere bins are left out", not norm["valid"][bins["is_centromere_or_gap"]].any())
few = cnb.normalise_bins(bins, np.where(np.arange(n) < 40, counts, 0.0), panel_bp, excluded, 1, rules)
check("too few usable bins is said, not fitted", few["status"] != "ok", few["status"])

# ---- 5. sex
male = cnb.infer_sex_from_y_reads(900, 200_000, 2800.0, rules)
female = cnb.infer_sex_from_y_reads(2, 200_000, 2800.0, rules)
between = cnb.infer_sex_from_y_reads(25, 200_000, 2800.0, rules)
few_reads = cnb.infer_sex_from_y_reads(900, 100, 2800.0, rules)
check("many reads on Y: male", male["sex_from_y"] == "male", str(male))
check("next to none: female", female["sex_from_y"] == "female", str(female))
check("between the limits: not determined", between["sex_from_y"] == "not determined", str(between))
check("too few reads: not determined", few_reads["sex_from_y"] == "not determined")
# without the table of SAMPLE_SEX (a run in which that step does not run)
check("no table: the sheet is followed where it gives a sex, and the reading from Y is compared with it",
      cnb.resolve_sex("F", male) == {"sex": "female", "sex_source": "sample sheet", "x_normal_copies": 2,
                                     "sex_from_y_against_sex": "disagrees"}
      and cnb.resolve_sex("M", male)["sex_from_y_against_sex"] == "agrees"
      and cnb.resolve_sex("M", between)["sex_from_y_against_sex"] == "does not decide")
own = cnb.resolve_sex("", male)
check("no table: otherwise the reads on Y, and the record says that this reading is the one followed",
      (own["sex"], own["sex_source"], own["x_normal_copies"], own["sex_from_y_against_sex"]) ==
      ("male", "reads on Y", 1, "is the sex followed"), str(own))
neither = cnb.resolve_sex("", between)
check("no table, neither: two copies of X are taken and the source says so",
      neither["x_normal_copies"] == 2 and "neither" in neither["sex_source"]
      and neither["sex_from_y_against_sex"].startswith("not compared"), str(neither))


# with the table
def said(sex, source="depth", on="test alignment"):
    return {"sex": sex, "sex_source": source, "measured_on": on}


check("table: its sex is followed whatever the reads on Y say",
      cnb.resolve_sex("", female, said("male")) == {
          "sex": "male", "sex_source": "SAMPLE_SEX: depth on the test alignment", "x_normal_copies": 1,
          "sex_from_y_against_sex": "disagrees"})
check("table: the reading from Y agrees, or does not decide",
      cnb.resolve_sex("", male, said("male"))["sex_from_y_against_sex"] == "agrees"
      and cnb.resolve_sex("", between, said("male"))["sex_from_y_against_sex"] == "does not decide"
      and cnb.resolve_sex("", between, said("male"))["x_normal_copies"] == 1)
from_sheet = cnb.resolve_sex("", male, said("female", "sample sheet"))
check("table that follows the sample sheet: the source names the sheet",
      (from_sheet["sex"], from_sheet["sex_source"], from_sheet["x_normal_copies"], from_sheet["sex_from_y_against_sex"])
      == ("female", "SAMPLE_SEX: sample sheet", 2, "disagrees"), str(from_sheet))
undecided = cnb.resolve_sex("", male, said("not determined"))
check("table, sex not determined: two copies of X; the reading from Y is not followed and not compared",
      (undecided["sex"], undecided["x_normal_copies"]) == ("not determined", 2)
      and undecided["sex_from_y_against_sex"].startswith("not compared"), str(undecided))
check("the source holds no bracket, whatever the table names",
      all("(" not in r["sex_source"] and ")" not in r["sex_source"] for r in (
          own, neither, from_sheet, undecided, cnb.resolve_sex("", male, said("male", on="an alignment (masked)")))))

# ---- 6. candidate bins
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    tables = []
    lows = {100: (-1.0, -1.0, -1.02), 200: (-0.6, -1.0, -1.5), 300: (-1.0, -1.0, 0.0)}
    for s in range(3):
        cts = sim.simulate_counts(bins, sim.copies(bins, False, {}), False, 0.5, 30 + s, 2000.0, gc_slope=0.0)
        nm = sim.normalise(bins, cts, False)
        for b, shift in lows.items():
            nm["log2_ratio"][b] += shift[s]
        path = tmp / f"s{s}.cn_bins.tsv"
        cnb.write_bins(path, bins, np.zeros(n, dtype=np.int64), cts, nm, ["simulated"])
        tables.append(str(path))
    excl = tmp / "excl.bed"
    excl.write_text(f"{bins['chrom'][100]}\t{bins['start'][100]}\t{bins['end'][100]}\n")
    out = tmp / "cand.tsv"
    cmd = [sim.PYTHON, str(REPO / "bin" / "copy_number_bins.py"), "candidates", "--rules", str(sim.RULES)]
    p = subprocess.run(cmd + ["--bin-tables", *tables, "--exclude-bed", str(excl), "--out", str(out)],
                       capture_output=True, text=True)
    check("the candidate list is written", p.returncode == 0, p.stderr[-300:])
    cand = {(r["chrom"], int(r["start"])): r for r in read_table(out)}
    k100, k200, k300 = [(bins["chrom"][b], int(bins["start"][b])) for b in (100, 200, 300)]
    check("low and equal in every sample: listed, equally low", k100 in cand and cand[k100]["equally_low"] == "yes",
          str(cand.get(k100)))
    check("its place in the exclusion list is shown", k100 in cand and cand[k100]["in_exclusion_list"] == "yes")
    other = tmp / "other.bed"
    other.write_text(f"# a second list\n{bins['chrom'][200]}\t{bins['start'][200]}\t{bins['end'][200]}\tnote\n")
    out2 = tmp / "cand2.tsv"
    p = subprocess.run(cmd + ["--bin-tables", *tables, "--exclude-bed", str(other), str(excl), "--out", str(out2)],
                       capture_output=True, text=True)
    cand2 = {(r["chrom"], int(r["start"])): r for r in read_table(out2)}
    check("two exclusion lists are read as one", p.returncode == 0 and cand2[k100]["in_exclusion_list"] == "yes"
          and cand2[k200]["in_exclusion_list"] == "yes", p.stderr[-300:])
    ref_bins = tmp / "ref_bins.tsv"
    write_table(ref_bins, ["chrom", "start", "end", "gc", "map", "reptime", "is_centromere_or_gap", "arm"],
                [{"chrom": bins["chrom"][i], "start": int(bins["start"][i]), "end": int(bins["end"][i]),
                  "gc": repr(float(bins["gc"][i])), "map": repr(float(bins["map"][i])),
                  "reptime": repr(float(bins["reptime"][i])),
                  "is_centromere_or_gap": str(bool(bins["is_centromere_or_gap"][i])), "arm": bins["arm"][i]}
                 for i in range(n)])
    counts_in = tmp / "counts.tsv"
    counts_in.write_text("chrom\tstart\traw_reads\n" + "".join(
        f"{r['chrom']}\t{r['start']}\t{r['raw_reads']}\n" for r in read_table(tables[0])))
    one, both = tmp / "one", tmp / "both"
    for folder, lists in ((one, [excl]), (both, [excl, other])):
        folder.mkdir()
        q = subprocess.run([sim.PYTHON, str(REPO / "bin" / "copy_number_bins.py"), "normalise", "--sample", "s",
                            "--counts", str(counts_in), "--bins", str(ref_bins), "--rules", str(sim.RULES),
                            "--exclude-bed", *[str(x) for x in lists],
                            "--out", str(folder / "b.tsv"), "--json", str(folder / "b.json")],
                           capture_output=True, text=True)
        check(f"normalised with {len(lists)} exclusion list(s)", q.returncode == 0, q.stderr[-300:])

    # ---- 5. the sex of the table of SAMPLE_SEX, through the command
    def sex_file(name, sex, source="depth"):
        copies = {"male": ("1", "1"), "female": ("2", "0")}.get(sex, ("not determined", "not determined"))
        (tmp / name).write_text(
            "# note\nsample\tsex\tsex_source\tx_copies\ty_copies\tx_chromosome\ty_chromosome\tx_two_copy_regions_ra\t"
            "y_masked_regions_ra\tsex_from_depth\tx_to_autosome\ty_to_autosome\tautosomal_reads\tmeasured_on\tstatement\n"
            f"s\t{sex}\t{source}\t{copies[0]}\t{copies[1]}\tchrX\tchrY\tchrX:1-10\tchrY:1-10\t{sex}\t0.5\t0.4\t5000000\t"
            f"test alignment\tstatement\n")
        return tmp / name

    def with_sex(tag, *more):
        folder = tmp / tag
        folder.mkdir()
        q = subprocess.run([sim.PYTHON, str(REPO / "bin" / "copy_number_bins.py"), "normalise", "--sample", "s",
                            "--counts", str(counts_in), "--bins", str(ref_bins), "--rules", str(sim.RULES),
                            "--exclude-bed", str(excl), "--out", str(folder / "b.tsv"), "--json", str(folder / "b.json"),
                            *[str(x) for x in more]], capture_output=True, text=True)
        record = json.loads((folder / "b.json").read_text()) if (folder / "b.json").exists() else {}
        notes = [ln.rstrip("\n") for ln in open(folder / "b.tsv") if ln.startswith("#")] if (folder / "b.tsv").exists() else []
        copies = {r["x_normal_copies"] for r in read_table(folder / "b.tsv")} if (folder / "b.tsv").exists() else set()
        return q, record, notes, copies

    q, rec, notes, copies = with_sex("sex_m", "--sex-table", sex_file("m.tsv", "male"))
    check("command, table of a male sample: one copy of X in every bin; the record names the sex, its source and the table",
          q.returncode == 0 and copies == {"1"} and (rec.get("sex"), rec.get("sex_source"), rec.get("sex_table")) ==
          ("male", "SAMPLE_SEX: depth on the test alignment", "m.tsv") and rec.get("sheet_sex") == "not given",
          q.stderr[-300:] + str({k: rec.get(k) for k in ("sex", "sex_source", "sex_table", "sheet_sex")}))
    check("command: the note the fit reads, and the reading from Y beside it",
          "# sex male (SAMPLE_SEX: depth on the test alignment); status ok" in notes and
          any(n.startswith("# reads on Y of this alignment: not determined (") and
              n.endswith("against the sex above: does not decide") for n in notes) and
          rec.get("sex_from_y_against_sex") == "does not decide", str(notes))
    q, rec, notes, copies = with_sex("sex_f", "--sex-table", sex_file("f.tsv", "female", "sample sheet"))
    check("command, table that follows the sample sheet: two copies of X; the record says what the sheet gave",
          q.returncode == 0 and copies == {"2"} and (rec.get("sex_source"), rec.get("sheet_sex")) ==
          ("SAMPLE_SEX: sample sheet", "female"), str({k: rec.get(k) for k in ("sex_source", "sheet_sex")}))
    q, rec, notes, copies = with_sex("sex_n", "--sex-table", sex_file("n.tsv", "not determined"))
    check("command, table of a sample whose sex is not determined: two copies of X, not compared",
          q.returncode == 0 and copies == {"2"} and rec.get("sex") == "not determined" and
          str(rec.get("sex_from_y_against_sex", "")).startswith("not compared"), str(rec.get("sex_from_y_against_sex")))
    q, rec, notes, copies = with_sex("sex_none")
    check("command, no table and no sheet value: as before the table existed, and the record says no table was given",
          q.returncode == 0 and copies == {"2"} and rec.get("sex_table") == "not given" and
          "neither" in str(rec.get("sex_source")), str({k: rec.get(k) for k in ("sex_source", "sex_table")}))
    q, rec, notes, copies = with_sex("sex_sheet", "--sheet-sex", "male")
    check("command, no table and a sheet value: the sheet is followed, as before the table existed",
          q.returncode == 0 and copies == {"1"} and (rec.get("sex"), rec.get("sex_source"), rec.get("sheet_sex")) ==
          ("male", "sample sheet", "male"), str({k: rec.get(k) for k in ("sex", "sex_source", "sheet_sex")}))
    q, rec, notes, copies = with_sex("sex_both", "--sex-table", tmp / "m.tsv", "--sheet-sex", "male")
    check("command: the table together with a sheet value is refused", q.returncode != 0 and "one of the two" in q.stderr,
          q.stderr[-300:])
    (tmp / "old_form.tsv").write_text((tmp / "m.tsv").read_text().replace("\ty_copies\t", "\ty_cop\t"))
    q, rec, notes, copies = with_sex("sex_old", "--sex-table", tmp / "old_form.tsv")
    check("command: a sex table that cannot be read is refused", q.returncode != 0 and "y_copies" in q.stderr, q.stderr[-300:])
    if (one / "b.json").exists() and (both / "b.json").exists():
        j1, j2 = json.loads((one / "b.json").read_text()), json.loads((both / "b.json").read_text())
        used = {(r["chrom"], int(r["start"])): r["used"] for r in read_table(both / "b.tsv")}
        check("a bin of either list is not used, and the record names the lists",
              j1["bins_in_exclusion_list"] == 1 and j2["bins_in_exclusion_list"] == 2
              and used[k100] != "yes" and used[k200] != "yes"
              and j2["exclusion_lists"] == ["excl.bed", "other.bed"], str((j1.get("exclusion_lists"), j2.get("exclusion_lists"))))
    own = cnb.read_bed(REPO / "assets" / "copy_number_exclude_bins_hg38.bed")
    shared_list = cnb.read_bed(REPO / "assets" / "ichorcna_exclude_hg38.bed")
    size = rules.i("bin_size_bp")
    check("every row of the fit's own exclusion list is one whole bin and says why it is there",
          bool(own) and all(s % size == 0 and e - s == size and note.strip() for _, s, e, note in own), str(own[:2]))
    check("no row of it lies in the list that ichorCNA uses",
          not any(c == c2 and s < e2 and e > s2 for c, s, e, _ in own for c2, s2, e2, _ in shared_list))
    check("low in every sample but not equally: listed, not equally low",
          k200 in cand and cand[k200]["equally_low"] == "no", str(cand.get(k200)))
    check("low in two of three samples: not listed", k300 not in cand)
    check("nothing else is listed", set(cand) == {k100, k200}, str(sorted(cand)))
    p = subprocess.run(cmd + ["--bin-tables", tables[0], "--out", str(out)], capture_output=True, text=True)
    check("one sample: the list is not assessed and says so",
          p.returncode == 0 and read_table(out) == [] and "not assessed" in open(out).read(), p.stderr[-300:])

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
