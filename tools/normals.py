#!/usr/bin/env python3
"""
normals.py

The normals of a panel, for the maintainer of the panel. No step of the pipeline runs it.

  normals.py add --settings settings.tsv --number 4 --sex male --reads FOLDER
      takes a healthy person's sample from the files of the sequencer to its place among the normals:
        basecalled the model, the software, the kit and the flow cell in the heads of the files, against the normals there are:
                   with another model the sample is not taken, and nothing else is done
        software   the images, environments and programs on this computer against assets/software.tsv, with which the normals were read, and
                   after the run the versions its steps said: with another one the sample is not taken, and it is said what differs
        room       the disk has to hold the run and keep keep_free_gb free
        run        the pipeline runs on the sample, with the number for its name; the run is stopped where the disk gets too full
        check      the depth, the sex against the one given, and the person against every normal there is: no two may be the same
        count      the bins of the copy number, and the bins of the gene-level step
        record     its small record (bin/normal_record.py), which every later step reads in place of its alignments
        row        its rows for the tables of the normals
      Everything is written into normal_<number> in the folder of the newcomers. What is there is not made again, so the
      command can be given once more after a stop. --results FOLDER NAME takes the results of a run that is there;
      --reads is needed then as well, for the heads of the files.

  normals.py record --settings settings.tsv --number 1
      makes the small record of a normal that is among the normals already, from the alignments its rows name, into records/normal_1.

  normals.py version --settings settings.tsv --add 4 --add 5
      makes the next version of the counts, the limits and the lists from the records of the normals there are and of the newcomers, beside
      the versions there are, and says what changed. It ends with the lines nextflow.config needs. It changes no file of the
      repository. A record made by other values (panel, bins, references, aligner, limits) stops it. --from-alignments reads the alignments the
      rows name instead, and --beside FOLDER writes the version into another folder: both for a comparison.

Nothing is deleted. add says at its end which large files no later step reads.

settings.tsv (columns key and value) lies with the normals, outside the repository, for it names the panel and its files:
  normals_folder  the folder that holds copy_number_v<n>, lists_v<n>, normals_hg38.tsv, normals_t2t.tsv and basecalling.tsv
  newcomers, runs the folder of the newcomers, and that of the runs
  panel           the name of the panel in conf/panels.config
  enrichment_md5  the target file loaded at the sequencer, as in the sample sheet
  files           the beginning of the names of the files of the panel: <files>_t2t_chr.bed and so on
  run_arguments   arguments of the pipeline run beside those this tool gives; the usual way is -profile gandalf,images (docs/IMAGES.md), and the
                  former one -profile conda,docker,gandalf. In images the run is told its processors (--image_processors) from --threads
  reference_t2t, reference_hg38, gff_t2t, receptor_loci, sites_hg38: the references, and the table of common variants
  tools           folders for the search path, with ':' between them (CNVkit, samtools, nextflow)
  hotspots        NAME=TABLE of each list of hotspots, with '|' between them
  one_allele_sites (may be missing) the common single-base sites of bin/one_allele.py; with it the version makes one_allele_v<n> too,
                  the stretches with one allele of every normal

The limits are rows of assets/normal_admission_rules.tsv. The sample sheet holds the path of the sequencer's files: only the user
can read it, and no path and no name of a sample is printed.
"""
from __future__ import annotations

import argparse
import csv
import datetime
import hashlib
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "bin"))

import basecalling        # noqa: E402
import cnv_normals        # noqa: E402
import normal_reads       # noqa: E402
import normal_record      # noqa: E402
import panel_depth        # noqa: E402
import software_record    # noqa: E402

RULES = ("keep_free_gb", "disk_factor", "min_depth", "min_regions_read_pct", "identity_sites", "identity_min_reads", "identity_min_sites",
         "identity_homozygous_pct", "identity_heterozygous_pct", "same_person_pct", "related_pct", *basecalling.RULES,
         *(f"other_{kind}" for kind in software_record.KINDS))
SETTINGS = ("normals_folder", "newcomers", "runs", "panel", "enrichment_md5", "files", "run_arguments", "reference_t2t", "reference_hg38", "gff_t2t", "sites_hg38", "receptor_loci",
            "tools", "hotspots")
SHEET = ("sample_id", "minknow_bam", "panel", "timepoint", "notes", "enrichment_bed_md5", "enrichment_bed", "sex")
ROWS = {"normals_hg38.tsv": ("normal", "alignment", "bytes"), "normals_t2t.tsv": ("normal", "alignment", "bytes"), "normals_cnv.tsv": ("number", "sex", "counts", "sha256"),
        "basecalling.tsv": basecalling.NORMALS, "results.tsv": ("normal", "results", "name")}
VERSIONED = ("normals_hg38.tsv", "normals_t2t.tsv", "basecalling.tsv")          # of each version one table: <name>_v<n>.tsv
CHECKS = ("check", "value", "limit", "said")
SITES = ("chrom", "pos", "ref", "alt", "genotype")
# the files of a run a record keeps, in the folders of the run
RESULTS = ("t2t/fusions/{0}.leukemia_annotated.tsv", "t2t/fusions/{0}.junctions_on_hg38.tsv", "hg38/calls/small_variants/{0}/{0}.small_variants.all.tsv.gz",
           "hg38/calls/copy_number/{0}/{0}.cn_selected.segments.tsv", "t2t/qc/{0}/{0}.region_coverage.tsv", "t2t/qc/{0}/{0}.sample_sex.tsv", "t2t/qc/{0}/{0}.xy_window_qc.tsv",
           "pipeline_info/software_versions.tsv")
GB = 1e9
# the alignments are published as hard links: the work folder and the results lie on one file system
RUN_CONFIG = """process {
    withName: REALIGN_T2T  { publishDir = [ path: { "${params.outdir}/t2t/bams" },  mode: 'link', pattern: '*.{t2t.bam,t2t.bam.bai}' ] }
    withName: REALIGN_HG38 { publishDir = [ path: { "${params.outdir}/hg38/bams" }, mode: 'link', pattern: '*.{hg38.bam,hg38.bam.bai}' ] }
}
executor { cpus = %d }
"""
# the settings of GENE_CNV in nextflow.config
GENE_CNV = ("--binsize", "1000", "--min-mapq", "20", "--threshold", "0.3", "--seg-z", "5.0", "--min-bins", "4", "--exon-edge-tol", "2000", "--min-chrom-regions", "3",
            "--plot-genes", "none", "--reference-kind", "run-mates")


class NormalError(Exception):
    pass


def read_settings(path):
    _h, _c, rows = cnv_normals.read_table(path, ("key", "value"))
    out = {r[0]: r[1] for r in rows if r[0] and not r[0].startswith("#")}
    gone = [k for k in SETTINGS if k not in out]
    if gone:
        raise NormalError(f"{Path(path).name}: no {', '.join(gone)}")
    return out


def run_arguments(said, threads):
    """The arguments of the settings, and with images the processors: podman gives a step all of the computer, whatever the run was started with."""
    given = shlex.split(said)
    profiles = [p for flag, names in zip(given, given[1:]) if flag == "-profile" for p in names.split(",")]
    return given + (["--image_processors", f"0-{threads - 1}"] if "images" in profiles and "--image_processors" not in given else [])


def table(path):
    with cnv_normals.opened(path) as fh:
        return list(csv.DictReader((ln for ln in fh if not ln.startswith("#")), delimiter="\t"))


def run(command, log=None, **more):
    """A program; stops with its last words where it fails."""
    done = subprocess.run([str(c) for c in command], text=True, capture_output=True, **more)
    if log:
        with open(log, "a", encoding="utf-8") as fh:
            fh.write(done.stdout + done.stderr)
    if done.returncode:
        raise NormalError(f"{Path(str(command[0])).name} ended with {done.returncode}: " + (done.stderr.strip().splitlines() or ["no message"])[-1][:300])
    return done.stdout


def free_gb(path):
    return shutil.disk_usage(path).free / GB


def newest(folder, kind):
    """(number, folder) of the newest version of one kind, or (0, None)."""
    found = [(int(m[1]), p) for p in Path(folder).glob(f"{kind}_v*") if (m := re.fullmatch(rf"{kind}_v(\d+)", p.name))]
    return max(found, default=(0, None))


# ------------------------------------------------------------- the person

def sites_in(path, regions, most):
    """Common variants inside the regions of the panel, spread evenly: [(chromosome, place from 0, base, other base)]."""
    where = {}
    for chrom, start, end, *_ in regions:
        where.setdefault(chrom, []).append((start, end))
    found = [(r["chrom"], int(r["pos"]) - 1, r["ref"], r["alt"]) for r in table(path)
             if r["chrom"] in where and len(r["ref"]) == len(r["alt"]) == 1 and any(s < int(r["pos"]) <= e for s, e in where[r["chrom"]])]
    return found if len(found) <= most else [found[i * len(found) // most] for i in range(most)]


def genotypes(job):
    """[0, 1, 2 copies of the other base, or None] at the sites, from the reads."""
    import pysam
    path, sites, least, plain, mixed = job
    out = []
    with pysam.AlignmentFile(path) as bam:
        for chrom, at, base, other in sites:
            counts = dict(zip("ACGT", (c[0] for c in bam.count_coverage(chrom, at, at + 1, quality_threshold=10))))
            reads = counts[base] + counts[other]
            share = 100 * counts[other] / reads if reads >= least else None
            out.append(None if share is None else 0 if share <= plain else 2 if share >= 100 - plain else 1 if mixed <= share <= 100 - mixed else None)
    return out


def genotypes_of(path, sites, job):
    """The genotypes of a normal: from its record, where its row names one, else from its alignment."""
    if not normal_record.is_record(path):
        return genotypes((path, sites, *job))
    held = {(x["chrom"], int(x["pos"]) - 1, x["ref"], x["alt"]): x["genotype"] for x in table(Path(path).parent / "identity.tsv.gz")}
    if any(s not in held for s in sites):
        raise NormalError("a record of a normal holds other sites for the comparison of persons: it has to be made again")
    return [None if held[s] == "none" else int(held[s]) for s in sites]


def alike(one, two):
    """(sites read in both, per cent of them that are the same)"""
    both = [(a, b) for a, b in zip(one, two) if a is not None and b is not None]
    return len(both), 100 * sum(a == b for a, b in both) / len(both) if both else 0.0


def person_rows(own, others, rules):
    """(the rows of the checks, the reasons not to take the normal), from {number: genotypes} of the others."""
    rows, against = [], []
    for number, theirs in others.items():
        sites, share = alike(own, theirs)
        said = ("cannot be told: too few sites" if sites < rules["identity_min_sites"] else "the same person" if share >= rules["same_person_pct"]
                else "near relatives, by their sites" if share >= rules["related_pct"] else "another person")
        rows.append((f"against normal {number}", f"{share:.1f} % of {sites} sites alike", f"below {rules['same_person_pct']} %", said))
        if sites < rules["identity_min_sites"] or share >= rules["same_person_pct"]:
            against.append(f"normal {number}: {said}")
    return rows, against


def depth_rows(regions, rules):
    """(the rows, the reasons against) of the depth of the regions of the panel."""
    depths = [float(r["mean_depth"]) for r in regions]
    mean, read = sum(depths) / len(depths), 100 * sum(d >= rules["min_depth"] / 2 for d in depths) / len(depths)
    rows = [("depth over the panel", f"{mean:.1f}", f"{rules['min_depth']} or more", "enough" if mean >= rules["min_depth"] else "too low"),
            ("regions that are read", f"{read:.1f} %", f"{rules['min_regions_read_pct']} % or more", "enough" if read >= rules["min_regions_read_pct"] else "too few")]
    return rows, [f"{r[0]}: {r[3]}" for r in rows if r[3] != "enough"]


def sex_rows(row, given):
    """The sex read from the depth has to be the one the laboratory gives: else the sample may be another one."""
    read = row["sex_from_depth"]
    return [("sex", f"{read} (X {row['x_to_autosome']}, Y {row['y_to_autosome']})", given, "as given" if read == given else "not as given")], [] if read == given else ["the sex is not the one given"]


# ------------------------------------------------------------- the record

def head_now(s):
    """The values every record of this panel has to have, as they are now; the slow ones only once in a run."""
    rules = cnv_normals.read_rules(REPO / "assets/normal_record_rules.tsv", normal_record.RULES)
    _n, version = newest(s["normals_folder"], "copy_number")
    return dict(panel=s["panel"], panel_t2t=md5_of(f"{s['files']}_t2t_chr.bed"), panel_hg38=md5_of(f"{s['files']}_hg38_chr.bed"), cnv_bins=cnv_normals.content_sha256(version / "cnv_bins.tsv.gz"),
                base_min_quality=normal_reads.load_rules(REPO / "assets/normal_read_rules.tsv")[0]["base_min_quality"],
                **{k: rules[k] for k in ("record_version", "insertion_bp", "clip_bp", "gap_bp")})


def make_record(s, number, sex, out, t2t, hg38, results, name, counts, depth, sites, genotype, basecalled, threads, say=print):
    """The record of one normal: whole, or not there."""
    out, began = Path(out), time.time()
    if (out / normal_record.SUMS).is_file():
        return out
    part = Path(f"{out}.part")
    if part.exists():
        raise NormalError(f"{part.name} is there from a run that was stopped: look at it and put it away first")
    missing = [x for x in (f.format(name) for f in RESULTS) if not (Path(results) / x).is_file()]
    if missing:
        raise NormalError(f"normal {number}: {len(missing)} of the results a record keeps are not there, the first one {Path(missing[0]).name.replace(name, '<id>')}")
    rules = cnv_normals.read_rules(REPO / "assets/normal_record_rules.tsv", normal_record.RULES)
    versions = {r["tool"]: r["version"] for r in table(Path(results) / "pipeline_info/software_versions.tsv") if r["step"] == "pipeline"}
    sums = {k: normal_record.base_sums(s[f"reference_{k}"], threads) for k in ("t2t", "hg38")}
    import pysam
    with pysam.AlignmentFile(str(hg38)) as bam:
        known = normal_reads.known_by(hg38, bam)
    head = dict(head_now(s), normal=number, sex=sex, reference_t2t=normal_record.sum_of(sums["t2t"]), reference_hg38=normal_record.sum_of(sums["hg38"]), aligner_t2t=normal_record.aligner_of(t2t),
                aligner_hg38=normal_record.aligner_of(hg38), pipeline=next((v for k, v in versions.items() if k not in ("Nextflow",) and "commit" not in k), "none"),
                commit=versions.get("pipeline commit", "none"), known_by=" ".join(known), name=name, made=datetime.date.today().isoformat())
    part.mkdir(parents=True)
    normal_record.make_reads(t2t, hg38, s["reference_hg38"], (sums["t2t"], sums["hg38"]), part, rules, head["base_min_quality"], threads)
    for one in RESULTS:
        to = part / "results" / one.format(name)
        to.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(Path(results) / one.format(name), to)
    shutil.copyfile(counts, part / "counts.tsv.gz")
    shutil.copyfile(depth, part / "depth.tsv.gz")
    cnv_normals.write_table(part / "identity.tsv.gz", {"normal": number}, SITES, [(c, at + 1, a, b, "none" if g is None else g) for (c, at, a, b), g in zip(sites, genotype)])
    cnv_normals.write_table(part / "basecalling.tsv", {}, basecalling.NORMALS, [[basecalled[c] for c in basecalling.NORMALS]])
    cnv_normals.write_table(part / normal_record.HEAD, {}, ("key", "value"), sorted(head.items()))
    normal_record.write_sums(part)
    os.replace(part, out)
    say(f"record: {sum(f.stat().st_size for f in out.rglob('*') if f.is_file()) / GB:.2f} GB in place of {(Path(t2t).stat().st_size + Path(hg38).stat().st_size) / GB:.0f} GB, {(time.time() - began) / 60:.0f} minutes")
    return out


def record_folder(normals, row):
    """The record of a normal by its row: the one the row names, or the one that was made since."""
    at = Path(row["alignment"]).parent if normal_record.is_record(row["alignment"]) else Path(normals) / "records" / f"normal_{row['normal']}"
    return at if (at / normal_record.SUMS).is_file() else None


def rows_of_record(number, sex, out):
    """{table: its rows}: what the tables of the normals say of a record."""
    size = {k: (out / k).stat().st_size for k in (normal_record.HG38, normal_record.T2T)}
    return {"normals_hg38.tsv": [(number, out / normal_record.HG38, size[normal_record.HG38])], "normals_t2t.tsv": [(number, out / normal_record.T2T, size[normal_record.T2T])],
            "normals_cnv.tsv": [(number, sex, f"normal_{number}.counts.tsv.gz", cnv_normals.content_sha256(out / "counts.tsv.gz"))], "results.tsv": [(number, out / "results", normal_record.head_of(out)["name"])]}


def record_of_a_normal(a, s):
    """The record of a normal that has its rows already."""
    normals, number = Path(s["normals_folder"]), str(a.number)
    of = {name: {r["normal"]: r for r in table(normals / f"{name}.tsv")} for name in ("normals_t2t", "normals_hg38", "results", "basecalling")}
    if any(number not in rows for rows in of.values()):
        raise NormalError(f"there is no normal {number}")
    _n, version = newest(normals, "copy_number")
    sex = next(r["sex"] for r in table(version / "normals_cnv.tsv") if r["number"] == number)
    rules = cnv_normals.read_rules(REPO / "assets/normal_admission_rules.tsv", RULES)
    sites, job = identity_sites(s, rules), identity_job(rules)
    hg38 = of["normals_hg38"][number]["alignment"]
    if normal_record.is_record(hg38):
        raise NormalError(f"the rows of normal {number} name a record already")
    make_record(s, number, sex, normals / "records" / f"normal_{number}", of["normals_t2t"][number]["alignment"], hg38, of["results"][number]["results"], of["results"][number]["name"],
                version / f"normal_{number}.counts.tsv.gz", normals / "gene_level" / f"normal_{number}.t2t.depth.tsv.gz", sites, genotypes((hg38, sites, *job)), of["basecalling"][number], a.threads)


def identity_sites(s, rules):
    return sites_in(s["sites_hg38"], panel_depth.panel_regions(Path(f"{s['files']}_hg38_chr.bed")), rules["identity_sites"])


def identity_job(rules):
    return rules["identity_min_reads"], rules["identity_homozygous_pct"], rules["identity_heterozygous_pct"]


# ------------------------------------------------------------- add

class Newcomer:
    def __init__(self, a, settings, rules):
        self.a, self.s, self.rules, self.number = a, settings, rules, str(a.number)
        self.normals = Path(settings["normals_folder"])
        self.folder = Path(settings["newcomers"]) / f"normal_{a.number}"
        self.bed = {k: Path(f"{settings['files']}_{k}_chr.bed") for k in ("t2t", "hg38")}
        self.out, self.name = (Path(a.results[0]), a.results[1]) if a.results else (Path(settings["runs"]) / f"normal_{a.number}" / "out", f"N{a.number}")
        self.bam = {"t2t": a.t2t_alignment or self.out / f"t2t/bams/{self.name}.t2t.bam", "hg38": self.out / f"hg38/bams/{self.name}.hg38.bam"}

    def say(self, text):
        print(f"{datetime.datetime.now():%H:%M}  {text}", flush=True)

    def done(self, name):
        return (self.folder / name).is_file()

    def basecalled(self):
        """Before the run: reads of another model carry other errors, and would put them into the limits and the lists."""
        own, files = basecalling.read(self.a.reads)
        normals = [r for r in basecalling.read_normals(self.normals / "basecalling.tsv") if r["normal"] not in self.a.without]
        verdict, decide, said = basecalling.compare(own, normals, self.rules)
        self.say("basecalled: " + basecalling.sentence(verdict, decide, said, normals))
        if verdict != basecalling.SAME:
            raise NormalError("this sample is not taken: " + ("; ".join(decide) or "its basecalling cannot be compared with that of the normals"))
        cnv_normals.write_table(self.folder / "basecalling.tsv", {}, basecalling.NORMALS, [(self.number, *(own[i] for i in basecalling.ITEMS), files)])

    def software(self, after=False):
        """Before the run what lies on this computer, after it what its steps said: other software would bring its own errors into the limits."""
        rows, missing = software_record.read_table(REPO / "assets/software.tsv"), []
        if after:
            found, missing = software_record.compare_versions(rows, table(self.out / "pipeline_info/software_versions.tsv"))
        else:
            found = software_record.compare_now(rows, software_record.parameters(REPO / "nextflow.config"), REPO / "assets/software")
        decide = [said for kind, said in found if self.rules[f"other_{kind}"] == "not taken"]
        self.say(f"software, {'as the run said' if after else 'on this computer'}: " + ("; ".join(said for _k, said in found) or "the same as of the normals")
                 + (f". Not in this run: {', '.join(missing)}" if missing else ""))
        if decide:
            raise NormalError("this sample is not taken, for the normals were read with other software: " + "; ".join(decide))

    def room(self):
        size = sum(f.stat().st_size for f in Path(self.a.reads).glob("*.bam")) / GB
        if not size:
            raise NormalError("the folder of the sequencer's files holds no BAM file")
        need, free = size * self.rules["disk_factor"], free_gb(self.s["runs"])
        self.say(f"room: {size:.0f} GB from the sequencer, {need:.0f} GB for the run, {free:.0f} GB free")
        if free - need < self.rules["keep_free_gb"]:
            raise NormalError(f"the run would leave {free - need:.0f} GB free; {self.rules['keep_free_gb']} GB have to stay")

    def start(self):
        """The pipeline on this one sample. Its results are looked at later: here only its end counts."""
        at = self.out.parent
        if (at / "finished").is_file():
            return
        self.room()
        at.mkdir(parents=True, exist_ok=True)
        sheet = at / "sheet.csv"
        sheet.touch(mode=0o600)
        sheet.chmod(0o600)
        with open(sheet, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerows([SHEET, [self.name, Path(self.a.reads).resolve(), self.s["panel"], "", "", self.s["enrichment_md5"], "", self.a.sex]])
        (at / "run.config").write_text(RUN_CONFIG % self.a.threads, encoding="utf-8")
        command = ["nextflow", "-log", at / "nextflow.log", "run", REPO / "main.nf", "-c", at / "run.config", "--sample_sheet", sheet, "--outdir", self.out, "-w", at / "work",
                   "-ansi-log", "false", "--skip_report", *run_arguments(self.s["run_arguments"], self.a.threads), *(["-resume"] if (at / "work").is_dir() else [])]
        if hasattr(os, "sched_setaffinity"):
            command = ["taskset", "-c", f"0-{self.a.threads - 1}", *command]
        self.say("run: the pipeline starts; its words go to run.out beside its results")
        with open(at / "run.out", "w", encoding="utf-8") as out:
            running, full = subprocess.Popen([str(c) for c in command], stdout=out, stderr=subprocess.STDOUT, cwd=at), False
            while running.poll() is None:
                if not full and free_gb(at) < self.rules["keep_free_gb"]:
                    full = True
                    running.send_signal(signal.SIGTERM)
                time.sleep(20)
        if full or running.returncode:
            raise NormalError(f"the run was stopped: less than {self.rules['keep_free_gb']} GB were free" if full else f"the run ended with {running.returncode}: see run.out")
        (at / "finished").touch()

    def check(self):
        if self.done("checks.tsv"):
            return
        qc = self.out / f"t2t/qc/{self.name}"
        rows, against = depth_rows(table(qc / f"{self.name}.region_coverage.tsv"), self.rules)
        more, reasons = sex_rows(table(qc / f"{self.name}.sample_sex.tsv")[0], self.a.sex)
        rows, against = rows + more, against + reasons
        others = {}
        for r in table(self.normals / "normals_hg38.tsv"):
            if r["normal"] not in self.a.without:
                at = record_folder(self.normals, r)
                others[r["normal"]] = str(at / normal_record.HG38) if at else r["alignment"]
        for path in sorted(self.folder.parent.glob("normal_*/normals_hg38.tsv")):          # the other newcomers as well
            others.update({r["normal"]: r["alignment"] for r in table(path) if r["normal"] != self.number})
        r = self.rules
        sites, every = identity_sites(self.s, r), (str(self.bam["hg38"]), *others.values())
        with ProcessPoolExecutor(min(len(every), self.a.threads)) as pool:
            own, *theirs = pool.map(genotypes_of, every, [sites] * len(every), [identity_job(r)] * len(every))
        more, reasons = person_rows(own, dict(zip(others, theirs)), r)
        rows, against = rows + more, against + reasons
        for row in rows:
            self.say("check: " + ", ".join((row[0], row[1], row[3])))
        cnv_normals.write_table(self.folder / ("checks.tsv" if not against else "checks_not_passed.tsv"), {"normal": self.number}, CHECKS, rows)
        if against:
            raise NormalError("this sample is not taken: " + "; ".join(against))

    def count(self):
        _n, version = newest(self.normals, "copy_number")
        counts, depth = self.folder / f"normal_{self.number}.counts.tsv.gz", self.folder / f"normal_{self.number}.t2t.depth.tsv.gz"
        if not counts.is_file():
            run([sys.executable, REPO / "bin/cnv_count.py", "--bam", self.bam["t2t"], "--bins", version / "cnv_bins.tsv.gz", "--rules", REPO / "assets/cnv_normal_rules.tsv",
                 "--threads", self.a.threads, "--out", f"{counts}.part.gz"])
            os.replace(f"{counts}.part.gz", counts)
            self.say("count: the bins of the copy number")
        if not depth.is_file():
            make_depth(self.bam["t2t"], self.bed["t2t"], depth, self.a.threads)
            self.say("count: the bins of the gene-level step")

    def record(self):
        if (self.folder / "record" / normal_record.SUMS).is_file():
            return
        sites = identity_sites(self.s, self.rules)
        own = genotypes((str(self.bam["hg38"]), sites, *identity_job(self.rules)))
        make_record(self.s, self.number, self.a.sex, self.folder / "record", self.bam["t2t"], self.bam["hg38"], self.out, self.name, self.folder / f"normal_{self.number}.counts.tsv.gz",
                    self.folder / f"normal_{self.number}.t2t.depth.tsv.gz", sites, own, table(self.folder / "basecalling.tsv")[0], self.a.threads, self.say)

    def row(self):
        for name, rows in rows_of_record(self.number, self.a.sex, self.folder / "record").items():
            cnv_normals.write_table(self.folder / name, {}, ROWS[name], rows)
        self.say(f"row: normal {self.number} is ready for the next version (normals.py version --add {self.number})")
        self.say(f"no later step reads its alignments ({sum(p.stat().st_size for p in self.bam.values()) / GB:.0f} GB) nor the work folder of the run. Nothing was deleted")

    def all(self):
        if any(r["normal"] == self.number and self.number not in self.a.without for r in table(self.normals / "normals_hg38.tsv")):
            raise NormalError(f"there is a normal {self.number} already")
        self.folder.mkdir(parents=True, exist_ok=True)
        self.basecalled()
        if not self.a.results:
            self.software()
            self.start()
        self.software(after=True)
        for step in (self.check, self.count, self.record, self.row):
            step()


def make_depth(bam, bed, out, threads):
    bins = Path(f"{out}.bins.tsv")
    run([sys.executable, REPO / "bin/panel_depth.py", "bins", "--panel-bed", bed, "--binsize", GENE_CNV[1], "--out", bins])
    run([sys.executable, REPO / "bin/panel_depth.py", "count", "--bam", bam, "--bins", bins, "--min-mapq", GENE_CNV[3], "--threads", threads, "--out", f"{out}.part.gz"])
    os.replace(f"{out}.part.gz", out)
    bins.unlink()


# ------------------------------------------------------------- the next version

def md5_of(path):
    return hashlib.md5(Path(path).read_bytes()).hexdigest()


def sums(folder, names):
    (folder / "MD5SUMS.txt").write_text("".join(f"{md5_of(folder / n)}  {n}\n" for n in names), encoding="utf-8")
    return md5_of(folder / "MD5SUMS.txt")[:8]


def places(path):
    """{the place of a row of a list: what it says of it}"""
    rows, out = table(path), {}
    if rows:
        said = next((c for c in ("class", "said") if c in rows[0]), None)
        keys = [c for c in rows[0] if c not in ("seen_in", "read_in", "said", "class", "counts", "proposal")]
        out = {tuple(r[k] for k in keys[:6]): r[said] if said else "" for r in rows}
    return out


def changes(old, new):
    """What one list has that the other has not: (rows before, rows now, come, gone, of another class)."""
    a, b = places(old) if old and Path(old).is_file() else {}, places(new)
    return len(a), len(b), len(set(b) - set(a)), len(set(a) - set(b)), sum(a[k] != b[k] for k in set(a) & set(b))


def same_records(folders, now):
    """Stops where a record was made by other values than those of now, or than the other records."""
    heads = [normal_record.head_of(f) for f in folders]
    for head in heads:
        against = normal_record.differences(head, dict(heads[0], **{k: str(v) for k, v in now.items()}))
        if against:
            raise NormalError(f"the record of normal {head.get('normal')} cannot be used beside the others: {'; '.join(against)}. It has to be made again")


def count_names(numbers):
    return [f"normal_{n}.site_counts.npz" for n in numbers]


def one_allele_version(old, new, rows, records, s, threads):
    """The stretches with one allele of every normal (bin/one_allele.py). A normal is counted once; the next version copies its counts."""
    part, tool, rules = Path(f"{new}.part"), REPO / "bin/one_allele.py", REPO / "assets/one_allele_rules.tsv"
    numbers, same = [r["number"] for r in rows], ("--sites", s["one_allele_sites"], "--rules", rules)
    part.mkdir(parents=True)
    for n, name in zip(numbers, count_names(numbers)):
        if old and (old / name).is_file():
            shutil.copyfile(old / name, part / name)
        else:
            run([sys.executable, tool, "count", "--bam", records[n] / normal_record.HG38, "--reference", s["reference_hg38"], "--threads", threads, *same, "--out", part / name])
    women = [str(at) for at, r in enumerate(rows, 1) if r["sex"] == "female"]
    run([sys.executable, tool, "normals", "--counts", *[part / name for name in count_names(numbers)], "--women", *women, *same, "--out", part / "normals_one_allele.tsv"])
    sums(part, sorted(p.name for p in part.iterdir() if p.is_file()))
    os.replace(part, new)
    return md5_of(new / "normals_one_allele.tsv")[:8]


def next_version(a, s):
    normals, rules = Path(s["normals_folder"]), REPO / "assets"
    (was, old), (lists_was, old_lists) = newest(normals, "copy_number"), newest(normals, "lists")
    beside = a.beside or normals
    new, new_lists = beside / f"copy_number_v{was + 1}", beside / f"lists_v{lists_was + 1}"
    alone_was, old_alone = newest(normals, "one_allele")
    new_alone = beside / f"one_allele_v{alone_was + 1}"
    for f in (new, new_lists, new_alone):
        if f.exists():
            raise NormalError(f"{f.name} is there already")
    tables = {name: normals / (name if was == 1 else f"{Path(name).stem}_v{was}.tsv") for name in VERSIONED}
    held = {name: table(p) for name, p in tables.items()}
    held["normals_cnv.tsv"] = table(old / "normals_cnv.tsv")
    there = [r["normal"] for r in held["normals_hg38.tsv"]]
    given = {}
    if a.from_alignments:
        results = {r["normal"]: (r["results"], r["name"]) for r in table(normals / "results.tsv")}
        depths = {n: normals / "gene_level" / f"normal_{n}.t2t.depth.tsv.gz" for n in there}
    else:
        results, depths = {}, {}
        for row in list(held["normals_hg38.tsv"]):
            number, at = row["normal"], record_folder(normals, row)
            if at is None:
                raise NormalError(f"normal {number} has no record: normals.py record --number {number} first")
            of_it = rows_of_record(number, "", at)
            for name in ("normals_hg38.tsv", "normals_t2t.tsv"):
                held[name] = [dict(zip(ROWS[name], of_it[name][0])) if r["normal"] == number else r for r in held[name]]
            results[number], depths[number] = of_it["results.tsv"][0][1:], at / "depth.tsv.gz"
    for number in a.add:
        at = Path(s["newcomers"]) / f"normal_{number}"
        if not (at / "checks.tsv").is_file() or not (at / "results.tsv").is_file():
            raise NormalError(f"normal {number} has not passed: normals.py add first")
        if number in there:
            raise NormalError(f"there is a normal {number} already")
        for name in held:
            held[name] += table(at / name)
        results[number] = tuple(table(at / "results.tsv")[0][k] for k in ("results", "name"))
        depths[number] = at / "record/depth.tsv.gz"
        given[number] = at / "record/counts.tsv.gz"
    if not a.from_alignments:
        same_records([Path(r["alignment"]).parent for r in held["normals_hg38.tsv"]], head_now(s))
    numbers = [r["number"] for r in held["normals_cnv.tsv"]]
    part, threads = Path(f"{new}.part"), a.threads
    work = part / "work"
    work.mkdir(parents=True)
    # ---- the counts and the rows
    for name in ("cnv_bins.tsv.gz", "cnv_exons.tsv.gz"):
        shutil.copyfile(old / name, part / name)
    for r in held["normals_cnv.tsv"]:
        shutil.copyfile(given.get(r["number"], old / r["counts"]), part / r["counts"])
    key = cnv_normals.content_sha256(part / "cnv_bins.tsv.gz")
    cnv_normals.write_table(part / "normals_cnv.tsv", {cnv_normals.KEY: key}, ROWS["normals_cnv.tsv"], [[r[c] for c in ROWS["normals_cnv.tsv"]] for r in held["normals_cnv.tsv"]])
    paths = {}
    for name in VERSIONED:
        paths[name] = beside / f"{Path(name).stem}_v{was + 1}.tsv"
        cnv_normals.write_table(paths[name], {}, ROWS[name], [[r[c] for c in ROWS[name]] for r in held[name]])
    # ---- each normal against the others, and the limits
    at_once = max(1, min(len(numbers), threads // 8))

    def against_others(r):
        run([sys.executable, REPO / "bin/cnv_pool.py", "--sample", f"normal_{r['number']}", "--counts", part / r["counts"], "--sex", r["sex"], "--bins", part / "cnv_bins.tsv.gz",
             "--normals", part / "normals_cnv.tsv", "--reference", s["reference_t2t"], "--rules", rules / "cnv_normal_rules.tsv", "--threads", threads // at_once, "--out-prefix", work / r["number"]])
    with ThreadPoolExecutor(at_once) as pool:
        list(pool.map(against_others, held["normals_cnv.tsv"]))
    of = {n: Path(results[n][0]) for n in numbers}
    junctions = {n: of[n] / f"t2t/fusions/{results[n][1]}.leukemia_annotated.tsv" for n in numbers}
    print(run([sys.executable, REPO / "bin/derive_cnv_limits.py", "--bins", part / "cnv_bins.tsv.gz", "--exons", part / "cnv_exons.tsv.gz", "--rules", rules / "cnv_normal_rules.tsv",
               *[x for n in numbers for x in ("--normal", work / n, "none", junctions[n])], "--out", part / "cnv_limits.tsv"]).strip())
    # ---- the gene-level step: the regions that read low in the normals
    regions = []
    for n in numbers:
        qc = of[n] / f"t2t/qc/{results[n][1]}/{results[n][1]}"
        (work / "genes").mkdir(exist_ok=True)
        run([sys.executable, REPO / "bin/call_gene_cnv.py", "--depth", depths[n], "--panel-bed", f"{s['files']}_t2t_chr.bed", "--sample", results[n][1], "--out-prefix", work / "genes" / n, "--gff", s["gff_t2t"],
             *[x for m in numbers if m != n for x in ("--reference-depth", depths[m])], "--rules-table", rules / "gene_cnv_rules.tsv",
             "--reference-transcripts", f"{s['files']}_gene_transcripts.tsv", "--sex-table", f"{qc}.sample_sex.tsv", "--sex-reference", "t2t", "--xy-window-table", f"{qc}.xy_window_qc.tsv", *GENE_CNV])
        regions += ["--region-table", n, work / "genes" / f"{n}.gene_cnv.tsv"]
    # ---- the lists
    hotspots = [x for one in s["hotspots"].split("|") for x in ("--hotspots", *one.split("=", 1))]
    run([sys.executable, REPO / "bin/derive_normal_lists.py", "--panel", s["panel"], *[x for n in numbers for x in ("--normal", n, *results[n])], *regions, *hotspots,
         "--normals-t2t", paths["normals_t2t.tsv"], "--normals-hg38", paths["normals_hg38.tsv"], "--reference-hg38", s["reference_hg38"], "--genes-t2t", f"{s['files']}_t2t_genes_chr.bed",
         "--genes-hg38", f"{s['files']}_hg38_genes_chr.bed", "--receptor-loci", s["receptor_loci"], "--regions", rules / "hotspot_regions.tsv", "--transcripts", rules / "transcript_exons_hg38.tsv.gz",
         "--blacklist", rules / "small_variant_blacklist.tsv", "--rules", rules / "normal_list_rules.tsv", "--read-rules", rules / "normal_read_rules.tsv", "--fact-rules", rules / "alignment_fact_rules.tsv",
         "--evidence-rules", rules / "al_evidence_rules.tsv", "--threads", threads, "--output-dir", new_lists])
    # ---- the stretches with one allele
    alone = None
    if s.get("one_allele_sites") and not a.from_alignments:
        records = {r["normal"]: Path(r["alignment"]).parent for r in held["normals_hg38.tsv"]}
        alone = one_allele_version(old_alone, new_alone, held["normals_cnv.tsv"], records, s, threads)
    # ---- what changed
    before, now = ({r["limit"]: r["value"] for r in table(f / "cnv_limits.tsv")} for f in (old, part))
    said = [f"Version {was + 1} of the normals, {datetime.date.today().isoformat()}: {len(numbers)} normals, {sum(r['sex'] == 'male' for r in held['normals_cnv.tsv'])} of them men.",
            f"New: {', '.join(a.add) or 'none'}.", "", "limit\tbefore\tnow"] + [f"{k}\t{before.get(k, 'none')}\t{v}" for k, v in now.items()]
    said += ["", "list\trows before\trows now\tcome\tgone\tof another class"]
    for path in sorted(new_lists.glob("*.tsv")):
        said.append("\t".join([path.stem, *map(str, changes(old_lists / path.name if old_lists else None, path))]))
    (part / "CHANGES.txt").write_text("\n".join(said) + "\n", encoding="utf-8")
    shutil.rmtree(work)
    key_cnv = sums(part, sorted(p.name for p in part.iterdir() if p.is_file()))
    os.replace(part, new)
    print("\n".join(said))
    print(f"\nfor nextflow.config, after the laboratory has read this:\n    normals_hg38     = '{paths['normals_hg38.tsv']}'\n    normals_hg38_md5 = '{md5_of(paths['normals_hg38.tsv'])[:8]}'\n"
          f"    normal_lists     = '{new_lists}'\n    normal_lists_md5 = '{md5_of(new_lists / 'MD5SUMS.txt')[:8]}'\n    cnv_normals      = '{new}'\n    cnv_normals_md5  = '{key_cnv}'\n"
          f"    normals_basecalling     = '{paths['basecalling.tsv']}'\n    normals_basecalling_md5 = '{md5_of(paths['basecalling.tsv'])[:8]}'"
          + (f"\n    one_allele_normals      = '{new_alone / 'normals_one_allele.tsv'}'\n    one_allele_normals_md5  = '{alone}'" if alone else ""))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="what", required=True)
    n = sub.add_parser("add")
    n.add_argument("--number", required=True, type=int)
    n.add_argument("--sex", required=True, choices=("female", "male"), help="as the laboratory knows it")
    n.add_argument("--reads", type=Path, required=True, help="the folder with the sequencer's BAM files; it is only read")
    n.add_argument("--results", nargs=2, metavar=("FOLDER", "NAME"), help="the results of a run that is there, and the name of the sample in them")
    n.add_argument("--t2t-alignment", type=Path, help="with --results: the alignment to T2T, where it lies elsewhere")
    n.add_argument("--without", action="append", default=[], metavar="NUMBER", help="for a trial: as if this normal were not there")
    v = sub.add_parser("version")
    v.add_argument("--add", action="append", default=[], metavar="NUMBER")
    v.add_argument("--from-alignments", action="store_true", help="for a comparison: read the alignments the rows name, and no record")
    v.add_argument("--beside", type=Path, metavar="FOLDER", help="for a comparison: write the version into this folder")
    o = sub.add_parser("record")
    o.add_argument("--number", required=True, type=int)
    for p in (n, v, o):
        p.add_argument("--settings", required=True, type=Path)
        p.add_argument("--threads", type=int, default=48)
    a = ap.parse_args(argv)
    settings = read_settings(a.settings)
    os.environ["PATH"] = os.pathsep.join([settings["tools"], str(REPO / "bin"), os.environ.get("PATH", "")])
    if a.what != "add":
        (next_version if a.what == "version" else record_of_a_normal)(a, settings)
        return 0
    Newcomer(a, settings, cnv_normals.read_rules(REPO / "assets/normal_admission_rules.tsv", RULES)).all()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (NormalError, normal_reads.ReadError, cnv_normals.CnvError, OSError) as exc:
        sys.exit(f"ERROR: {exc}")
