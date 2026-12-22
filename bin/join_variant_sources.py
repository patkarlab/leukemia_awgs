#!/usr/bin/env python3
"""
join_variant_sources.py

Joins reference files (population frequencies, clinical classifications) to
every row of a sites VCF by exact allele: chromosome, position, reference
allele and alternate allele must all be equal. A record of the source at the
same position with another allele is not carried. Nothing is removed.

Which sources exist, which of their columns are carried and under which
prefix is read from the sources table (assets/variant_sources.tsv); the file
of each source is given on the command line. Beside each file a VERSION.tsv
(key<TAB>value lines; keys 'version' and 'downloaded' are required) states
what the file is; both values are written into the output header.

A source that is an extract over regions names them in its VERSION.tsv (key
'regions', a BED beside the file). Rows inside those regions get the flag
<prefix>_COVERED; a row without the flag was not looked up, and must not be
read as absent from the source.

Self-test (--selftest N, run before the join; the step fails if it fails)
--------------------------------------------------------------------------
From each source, records are sampled over the regions of --selftest-regions:
up to N single-nucleotide changes, N insertions, N deletions, N other
substitutions and N alleles of positions that carry several alleles. They are
written as a sites file without annotation and joined by the same code as the
real input. Every sampled record must come back with the source's own values
in every carried column. For every sampled single-nucleotide change an allele
the source does not list at that position is added; it must come back with
nothing. Where a class is short of N records the sample is drawn again from
windows twenty times as long.

A site column that holds several values (a FILTER of "a;b") is carried
comma-joined ("a,b").

No source, gene or sample is named in this script.
"""
from __future__ import annotations

import argparse
import gzip
import math
import subprocess
import sys
import tempfile
from collections import OrderedDict, defaultdict
from pathlib import Path

__version__ = "0.1.0"


class JoinError(Exception):
    pass


def load_sources(path):
    out = OrderedDict()
    rows = [ln.rstrip("\n") for ln in open(path) if ln.strip() and not ln.startswith("#")]
    header = rows[0].split("\t")
    for need in ("source", "prefix", "site_columns", "fields", "present_by"):
        if need not in header:
            raise JoinError(f"{path}: column '{need}' missing")
    for ln in rows[1:]:
        r = dict(zip(header, [x.strip() for x in ln.split("\t")]))
        site = [x for x in r["site_columns"].split(",") if x]
        fields = [x for x in r["fields"].split(",") if x]
        if set(site) - {"ID", "FILTER"}:
            raise JoinError(f"{path}: site_columns may hold ID and FILTER only: {r['source']}")
        if r["present_by"] not in site + fields:
            raise JoinError(f"{path}: present_by of {r['source']} is not a carried column")
        if r["source"] in out or r["prefix"] in {s["prefix"] for s in out.values()}:
            raise JoinError(f"{path}: source or prefix listed twice: {r['source']}")
        out[r["source"]] = {"prefix": r["prefix"], "site": site, "fields": fields,
                            "present_by": r["present_by"]}
    return out


def read_version(vcf):
    path = Path(vcf).resolve().parent / "VERSION.tsv"
    if not path.is_file():
        raise JoinError(f"no VERSION.tsv beside {vcf}")
    kv = {}
    for ln in open(path):
        if "\t" in ln:
            k, v = ln.rstrip("\n").split("\t", 1)
            kv[k.strip()] = v.strip()
    for need in ("version", "downloaded"):
        if not kv.get(need):
            raise JoinError(f"{path}: '{need}' missing")
    return kv


def columns_arg(spec):
    p = spec["prefix"]
    cols = [f"INFO/{p}_{c}:={c}" for c in spec["site"]]
    cols += [f"INFO/{p}_{f}:=INFO/{f}" for f in spec["fields"]]
    return ",".join(cols)


def source_tags(bcftools, vcf):
    head = subprocess.run([bcftools, "view", "-h", str(vcf)], capture_output=True, text=True, check=True).stdout
    return {ln.split("ID=", 1)[1].split(",", 1)[0] for ln in head.splitlines() if ln.startswith("##INFO=<ID=")}


def join(bcftools, in_vcf, out_vcf, sources, files, extra_header=()):
    """Chain one exact-allele annotation per source; write bgzip + index."""
    current = str(in_vcf)
    tmp = []
    for i, (name, spec) in enumerate(sources.items()):
        missing = [f for f in spec["fields"] if f not in source_tags(bcftools, files[name])]
        if missing:
            raise JoinError(f"{name}: the file has no INFO tag {', '.join(missing)}")
        step = f"{out_vcf}.step{i}.vcf.gz"
        hdr = f"{out_vcf}.step{i}.hdr"
        with open(hdr, "w") as fh:
            for c in spec["site"]:
                fh.write(f'##INFO=<ID={spec["prefix"]}_{c},Number=1,Type=String,'
                         f'Description="{name}: {c} of the record with this exact allele">\n')
            if i == 0:
                for line in extra_header:
                    fh.write(line + "\n")
        p = subprocess.run([bcftools, "annotate", "-a", str(files[name]), "-h", hdr,
                            "-c", columns_arg(spec), "-Oz", "-o", step, current],
                           capture_output=True, text=True)
        if p.returncode != 0:
            raise JoinError(f"bcftools annotate failed for {name}: {p.stderr[-500:]}")
        subprocess.run([bcftools, "index", "-f", "-t", step], check=True)
        tmp += [step, step + ".tbi", hdr]
        current = step
        regions = read_version(files[name]).get("regions")
        if regions:
            bed = Path(files[name]).resolve().parent / regions
            if not bed.is_file():
                raise JoinError(f"{name}: regions file {bed} not found")
            cov = f"{out_vcf}.step{i}.cov.vcf.gz"
            tab = f"{out_vcf}.step{i}.regions.tsv.gz"
            tag = f"{spec['prefix']}_COVERED"
            with open(hdr, "w") as fh:
                fh.write(f'##INFO=<ID={tag},Number=0,Type=Flag,Description="{name}: the position '
                         f'lies inside the regions of the extract ({regions}); without this flag '
                         f'the row was not looked up">\n')
            lines = sorted((ln.split("\t")[:3] for ln in open(bed) if ln.strip() and not ln.startswith("#")),
                           key=lambda f: (f[0], int(f[1])))
            with open(tab[:-3], "w") as fh:
                for c, a, b in lines:
                    fh.write(f"{c}\t{int(a) + 1}\t{int(b)}\n")
            subprocess.run(["bgzip", "-f", tab[:-3]], check=True)
            subprocess.run(["tabix", "-f", "-s", "1", "-b", "2", "-e", "3", tab], check=True)
            p = subprocess.run([bcftools, "annotate", "-a", tab, "-c", "CHROM,FROM,TO", "-h", hdr,
                                "-m", f"+{tag}", "-Oz", "-o", cov, current],
                               capture_output=True, text=True)
            if p.returncode != 0:
                raise JoinError(f"bcftools annotate (regions) failed for {name}: {p.stderr[-500:]}")
            subprocess.run([bcftools, "index", "-f", "-t", cov], check=True)
            tmp += [cov, cov + ".tbi", tab, tab + ".tbi"]
            current = cov
    Path(current).replace(out_vcf)
    Path(current + ".tbi").replace(str(out_vcf) + ".tbi")
    for f in tmp:
        Path(f).unlink(missing_ok=True)


def kind(ref, alt):
    if len(ref) == 1 and len(alt) == 1:
        return "single_nucleotide"
    if len(ref) == 1 and len(alt) > 1 and alt[0] == ref:
        return "insertion"
    if len(alt) == 1 and len(ref) > 1 and ref[0] == alt:
        return "deletion"
    return "other_substitution"


def same(a, b):
    # a site column holding several values (FILTER "a;b") is carried
    # comma-joined: a semicolon cannot sit inside an INFO value
    if a == b or a == b.replace(";", ","):
        return True
    try:
        return math.isclose(float(a), float(b), rel_tol=1e-5, abs_tol=1e-12)
    except ValueError:
        return False


def sample_source(bcftools, vcf, spec, regions, n, window):
    """Up to n records per class from the first `window` bp of each region."""
    fmt = "%CHROM\t%POS\t%REF\t%ALT" + "".join(f"\t%{c}" for c in spec["site"]) + \
          "".join(f"\t%INFO/{f}" for f in spec["fields"]) + "\n"
    names = spec["site"] + spec["fields"]
    pool = defaultdict(list)
    at_pos = defaultdict(list)
    for chrom, start, end in regions:
        reg = f"{chrom}:{start + 1}-{min(end, start + window)}"
        out = subprocess.run([bcftools, "query", "-r", reg, "-f", fmt, str(vcf)],
                             capture_output=True, text=True)
        if out.returncode != 0:
            raise JoinError(f"bcftools query failed on {vcf} {reg}: {out.stderr[-300:]}")
        for line in out.stdout.splitlines():
            f = line.split("\t")
            if "," in f[3] or f[3] in (".", "*") or not set(f[2] + f[3]) <= set("ACGTN"):
                continue
            rec = (f[0], int(f[1]), f[2], f[3], dict(zip(names, f[4:])))
            pool[kind(f[2], f[3])].append(rec)
            at_pos[(f[0], int(f[1]))].append(rec)
    for recs in at_pos.values():
        if len(recs) > 1:
            pool["position_with_several_alleles"] += recs
    chosen = OrderedDict()
    for k in ("single_nucleotide", "insertion", "deletion", "other_substitution",
              "position_with_several_alleles"):
        recs = pool.get(k, [])
        stride = max(1, len(recs) // n) if n else 1
        chosen[k] = recs[::stride][:n]
    listed = {(c, p): {r[3] for r in recs} for (c, p), recs in at_pos.items()}
    return chosen, listed


def selftest(bcftools, sources, files, regions, n, window, workdir, contigs):
    report = []
    ok = True
    for name, spec in sources.items():
        chosen, listed = sample_source(bcftools, files[name], spec, regions, n, window)
        if any(len(chosen[k]) < n for k in ("single_nucleotide", "insertion", "deletion")):
            chosen, listed = sample_source(bcftools, files[name], spec, regions, n, window * 20)
        truth = {}
        negatives = set()
        for k, recs in chosen.items():
            for c, p, ref, alt, vals in recs:
                truth[(c, p, ref, alt)] = (k, vals)
                if k == "single_nucleotide":
                    for other in "ACGT":
                        if other != ref and other not in listed[(c, p)]:
                            negatives.add((c, p, ref, other))
                            break
        if not truth:
            raise JoinError(f"self-test: no record of {name} in the regions given")
        order = {c: i for i, c in enumerate(contigs)}
        test = Path(workdir) / f"selftest.{spec['prefix']}.vcf"
        with open(test, "w") as fh:
            fh.write("##fileformat=VCFv4.2\n")
            for c in contigs:
                fh.write(f"##contig=<ID={c}>\n")
            fh.write("#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\n")
            for c, p, ref, alt in sorted(set(truth) | negatives,
                                         key=lambda k: (order.get(k[0], 1e9), k[1], k[2], k[3])):
                fh.write(f"{c}\t{p}\t.\t{ref}\t{alt}\t.\t.\t.\n")
        gz = str(test) + ".gz"
        subprocess.run([bcftools, "view", "-Oz", "-o", gz, str(test)], check=True)
        subprocess.run([bcftools, "index", "-f", "-t", gz], check=True)
        joined = str(test) + ".joined.vcf.gz"
        join(bcftools, gz, joined, OrderedDict([(name, spec)]), files)
        got = {}
        with gzip.open(joined, "rt") as fh:
            for line in fh:
                if line.startswith("#"):
                    continue
                f = line.rstrip("\n").split("\t")
                info = dict(kv.split("=", 1) for kv in f[7].split(";") if "=" in kv)
                got[(f[0], int(f[1]), f[3], f[4])] = info
        p = spec["prefix"]
        counts = defaultdict(lambda: [0, 0])
        examples = []
        for key, (k, vals) in truth.items():
            info = got.get(key, {})
            good = all(same(info.get(f"{p}_{col}", "."), v) for col, v in vals.items())
            counts[k][0] += 1
            counts[k][1] += good
            if not good and len(examples) < 2:
                examples.append(f"{key}: expected {vals}, got "
                                f"{ {c: info.get(f'{p}_{c}', '.') for c in vals} }")
        neg_bad = [k for k in negatives if any(x.startswith(p + "_") for x in got.get(k, {}))]
        for k, (total, good) in counts.items():
            report.append((name, k, total, good))
            ok = ok and total == good
        report.append((name, "allele_not_in_source_returns_nothing", len(negatives),
                       len(negatives) - len(neg_bad)))
        ok = ok and not neg_bad
        for e in examples:
            sys.stderr.write(f"self-test {name}: {e}\n")
        for f in (test, gz, gz + ".tbi", joined, joined + ".tbi"):
            Path(f).unlink(missing_ok=True)
    return ok, report


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--in-vcf", type=Path)
    ap.add_argument("--out-vcf", type=Path)
    ap.add_argument("--sources-table", required=True, type=Path)
    ap.add_argument("--source", action="append", required=True, metavar="NAME=VCF")
    ap.add_argument("--selftest", type=int, default=0, metavar="N",
                    help="records per class and source; 0 = no self-test")
    ap.add_argument("--selftest-regions", type=Path, help="BED of regions to sample from")
    ap.add_argument("--selftest-window", type=int, default=20000)
    ap.add_argument("--selftest-every", type=int, default=10,
                    help="use every n-th region of the BED")
    ap.add_argument("--selftest-report", type=Path)
    ap.add_argument("--bcftools", default="bcftools")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)
    try:
        table = load_sources(args.sources_table)
        files = {}
        for item in args.source:
            name, _, vcf = item.partition("=")
            if name not in table:
                raise JoinError(f"source '{name}' is not in {args.sources_table}")
            if not Path(vcf).is_file():
                raise JoinError(f"no such file: {vcf}")
            files[name] = vcf
        sources = OrderedDict((n, s) for n, s in table.items() if n in files)
        versions = {n: read_version(files[n]) for n in sources}
        if args.selftest:
            if not args.selftest_regions:
                raise JoinError("--selftest needs --selftest-regions")
            regions, contigs = [], []
            for i, ln in enumerate(l for l in open(args.selftest_regions) if l.strip() and not l.startswith("#")):
                f = ln.split("\t")
                if f[0] not in contigs:
                    contigs.append(f[0])
                if i % args.selftest_every == 0:
                    regions.append((f[0], int(f[1]), int(f[2])))
            base = (args.selftest_report or args.out_vcf or Path(".")).resolve().parent
            with tempfile.TemporaryDirectory(dir=base, prefix="selftest_") as work:
                ok, report = selftest(args.bcftools, sources, files, regions, args.selftest,
                                      args.selftest_window, work, contigs)
            lines = ["source\tclass\tsampled\treturned_own_values"] + \
                    [f"{a}\t{b}\t{c}\t{d}" for a, b, c, d in report]
            if args.selftest_report:
                args.selftest_report.write_text("\n".join(lines) + "\n")
            sys.stderr.write("\n".join(lines) + "\n")
            if not ok:
                raise JoinError("self-test failed: a sampled record did not return its own values")
        if args.in_vcf:
            if not args.out_vcf:
                raise JoinError("--in-vcf needs --out-vcf")
            extra = [f"##variant_source=<ID={n},prefix={sources[n]['prefix']},"
                     f"version=\"{v['version'].replace(chr(34), '')}\","
                     f"downloaded=\"{v['downloaded']}\","
                     f"selftest=\"{'passed' if args.selftest else 'not run'}\">"
                     for n, v in versions.items()]
            join(args.bcftools, args.in_vcf, args.out_vcf, sources, files, extra)
    except (JoinError, subprocess.CalledProcessError) as exc:
        sys.stderr.write(f"join_variant_sources: {exc}\n")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
