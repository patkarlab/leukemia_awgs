#!/usr/bin/env python3
"""
join_adjacent_variants.py

Join single-base variants that lie next to each other on the same molecules
into one record, so that the change is annotated as the one change it is.

Two single-base variants in one codon are one protein change, not two. The
callers write them as two records. This step reads the union of the callers'
records and, for neighbours, asks the reads whether the alternate bases lie
on the same molecules.

Candidates (as in the targeted pipeline)
----------------------------------------
Records with a one-base reference and a one-base alternate allele, in the
order of the reference. Consecutive records on one chromosome whose
positions differ by at most `mnv position_difference_max` (next to each
other, or with one base between them) form a run; a second record at the
same position starts a new run. Runs of two or more records are candidates.

Evidence: the reads
-------------------
Every read that covers all positions of the candidate is read at each of
them. The candidate is joined when
  - at least `mnv reads_with_all_min` reads carry every alternate base, and
  - of the reads that carry the rarer alternate base, at least the share
    `mnv share_of_rarer_min` carries the others too,
  - every reference base of the records agrees with the reference, and
  - at least one caller calls every record of the candidate (the joined
    record takes the callers common to all, so without one it would be a
    record that no caller calls; the candidate is then left as it is and
    listed in the table with its reads).
The bases between the records (the gap) are not compared: a read with every
alternate base counts whatever it reads between them.

Two more kinds of evidence are written when present. Neither is needed and
neither is enough:
  CALLER_MNV   a caller wrote the joined allele itself as one record;
  PHASE_SET    every record of the candidate is in the phased call file with
               the same phase set and on the same side.
The evidence of a joined record reads, for example,
"READS(18_of_19)|PHASE_SET": 18 reads carry every alternate base, of 19 that
carry the rarer one.

A run of more than two records is tried whole first. If the whole run is
not joined, its parts are tried from the longest to pairs, from the left; a
record that is already part of a joined record is not used again.

What is written
---------------
--out-vcf    the records of the input in their order; a joined record
             stands before its first component. INFO of a joined record:
               MNV_OF        positions of its components
               MNV_EVIDENCE  as above
               MNV_READS     reads with every alternate base, reads with the
                             rarer one, reads covering every position
               CALLERS, CALLED_BY, N_CALLED: the callers common to all
               components; each such caller's own fields are those of the
               component in which that caller reads the lowest allele
               fraction.
             INFO of a component: MNV_PARENT=<chrom>:<pos>:<ref>:<alt>.
             When a caller wrote the joined allele itself, that record
             becomes the joined record and keeps its own fields.
--out-table  every candidate that was tried, joined or not, with its reads
             and the reason. No empty cell.

Thresholds are rows of the rules table; no caller is named here.
"""

import argparse
import gzip
import sys
from collections import OrderedDict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from small_variant_assets import AssetError, Rules, read_table  # noqa: E402

__version__ = "0.1.0"

BASES = set("ACGT")
TABLE_COLUMNS = ["sample", "chrom", "start", "end", "positions", "ref", "alt",
                 "components", "reads_covering", "reads_with_each",
                 "reads_with_all", "reads_with_rarer", "share_of_rarer",
                 "caller_wrote_it", "phase_set", "callers_common", "joined",
                 "evidence", "reason"]
NEW_INFO = [
    '##INFO=<ID=MNV_OF,Number=.,Type=Integer,Description="Positions of the '
    'single-base records joined into this record">\n',
    '##INFO=<ID=MNV_EVIDENCE,Number=1,Type=String,Description="Evidence that '
    'the joined bases lie on the same molecules: READS(reads with every '
    'alternate base, of the reads with the rarer one), CALLER_MNV, '
    'PHASE_SET">\n',
    '##INFO=<ID=MNV_READS,Number=3,Type=Integer,Description="Reads with '
    'every alternate base, reads with the rarer alternate base, reads '
    'covering every position">\n',
    '##INFO=<ID=MNV_PARENT,Number=1,Type=String,Description="This record is '
    'a component of the joined record chrom:pos:ref:alt">\n',
]


class JoinError(Exception):
    pass


def opener(path):
    path = str(path)
    return gzip.open(path, "rt") if path.endswith(".gz") else open(path)


def parse_info(text):
    info = OrderedDict()
    if text in ("", "."):
        return info
    for part in text.split(";"):
        if not part:
            continue
        key, equals, value = part.partition("=")
        info[key] = value if equals else None
    return info


def format_info(info):
    if not info:
        return "."
    return ";".join(k if v is None else "%s=%s" % (k, v) for k, v in info.items())


def read_vcf(path):
    """(header lines, records). A record is a dict with its columns."""
    header, records = [], []
    with opener(path) as handle:
        for line in handle:
            if line.startswith("#"):
                header.append(line)
                continue
            cols = line.rstrip("\n").split("\t")
            if len(cols) < 8:
                raise JoinError("%s: a record with %d columns" % (path, len(cols)))
            records.append({
                "chrom": cols[0], "pos": int(cols[1]), "ref": cols[3].upper(),
                "alt": cols[4].upper(), "cols": cols, "info": parse_info(cols[7]),
                "used": False,
            })
    if not any(line.startswith("#CHROM") for line in header):
        raise JoinError("%s has no header line" % path)
    return header, records


def is_single_base(record):
    return (len(record["ref"]) == 1 and len(record["alt"]) == 1
            and record["ref"] in BASES and record["alt"] in BASES)


def find_runs(records, difference_max):
    """Runs of neighbouring single-base records, as the targeted pipeline
    finds them: in the order of the file's chromosomes, then by position."""
    order = {}
    for record in records:
        order.setdefault(record["chrom"], len(order))
    singles = sorted((r for r in records if is_single_base(r)),
                     key=lambda r: (order[r["chrom"]], r["pos"]))
    runs, current = [], []
    for record in singles:
        if current and record["chrom"] == current[-1]["chrom"] \
                and 0 < record["pos"] - current[-1]["pos"] <= difference_max:
            current.append(record)
        else:
            if len(current) >= 2:
                runs.append(current)
            current = [record]
    if len(current) >= 2:
        runs.append(current)
    return runs


def windows(run):
    """The whole run, then its parts from the longest to pairs, from the
    left."""
    for length in range(len(run), 1, -1):
        for first in range(0, len(run) - length + 1):
            yield run[first:first + length]


def bases_of_reads(bam, chrom, positions):
    """{read name: {position: base}} for the reads at the positions. A
    deleted or skipped base reads "-"."""
    wanted = set(positions)
    per_read = {}
    for column in bam.pileup(chrom, min(positions) - 1, max(positions),
                             truncate=True, stepper="all", min_base_quality=0,
                             ignore_orphans=False, ignore_overlaps=False,
                             max_depth=1000000):
        position = column.reference_pos + 1
        if position not in wanted:
            continue
        names = column.get_query_names()
        bases = column.get_query_sequences(mark_matches=False, mark_ends=False,
                                           add_indels=False)
        for name, base in zip(names, bases):
            base = base.upper()
            per_read.setdefault(name, {})[position] = base if base in BASES else "-"
    return per_read


def count_reads(per_read, window):
    """(covering, with each alternate base, with all) among the reads that
    cover every position of the window."""
    positions = [r["pos"] for r in window]
    covering, with_all = 0, 0
    with_each = [0] * len(window)
    for bases in per_read.values():
        if any(p not in bases for p in positions):
            continue
        covering += 1
        carried = [bases[r["pos"]] == r["alt"] for r in window]
        for i, has in enumerate(carried):
            with_each[i] += has
        with_all += all(carried)
    return covering, with_each, with_all


def split_list(info, key):
    value = info.get(key)
    return [v for v in (value or "").split(",") if v and v != "."]


def lowest_fraction_component(window, prefix):
    """The component in which one caller reads the lowest allele fraction;
    the first when none can be read as a number."""
    best, best_value = window[0], None
    for record in window:
        try:
            value = float(record["info"].get(prefix + "_AF", "."))
        except (TypeError, ValueError):
            continue
        if best_value is None or value < best_value:
            best, best_value = record, value
    return best


def joined_info(window, prefixes, evidence, counts):
    covering, with_each, with_all = counts
    present = [c for c in split_list(window[0]["info"], "CALLERS")
               if all(c in split_list(r["info"], "CALLERS") for r in window)]
    called = [c for c in split_list(window[0]["info"], "CALLED_BY")
              if all(c in split_list(r["info"], "CALLED_BY") for r in window)]
    info = OrderedDict()
    info["CALLERS"] = ",".join(present) if present else "."
    info["CALLED_BY"] = ",".join(called) if called else "."
    info["N_CALLED"] = str(len(called))
    for caller in present:
        prefix = prefixes[caller]
        source = lowest_fraction_component(window, prefix)
        for key, value in source["info"].items():
            if key.startswith(prefix + "_"):
                info[key] = value
    info["MNV_OF"] = ",".join(str(r["pos"]) for r in window)
    info["MNV_EVIDENCE"] = "|".join(evidence)
    info["MNV_READS"] = "%d,%d,%d" % (with_all, min(with_each), covering)
    return info


def load_prefixes(path):
    _, rows = read_table(path, need=("caller", "prefix"))
    return {row["caller"]: row["prefix"] for row in rows}


def load_phase(path):
    """{(chrom, pos, ref, alt): (phase set, genotype)} of the phased
    single-base records of a call file."""
    phase = {}
    with opener(path) as handle:
        for line in handle:
            if line.startswith("#"):
                continue
            cols = line.rstrip("\n").split("\t")
            if len(cols) < 10 or len(cols[3]) != 1:
                continue
            sample = dict(zip(cols[8].split(":"), cols[9].split(":")))
            genotype, phase_set = sample.get("GT", "."), sample.get("PS", ".")
            if "|" not in genotype or phase_set in (".", ""):
                continue
            alleles = genotype.split("|")
            for number, alt in enumerate(cols[4].split(","), start=1):
                if len(alt) != 1:
                    continue
                side = "|".join("1" if a == str(number) else "0" for a in alleles)
                if "1" in side:
                    phase[(cols[0], int(cols[1]), cols[3].upper(), alt.upper())] = \
                        (phase_set, side)
    return phase


def try_window(window, fasta, bam, rules, by_key, phase, prefixes):
    """One candidate: its row of the table, and the joined record's INFO
    when it is joined (else None)."""
    chrom = window[0]["chrom"]
    start, end = window[0]["pos"], window[-1]["pos"]
    reference = fasta.fetch(chrom, start - 1, end).upper()
    alternate = list(reference)
    agrees = True
    for record in window:
        place = record["pos"] - start
        if reference[place] != record["ref"]:
            agrees = False
        alternate[place] = record["alt"]
    alternate = "".join(alternate)

    per_read = bases_of_reads(bam, chrom, [r["pos"] for r in window])
    covering, with_each, with_all = count_reads(per_read, window)
    rarer = min(with_each)
    share = with_all / rarer if rarer else None
    reads_ok = (with_all >= rules.integer("mnv", "reads_with_all_min")
                and share is not None
                and share >= rules.number("mnv", "share_of_rarer_min"))

    existing = by_key.get((chrom, start, reference, alternate))
    caller_wrote = existing is not None
    if phase is None:
        phase_word = "not assessed: no phased call file was given"
        phased = False
    else:
        sets = [phase.get((r["chrom"], r["pos"], r["ref"], r["alt"])) for r in window]
        phased = all(sets) and len(set(sets)) == 1
        phase_word = "yes" if phased else "no"
    common = [c for c in split_list(window[0]["info"], "CALLED_BY")
              if all(c in split_list(r["info"], "CALLED_BY") for r in window)]

    evidence = []
    if reads_ok:
        evidence.append("READS(%d_of_%d)" % (with_all, rarer))
        if caller_wrote:
            evidence.append("CALLER_MNV")
        if phased:
            evidence.append("PHASE_SET")

    if not agrees:
        joined, reason = False, "a reference base of a record differs from the reference"
    elif not reads_ok:
        joined = False
        if with_all < rules.integer("mnv", "reads_with_all_min"):
            reason = "fewer reads with every alternate base than the rule asks"
        else:
            reason = "the share of the reads with the rarer base that carry the others is below the rule"
    elif not common and not caller_wrote:
        joined, reason = False, "no caller calls every record of the candidate"
    else:
        joined, reason = True, "joined"

    row = {
        "chrom": chrom, "start": str(start), "end": str(end),
        "positions": ",".join(str(r["pos"]) for r in window),
        "ref": reference, "alt": alternate, "components": str(len(window)),
        "reads_covering": str(covering),
        "reads_with_each": ",".join(str(n) for n in with_each),
        "reads_with_all": str(with_all), "reads_with_rarer": str(rarer),
        "share_of_rarer": "." if share is None else "%.3f" % share,
        "caller_wrote_it": "yes" if caller_wrote else "no",
        "phase_set": phase_word,
        "callers_common": ",".join(common) if common else "none",
        "joined": "yes" if joined else "no",
        "evidence": "|".join(evidence).replace("_of_", " of ") if joined else "none",
        "reason": reason,
    }
    if not joined:
        return row, None
    return row, {"chrom": chrom, "pos": start, "ref": reference, "alt": alternate,
                 "evidence": evidence, "counts": (covering, with_each, with_all),
                 "existing": existing}


def join(records, fasta, bam, rules, phase, prefixes, sample):
    """Mark components, build joined records; returns (table rows, {id of
    first component: [new record]})."""
    by_key = {(r["chrom"], r["pos"], r["ref"], r["alt"]): r for r in records
              if len(r["ref"]) > 1 and len(r["ref"]) == len(r["alt"])}
    rows, before = [], {}
    for run in find_runs(records, rules.integer("mnv", "position_difference_max")):
        for window in windows(run):
            if any(r["used"] for r in window):
                continue
            row, made = try_window(window, fasta, bam, rules, by_key, phase, prefixes)
            row["sample"] = sample
            rows.append(row)
            if made is None:
                continue
            parent = "%s:%d:%s:%s" % (made["chrom"], made["pos"], made["ref"], made["alt"])
            for record in window:
                record["used"] = True
                record["info"]["MNV_PARENT"] = parent
            if made["existing"] is not None:
                covering, with_each, with_all = made["counts"]
                target = made["existing"]["info"]
                target["MNV_OF"] = ",".join(str(r["pos"]) for r in window)
                target["MNV_EVIDENCE"] = "|".join(made["evidence"])
                target["MNV_READS"] = "%d,%d,%d" % (with_all, min(with_each), covering)
                continue
            cols = list(window[0]["cols"])
            cols[1], cols[2], cols[3], cols[4] = str(made["pos"]), ".", made["ref"], made["alt"]
            new = {"chrom": made["chrom"], "pos": made["pos"], "ref": made["ref"],
                   "alt": made["alt"], "cols": cols,
                   "info": joined_info(window, prefixes, made["evidence"], made["counts"])}
            before.setdefault(id(window[0]), []).append(new)
    return rows, before


def write_vcf(path, header, records, before):
    def emit(record):
        cols = list(record["cols"])
        cols[7] = format_info(record["info"])
        return "\t".join(cols) + "\n"

    known = "".join(header)
    with open(path, "w") as out:
        for line in header:
            if line.startswith("#CHROM"):
                out.write("##source=join_adjacent_variants.py %s\n" % __version__)
                for new_line in NEW_INFO:
                    if new_line.split(",")[0] not in known:
                        out.write(new_line)
            out.write(line)
        for record in records:
            for new in before.get(id(record), []):
                out.write(emit(new))
            out.write(emit(record))


def write_table(path, rows):
    with open(path, "w") as out:
        out.write("\t".join(TABLE_COLUMNS) + "\n")
        for row in rows:
            out.write("\t".join(row[c] for c in TABLE_COLUMNS) + "\n")


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Join neighbouring single-base variants that lie on the "
                    "same molecules into one record.")
    ap.add_argument("--sample", required=True)
    ap.add_argument("--vcf", required=True, help="the union of the callers' records")
    ap.add_argument("--bam", required=True)
    ap.add_argument("--fasta", required=True)
    ap.add_argument("--rules", required=True, help="assets/small_variant_rules.tsv")
    ap.add_argument("--callers-table", required=True,
                    help="assets/small_variant_callers.tsv")
    ap.add_argument("--phased-vcf", default=None,
                    help="a phased call file; gives the evidence PHASE_SET")
    ap.add_argument("--out-vcf", required=True)
    ap.add_argument("--out-table", required=True)
    ap.add_argument("--version", action="version", version="%(prog)s " + __version__)
    args = ap.parse_args(argv)

    try:
        import pysam
        rules = Rules(args.rules)
        for key in ("position_difference_max", "reads_with_all_min", "share_of_rarer_min"):
            rules.number("mnv", key)
        prefixes = load_prefixes(args.callers_table)
        header, records = read_vcf(args.vcf)
        phase = load_phase(args.phased_vcf) if args.phased_vcf else None
        with pysam.FastaFile(args.fasta) as fasta, \
                pysam.AlignmentFile(args.bam, reference_filename=args.fasta) as bam:
            rows, before = join(records, fasta, bam, rules, phase, prefixes, args.sample)
        write_vcf(args.out_vcf, header, records, before)
        write_table(args.out_table, rows)
    except (JoinError, AssetError, OSError, ValueError, KeyError) as error:
        print("ERROR: %s" % error, file=sys.stderr)
        return 1
    joined = sum(row["joined"] == "yes" for row in rows)
    print("[join_adjacent_variants] %s: %d records, %d candidates tried, %d joined"
          % (args.sample, len(records), len(rows), joined), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
