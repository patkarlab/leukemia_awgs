#!/usr/bin/env python3
"""
test_derive_reference_transcripts.py

bin/derive_reference_transcripts.py, which writes the table of the transcript
on which the gene-level copy number step numbers the exons of each gene of a
panel, on a small constructed annotation.

  1. the rows: a gene with one record carrying the tag; a gene whose tag
     stands in a list of tags; a gene with the tag on two sequences; a gene
     with records but none with the tag; a label that is no gene
  2. the head says what the table was derived from: annotation and panel
     intervals with their checksums, the lines of the annotation that say
     what it is, the tag
  3. no empty cell; the same bytes on a second run; a missing input or a tag
     that no record carries stops the script
  4. the genes are those the gene-level step looks up, for every label of
     the panel intervals in assets/
  5. the table in assets/ is in step with the panel intervals it names: it
     has a row for every gene of their labels and was derived from the file
     as it is now
"""

import gzip
import hashlib
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "bin"))
import derive_reference_transcripts as derive  # noqa: E402
import call_gene_cnv as step  # noqa: E402

PYTHON = os.environ.get("PYTHON", sys.executable)
SCRIPT = REPO / "bin" / "derive_reference_transcripts.py"
CELLS = REPO / "bin" / "check_table_cells.py"
TABLE = REPO / "assets" / "aWGS_AL_v2_gene_transcripts.tsv"

passed = failed = 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
    else:
        failed += 1
        print(f"FAIL  {name}  {detail}")


def record(sequence, gene, accession, tag=None, kind="mRNA"):
    attrs = f"ID=rna-{accession};Parent=gene-{gene};Name={accession};gene={gene};transcript_id={accession}"
    if tag:
        attrs += f";tag={tag}"
    return "\t".join([sequence, "sim", kind, "1001", "9000", ".", "+", ".", attrs])


def run(gff, beds, out, tag="MANE Select", extra=()):
    cmd = [PYTHON, str(SCRIPT), "--gff", str(gff), "--tag", tag, "--out", str(out)]
    for bed in beds:
        cmd += ["--panel-bed", str(bed)]
    cmd += list(extra)
    return subprocess.run(cmd, capture_output=True, text=True)


def read(path):
    lines = [ln.rstrip("\n") for ln in open(path)]
    notes = [ln for ln in lines if ln.startswith("# ")]
    body = [ln.split("\t") for ln in lines if not ln.startswith("# ")]
    return notes, body[0], {r[0]: dict(zip(body[0], r)) for r in body[1:]}


def md5(path):
    return hashlib.md5(Path(path).read_bytes()).hexdigest()


with tempfile.TemporaryDirectory() as tmp_name:
    tmp = Path(tmp_name)
    gff = tmp / "annotation.gff.gz"
    with gzip.open(gff, "wt") as out:
        out.write("\n".join([
            "##gff-version 3",
            "#!genome-build SIM1",
            "#!annotation-source constructed for the test",
            "#!annotation-date 01/02/2026",
            "##sequence-region seq1 1 100000",
            record("seq1", "SIMA", "XM_000001.1"),
            record("seq1", "SIMA", "NM_000001.2", "MANE Select"),
            record("seq1", "SIMB", "NM_000003.1", "RefSeq Select"),
            record("seq1", "SIMC", "NM_000004.3", "RefSeq Select,MANE Select"),
            record("seq1", "SIMD", "NM_000002.1", "MANE Select"),
            record("seq2", "SIMD", "NM_000002.1", "MANE Select"),
            record("seq1", "SIME", "NM_000005.1", "MANE Select", kind="exon"),
            record("seq1", "SIMZ", "NM_000026.1", "MANE Select"),
        ]) + "\n")
    bed = tmp / "panel.bed"
    bed.write_text("track name=constructed\n"
                   "chr1\t100\t200\tSIMA\n"
                   "chr1\t300\t400\tSIMB,SIMC\n"
                   "chr2\t100\t200\tSIMD_locus\n"
                   "chr2\t300\t400\tSIME\n")
    more = tmp / "more.bed"
    more.write_text("chr3\t100\t200\t9Q34\n")

    # ---- 1. the rows
    table = tmp / "out" / "transcripts.tsv"
    p = run(gff, [bed, more], table)
    check("the script runs", p.returncode == 0, p.stderr[-300:])
    notes, header, rows = read(table)
    check("the columns", header == derive.COLUMNS, str(header))
    check("one row for every gene of the labels, and for no other", sorted(rows)
          == ["9Q34", "SIMA", "SIMB", "SIMC", "SIMD", "SIME"], str(sorted(rows)))
    check("a gene with one record carrying the tag: that transcript, not the other of the gene",
          (rows["SIMA"]["transcript"], rows["SIMA"]["tag"]) == ("NM_000001.2", "MANE Select"), str(rows["SIMA"]))
    check("a tag in a list of tags is found", rows["SIMC"]["transcript"] == "NM_000004.3", str(rows["SIMC"]))
    check("the tag on two sequences: the transcript once, and the note says so",
          rows["SIMD"]["transcript"] == "NM_000002.1" and "2 records" in rows["SIMD"]["note"]
          and "2 sequence(s)" in rows["SIMD"]["note"], str(rows["SIMD"]))
    check("records without the tag: the row says that there is none",
          (rows["SIMB"]["transcript"], rows["SIMB"]["tag"]) == ("none", "none")
          and rows["SIMB"]["note"] == derive.NOTE_ABSENT, str(rows["SIMB"]))
    check("only records of a transcript count, not an exon that carries the tag",
          rows["SIME"]["transcript"] == "none", str(rows["SIME"]))
    check("a label that is no gene is a row too", rows["9Q34"]["transcript"] == "none")

    # ---- 2. the head
    text = "\n".join(notes)
    check("the head names the annotation with its checksum", f"annotation: annotation.gff.gz, md5 {md5(gff)}" in text,
          text[-600:])
    check("the head repeats the lines of the annotation that say what it is",
          "annotation, genome-build SIM1" in text and "annotation, annotation-source constructed for the test" in text
          and "annotation, annotation-date 01/02/2026" in text, text[-600:])
    check("the head names the tag and both panel interval files with their checksums",
          "# tag: MANE Select" in text and f"panel intervals: panel.bed, md5 {md5(bed)}" in text
          and f"panel intervals: more.bed, md5 {md5(more)}" in text, text[-600:])
    check("the head counts the genes", "genes: 6; with a transcript: 3; without: 3" in text, text[-200:])

    # ---- 2b. a gene that the annotation holds under another name
    names = tmp / "aliases.tsv"
    names.write_text("# constructed\nalias\tsymbol\tnote\nSIMZ\tSIME\tnewer\nSIMOLD\tSIMB\tabsent there\n"
                     "SIMD\tSIMB\ta gene of the panel itself\nSIMZ\tSIMA\thas a record of its own\n")
    aliased = tmp / "aliased.tsv"
    p = run(gff, [bed, more], aliased, extra=["--aliases", str(names)])
    check("the script runs with an alias table", p.returncode == 0, p.stderr[-300:])
    anotes, _, arows = read(aliased)
    check("a gene without a record is found under its other name; the row keeps the name of the panel",
          arows["SIME"]["transcript"] == "NM_000026.1" and "SIMZ" in arows["SIME"]["note"] and "SIMZ" not in arows,
          str(arows["SIME"]))
    check("another name that the annotation does not hold, or that is a gene of the panel, changes nothing",
          arows["SIMB"] == rows["SIMB"], str(arows["SIMB"]))
    check("a gene with a record of its own keeps it", arows["SIMA"] == rows["SIMA"], str(arows["SIMA"]))
    check("the head names the alias table with its checksum",
          f"gene aliases: aliases.tsv, md5 {md5(names)}" in "\n".join(anotes))
    check("without the option the head says nothing of aliases", "aliases" not in text)
    names.write_text("alias\tsymbol\nSIMZ\tSIMB\nSIMY\tSIMB\n")
    two = tmp / "two.gff"
    two.write_text(record("seq1", "SIMZ", "NM_000026.1", "MANE Select") + "\n"
                   + record("seq1", "SIMY", "NM_000027.1", "MANE Select") + "\n")
    p = run(two, [bed], tmp / "x.tsv", extra=["--aliases", str(names)])
    check("two other names with records stop the script", p.returncode != 0 and "more than one" in p.stderr,
          p.stderr[-200:])

    # ---- 3. cells, repeatability, stops
    q = subprocess.run([PYTHON, str(CELLS), "--table", str(table)], capture_output=True, text=True)
    check("no empty cell", q.returncode == 0, q.stderr[-200:])
    again = tmp / "again.tsv"
    run(gff, [bed, more], again)
    check("a second run writes the same bytes", again.read_bytes() == table.read_bytes())
    p = run(gff, [bed], tmp / "x.tsv", tag="No Such Tag")
    check("a tag that no record carries stops the script", p.returncode != 0 and "No Such Tag" in p.stderr,
          p.stderr[-200:])
    p = run(tmp / "absent.gff", [bed], tmp / "x.tsv")
    check("a missing annotation stops the script", p.returncode != 0 and "not found" in p.stderr, p.stderr[-200:])
    p = run(gff, [tmp / "absent.bed"], tmp / "x.tsv")
    check("a missing panel interval file stops the script", p.returncode != 0 and "not found" in p.stderr,
          p.stderr[-200:])

# ---- 4. the genes are those the gene-level step looks up
labels = set()
for path in sorted((REPO / "assets").glob("*.bed")):
    for line in path.read_text().splitlines():
        cells = line.split("\t")
        if len(cells) >= 4 and not line.startswith(("#", "track")):
            labels.add(cells[3].strip())
check("the genes of a label are those the gene-level step looks up, for every label of the interval files in assets/",
      len(labels) > 400 and all(derive.gene_tokens(n) == step.exon_tokens(n) for n in labels), str(len(labels)))

# ---- 5. the table in assets/ is in step with the panel intervals it names
notes, header, rows = read(TABLE)
named = re.findall(r"^# panel intervals: (\S+), md5 ([0-9a-f]{32})$", "\n".join(notes), flags=re.M)
check("the table in assets/ names its panel intervals", len(named) >= 1, str(notes[-4:]))
check("it was derived from those files as they are now",
      all((REPO / "assets" / name).exists() and md5(REPO / "assets" / name) == digest for name, digest in named),
      str(named))
check("it has one row for every gene of their labels",
      sorted(rows) == derive.panel_genes([REPO / "assets" / name for name, _ in named]), str(len(rows)))
check("every row names a transcript with its tag, or says that there is none",
      all((r["transcript"] == "none") == (r["tag"] == "none") and r["note"] for r in rows.values()))
q = subprocess.run([PYTHON, str(CELLS), "--table", str(TABLE)], capture_output=True, text=True)
check("the table in assets/ has no empty cell", q.returncode == 0, q.stderr[-200:])

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
