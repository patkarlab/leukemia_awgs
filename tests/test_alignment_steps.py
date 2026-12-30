#!/usr/bin/env python3
"""The steps from the sequencer's files to the two alignments.

MERGE_MINKNOW is run here as its module writes it, on small files: the merged file holds every record in the order of
the files, the number handed on is that of the primary records, and a file that cannot be read, an empty folder and
an input without a read stop it. Of the alignments the text is held: the T2T alignment has to stay the one that the
normals of the panels were aligned with, and the number of MERGE_MINKNOW reaches the check of REALIGN_HG38.
"""
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
n = [0, 0]


def check(name, ok, detail=""):
    n[0 if ok else 1] += 1
    if not ok:
        print(f"FAIL {name} {detail}")


def text(name):
    return (REPO / name).read_text(encoding="utf-8")


def script(module, values):
    """The command of a module as Nextflow would write it, for the values given."""
    body = text(module).split('"""')[1]
    for key, value in values.items():
        body = body.replace("${" + key + "}", str(value))
    left = re.search(r"(?<!\\)\$\{[^}]*\}", body)
    if left:
        raise SystemExit(f"{module}: no value for {left.group(0)}")
    return body.replace("\\$", "$").replace("\\\\", "\\")


# ---- the text of the alignments
t2t = text("modules/local/realign_t2t.nf")
for part in ("samtools fastq -@ 4 ${minknow_bam} \\\\\n",
             "| minimap2 -ax map-ont -t ${task.cpus} --MD --secondary=no ${aligner_target} - \\\\\n",
             "| samtools sort -@ 4 -m 2G -o ${meta.id}.t2t.bam -\n"):
    check("1 the T2T alignment is the one of the normals", t2t.count(part) == 1, part)
hg38 = text("modules/local/realign_hg38.nf")
for part in ("samtools fastq -@ 4 -T '*' ${minknow_bam}", "minimap2 -ax map-ont -y --MD --secondary=no -t ${task.cpus} ${aligner_target} -"):
    check("2 the hg38 alignment keeps every tag", hg38.count(part) == 1, part)
order = [hg38.index(w) for w in ("samtools fastq -@", "| pipe_buffer.py", "| minimap2 -ax", "| samtools sort -@")]
check("3 the buffer stands between the reads and the aligner", order == sorted(order), order)
check("4 the first count is not made again", "INPUT_PRIMARY=\\$(cat ${primary_reads})" in hg38 and hg38.count("samtools view") == 1)
flow = text("workflows/al_awgs.nf")
check("5 the count goes with the reads", "HG38_TRACK(minknow_bams.join(MERGE_MINKNOW.out.primary_reads))" in flow)

# ---- the merge, run
samtools = shutil.which("samtools")
if not samtools:
    print("no samtools here: the merge is not run")
else:
    HEAD = "@HD\tVN:1.6\tSO:unsorted\n@SQ\tSN:chrA\tLN:1000\n"

    def bam(path, records):
        sam = HEAD + "".join(f"{name}\t{flag}\t{'*' if flag & 4 else 'chrA'}\t{0 if flag & 4 else 10}\t0\t{'*' if flag & 4 else '4M'}\t*\t0\t0\tACGT\tIIII\n"
                             for name, flag in records)
        subprocess.run([samtools, "view", "-b", "-o", str(path), "-"], input=sam.encode(), check=True, capture_output=True)

    def merge(folder, given, cpus):
        body = script("modules/local/merge_minknow.nf", {"meta.id": "s", "minknow_input": given, "task.cpus": cpus, "task.process": "P"})
        return subprocess.run(["bash", "-ue", "-c", body], cwd=folder, capture_output=True, text=True)

    def names(path):
        out = subprocess.run([samtools, "view", str(path)], capture_output=True, text=True, check=True).stdout
        return [line.split("\t")[0] for line in out.splitlines()]

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        chunks = tmp / "chunk files"
        chunks.mkdir()
        bam(chunks / "a.bam", [("r1", 0), ("r1", 2048), ("r2", 4)])
        bam(chunks / "b.bam", [("r3", 16), ("r3", 256)])
        bam(chunks / "c.bam", [("r4", 0)])
        (chunks / "a.bam.bai").write_text("not read")
        for cpus in (1, 2, 8):
            r = merge(tmp, chunks, cpus)
            check(f"6 {cpus}: it ends well", r.returncode == 0, r.stderr[-300:])
            check(f"7 {cpus}: every record in its order", names(tmp / "s.minknow.merged.bam") == ["r1", "r1", "r2", "r3", "r3", "r4"])
            check(f"8 {cpus}: the primary records", (tmp / "s.primary_reads.txt").read_text() == "4\n", (tmp / "s.primary_reads.txt").read_text())
        r = merge(tmp, chunks / "a.bam", 8)
        check("9 one file instead of a folder", r.returncode == 0 and (tmp / "s.primary_reads.txt").read_text() == "2\n", r.stderr[-300:])
        broken = tmp / "broken"
        broken.mkdir()
        shutil.copy(chunks / "a.bam", broken / "a.bam")
        (broken / "b.bam").write_bytes((chunks / "b.bam").read_bytes()[:60])
        check("10 a file that cannot be read stops it", merge(tmp, broken, 4).returncode != 0)
        empty = tmp / "empty"
        empty.mkdir()
        r = merge(tmp, empty, 4)
        check("11 a folder without a file stops it", r.returncode != 0 and "no .bam files" in r.stderr, r.stderr[-200:])
        bam(empty / "a.bam", [])
        r = merge(tmp, empty, 4)
        check("12 no read stops it", r.returncode != 0 and "zero reads" in r.stderr, r.stderr[-200:])

print(f"{n[0]} passed, {n[1]} failed")
sys.exit(1 if n[1] else 0)
