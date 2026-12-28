#!/usr/bin/env python3
"""
Pharmacogenomics: a named position without a call is read from the counted bases.

PGX_ENTRIES reads the alignment on hg38 in place of the reference calls.
"""

import sys

import patchlib

EDITS = {
    'bin/pgx_entries.py': [
        (
            '  Every position of assets/pgx_named_positions.tsv marked "single base" is read as\n'
            '  pgx_prepare_calls.py reads a position of the engine, by its own function: a variant is\n'
            '  a record of the main call file with the required verdict of the caller and a depth at\n'
            '  or above the gate of the class; the reference is a block of the reference calls at or\n'
            '  above it; everything else is a no call with its reason. A record that is not a change\n'
            '  of that one base is a no call. The gates on the depth of the sub-panel and of the gene\n',
            '  Every position of assets/pgx_named_positions.tsv marked "single base" is read from two\n'
            '  sources, and the row names the one it was read from:\n'
            '    call file       a record of the main call file with the required verdict of the caller\n'
            '                    is read as pgx_prepare_calls.py reads a position of the engine, by its\n'
            '                    own function and with the depth gate of the class. A record that is\n'
            '                    not a change of that one base is a no call.\n'
            '    counted bases   without such a record the reads are counted: those of\n'
            '                    counted_min_mapping_quality with a base of counted_min_base_quality at\n'
            '                    the position; a deletion of the base counts as another base. Reference:\n'
            '                    at least counted_min_reads of them, and the share with another base\n'
            '                    below counted_max_other_share. From that share on without a call the\n'
            '                    reads disagree, and the position is not assessed. The four values are\n'
            '                    rows of assets/pgx_entry_rules.tsv.\n'
            '  The gates on the depth of the sub-panel and of the gene\n',
        ),
        (
            'import pgx_prepare_calls as calls  # noqa: E402\n'
            'import sex_table  # noqa: E402\n',
            'import pgx_prepare_calls as calls  # noqa: E402\n'
            'import pysam  # noqa: E402\n'
            'import sex_table  # noqa: E402\n',
        ),
        (
            'POSITION_COLUMNS = ["sample", "entry", "rsid", "name", "chrom", "pos", "ref", "reading", "state", "reason", "depth", "min_depth", "copies",\n',
            'POSITION_COLUMNS = ["sample", "entry", "rsid", "name", "chrom", "pos", "ref", "reading", "read_from", "state", "reason", "depth", "min_depth",\n'
            '                    "counted_reads", "another_base_reads", "another_base_share", "copies",\n',
        ),
        (
            'def read_positions(rows, entry_rows, rules, sex, variants, blocks):\n',
            'def count_bases(bam, position, rules):\n'
            '    """(reads counted, reads with another base) at a position."""\n'
            '    reads = other = 0\n'
            '    for column in bam.pileup(position["chrom"], position["pos"] - 1, position["pos"], truncate=True, min_base_quality=0, max_depth=1000000,\n'
            '                             ignore_overlaps=False, ignore_orphans=False, stepper="nofilter",\n'
            '                             flag_filter=pysam.FUNMAP | pysam.FSECONDARY | pysam.FSUPPLEMENTARY | pysam.FQCFAIL | pysam.FDUP):\n'
            '        for read in column.pileups:\n'
            '            if read.is_refskip or read.alignment.mapping_quality < int(rules["counted_min_mapping_quality"]):\n'
            '                continue\n'
            '            if not read.is_del and read.alignment.query_qualities[read.query_position] < int(rules["counted_min_base_quality"]):\n'
            '                continue\n'
            '            reads += 1\n'
            '            other += read.is_del or read.alignment.query_sequence[read.query_position].upper() != position["ref"]\n'
            '    return reads, other\n'
            '\n'
            '\n'
            'def from_counts(reads, other, beside, rules, words):\n'
            '    """(state, reason) of a position without a call."""\n'
            '    least, most = int(rules["counted_min_reads"]), float(rules["counted_max_other_share"])\n'
            '    said = dict(reads=reads, other=other, share=f"{other / reads:.1%}" if reads else "none", least=least, most=f"{most:.0%}", beside=beside)\n'
            '    if reads < least:\n'
            '        return "no call", words["too_few_reads"].format(**said)\n'
            '    return ("no call", words["reads_disagree"].format(**said)) if other / reads >= most else ("reference", words["counted_reference"].format(**said))\n'
            '\n'
            '\n'
            'def read_positions(rows, entry_rows, rules, sex, variants, bam, words):\n',
        ),
        (
            '        got = dict(r, state="not assessed", reason=r["note"], depth=EMPTY, min_depth=EMPTY, copies=EMPTY, genotype_quality=EMPTY, genotype=EMPTY,\n',
            '        got = dict(r, read_from=EMPTY, state="not assessed", reason=r["note"], depth=EMPTY, min_depth=EMPTY, counted_reads=EMPTY,\n'
            '                   another_base_reads=EMPTY, another_base_share=EMPTY, copies=EMPTY, genotype_quality=EMPTY, genotype=EMPTY,\n',
        ),
        (
            '        state, reason, depth, genotype, phase, records = calls.state_of(p, variants, blocks, gate, verdict, one)\n',
            '        here = [v for v in variants if v[0] == p["chrom"] and v[1] <= p["pos"] <= v[2]]\n'
            '        accepted = [v for v in here if v[3][6] == verdict]\n'
            '        reads, other = count_bases(bam, p, rules)\n'
            '        got.update(counted_reads=str(reads), another_base_reads=str(other), another_base_share=f"{other / reads:.3f}" if reads else EMPTY)\n'
            '        if accepted:\n'
            '            source = words["from_call_file"]\n'
            '            state, reason, depth, genotype, phase, records = calls.state_of(p, accepted, [], gate, verdict, one)\n'
            '        else:\n'
            '            source, gate = words["from_counted_bases"], int(rules["counted_min_reads"])\n'
            '            beside = "".join(words["other_verdict"].format(verdict=v[3][6]) for v in here)\n'
            '            state, reason = from_counts(reads, other, beside, rules, words)\n'
            '            depth, genotype, phase, records = str(reads), "0" if one else "0/0", EMPTY, None\n',
        ),
        (
            '        got.update(state=state, reason=reason, depth=depth, min_depth=f"{gate:g}", copies="1" if one else "2",\n'
            '                   genotype_quality=calls.quality_of(p, variants, blocks), allele_fraction=calls.fraction_of(p, variants), phase_set=phase)\n',
            '        got.update(read_from=source, state=state, reason=reason, depth=depth, min_depth=f"{gate:g}", copies="1" if one else "2",\n'
            '                   genotype_quality=calls.quality_of(p, accepted, []), allele_fraction=calls.fraction_of(p, accepted), phase_set=phase)\n',
        ),
        (
            '            continue\n'
            '        common = p["common"] == "yes" and calls.number(p["copies_of_effect_allele"])\n',
            '            continue\n'
            '        counted = words["said_from_counts"].format(reason=p["reason"]) if p["read_from"] == words["from_counted_bases"] else ""\n'
            '        common = p["common"] == "yes" and calls.number(p["copies_of_effect_allele"])\n',
        ),
        (
            '            said.append(words["no_effect_allele"].format(name=name, genotype=p["genotype"], note=p["note"]))\n',
            '            said.append(words["no_effect_allele"].format(name=name, genotype=p["genotype"], note=p["note"]) + counted)\n',
        ),
        (
            '                stated="" if p["stated_for"] == NOT_STATED else words["stated_genotypes"].format(genotypes=p["stated_for"].replace("|", ", "))))\n',
            '                stated="" if p["stated_for"] == NOT_STATED else words["stated_genotypes"].format(genotypes=p["stated_for"].replace("|", ", ")))\n'
            '                + counted)\n',
        ),
        (
            '            said.append(words["carries_not"].format(name=name, genotype=p["genotype"], allele=p["effect_allele"], source=p["source"], annotation=annotation))\n',
            '            said.append(words["carries_not"].format(name=name, genotype=p["genotype"], allele=p["effect_allele"], source=p["source"], annotation=annotation)\n'
            '                        + counted)\n',
        ),
        (
            '            row["read_by"] = "single-base positions" if any(p["reading"] == SINGLE for p in mine) else "no caller"\n',
            '            row["read_by"] = words["read_single"] if any(p["reading"] == SINGLE for p in mine) else words["read_by_none"]\n',
        ),
        (
            '            row["read_by"] = "no caller"\n',
            '            row["read_by"] = words["read_by_none"]\n',
        ),
        (
            '    ap.add_argument("--gvcf", required=True, type=Path, help="the reference calls (indexed)")\n',
            '    ap.add_argument("--bam", required=True, type=Path, help="the alignment on hg38 (indexed)")\n',
        ),
        (
            '        variants, blocks = calls.fetch(args.bcftools, args.phased_vcf, regions), calls.fetch(args.bcftools, args.gvcf, regions)\n',
            '        variants = calls.fetch(args.bcftools, args.phased_vcf, regions)\n',
        ),
        (
            '        positions = read_positions(named, known, rules, sex, variants, blocks)\n',
            '        with pysam.AlignmentFile(args.bam) as bam:\n'
            '            positions = read_positions(named, known, rules, sex, variants, bam, words)\n',
        ),
    ],
    'modules/local/pgx_entries.nf': [
        (
            '// from the main call file and from the reference calls, with the depth gates, the\n'
            '// caller verdict and the copies of that step. Which allele carries the reported\n',
            '// from the main call file, with the depth gates, the caller verdict and the copies\n'
            '// of that step, and where that has no call from the counted bases of the alignment\n'
            '// (params.pgx_entry_rules); every row names its source. Which allele carries the reported\n',
        ),
        (
            '    tuple val(meta), path(table), path(sex_table), path(calls), path(gvcf), path(entries_table)\n',
            '    tuple val(meta), path(table), path(sex_table), path(calls), path(bam), path(bai), path(entries_table)\n',
        ),
        (
            "    def calls_vcf = (calls instanceof List ? calls : [calls]).find { it.name.endsWith('.vcf.gz') }\n"
            "    def gvcf_file = (gvcf  instanceof List ? gvcf  : [gvcf]).find  { it.name.endsWith('.gvcf.gz') }\n"
            '    """\n',
            "    def calls_vcf = (calls instanceof List ? calls : [calls]).find { it.name.endsWith('.vcf.gz') }\n"
            '    """\n',
        ),
        (
            '        --gvcf            ${gvcf_file} \\\\\n',
            '        --bam             ${bam} \\\\\n',
        ),
    ],
    'subworkflows/local/pharmacogenomics.nf': [
        (
            '    // meta, table, sex table, call files with their index, gVCF with its index\n',
            '    // meta, table, sex table, call files with their index, hg38 bam, bai\n',
        ),
        (
            '        PHARMACOGENOMICS.out.table\n'
            '            .join(sample_sex, by: 0)\n'
            '            .join(CLAIR3_REFERENCE_CALLS.out.gvcf, by: 0)\n'
            '            .join(calls, by: 0)\n'
            '            .join(phased, by: 0, remainder: true)\n',
            '        PHARMACOGENOMICS.out.table\n'
            '            .join(sample_sex, by: 0)\n'
            '            .join(samples, by: 0)\n'
            '            .join(calls, by: 0)\n'
            '            .join(phased, by: 0, remainder: true)\n',
        ),
        (
            '                tuple(meta, row[1], row[2], call_files, [row[3], row[4]],\n',
            '                tuple(meta, row[1], row[2], call_files, row[3], row[4],\n',
        ),
    ],
    'tests/test_pgx_entries.py': [
        (
            '  1. a named position: a variant and a reference block are read as those of the engine,\n'
            '     in bases; another verdict, a depth below the gate of the class, no block, or a\n'
            '     record that is no change of that one base are no calls with their reason\n',
            '  1. a named position: a variant is read as one of the engine, in bases; a depth below\n'
            '     the gate of the class, or a record that is no change of that one base, is a no call\n'
            '     with its reason. Without a call the reads are counted: reference with enough reads\n'
            '     and below the share of another base, else not assessed; a deletion counts as another\n'
            '     base, a read or a base of low quality does not count; the row names its source\n',
        ),
        (
            'sys.path[:0] = [str(REPO / "bin"), str(REPO / "tools")]\n'
            'import check_pgx_named_positions as held  # noqa: E402\n',
            'sys.path[:0] = [str(REPO / "bin"), str(REPO / "tools")]\n'
            'import pysam  # noqa: E402\n'
            'import check_pgx_named_positions as held  # noqa: E402\n',
        ),
        (
            '               ("BARE1", "informational", "chrT"), ("ONEX", "informational", "chrU"), ("SHALLOW", "informational", "chrT"), ("HELD1", "informational", "chrT"),\n',
            '               ("BARE1", "informational", "chrT"), ("ONEX", "informational", "chrU"), ("SHALLOW", "informational", "chrT"), ("HELD1", "informational", "chrT"), ("COUNT1", "informational", "chrT"), ("COUNT2", "informational", "chrT"),\n',
        ),
        (
            '    (tmp / "own.tsv").write_text("key\\tvalue\\ncommon_allele_above\\t0.5\\n")\n',
            '    (tmp / "own.tsv").write_text("key\\tvalue\\ncommon_allele_above\\t0.5\\ncounted_min_mapping_quality\\t20\\ncounted_min_base_quality\\t10\\ncounted_min_reads\\t15\\ncounted_max_other_share\\t0.10\\n")\n',
        ),
        (
            '             named("STAR3", "rs15", "chrT", 1500, "A", "G", "engine", "not applicable"),\n'
            '             named("COMMON1", "rs16", "chrT", 220, "C", "T", "single base", "C", frequency="0.501"), named("COMMON2", "rs17", "chrT", 230, "C", "T", "single base", "C", frequency="0.8"),\n',
            '             named("STAR3", "rs15", "chrT", 1500, "A", "G", "engine", "not applicable"),\n'
            '             named("COUNT1", "rs20", "chrT", 2000, "A", "G", "single base", "G"), named("COUNT2", "rs21", "chrT", 2200, "A", "G", "single base", "G"),\n'
            '             named("COUNT2", "rs22", "chrT", 2400, "A", "G", "single base", "not stated", "names none"),\n'
            '             named("COMMON1", "rs16", "chrT", 220, "C", "T", "single base", "C", frequency="0.501"), named("COMMON2", "rs17", "chrT", 230, "C", "T", "single base", "C", frequency="0.8"),\n',
        ),
        (
            '    def block(chrom, first, last, depth):\n'
            '        return [chrom, first, ".", "A", "<NON_REF>", 0, ".", f"END={last}", "GT:GQ:MIN_DP", f"0/0:50:{depth}"]\n',
            '    def alignment(path, sites):\n'
            '        """Reads of one base over each site: {(chrom, pos): [(base or None for a deletion, base quality, mapping quality, how many)]}."""\n'
            '        names, n = ["chrT", "chrU"], 0\n'
            '        with pysam.AlignmentFile(str(path), "wb", header={"HD": {"VN": "1.6", "SO": "coordinate"}, "SQ": [{"SN": c, "LN": 100000} for c in names]}) as out:\n'
            '            for (chrom, pos), given in sorted(sites.items()):\n'
            '                for base, quality, mapped, many in given:\n'
            '                    for _i in range(many):\n'
            '                        r, n = pysam.AlignedSegment(), n + 1\n'
            '                        r.query_name, r.reference_id, r.reference_start, r.mapping_quality, r.flag = f"r{n}", names.index(chrom), pos - 4, mapped, 0\n'
            '                        r.query_sequence = "TTT" + (base or "") + "TTT"\n'
            '                        r.cigartuples = [(0, 7)] if base else [(0, 3), (2, 1), (0, 3)]\n'
            '                        r.query_qualities = pysam.qualitystring_to_array(chr(33 + 40) * 3 + (chr(33 + quality) if base else "") + chr(33 + 40) * 3)\n'
            '                        out.write(r)\n'
            '        pysam.index(str(path))\n'
            '        return path\n',
        ),
        (
            '    vcf(tmp / "ref.gvcf.gz", [block("chrT", 150, 250, 38), block("chrT", 260, 350, 36), block("chrT", 1250, 1350, 40)], tmp / "g.vcf")\n',
            '    alignment(tmp / "s.bam", {("chrT", 200): [("C", 30, 60, 38)], ("chrT", 220): [("C", 30, 60, 38)], ("chrT", 230): [("C", 30, 60, 38)], ("chrT", 300): [("G", 30, 60, 36)], ("chrT", 700): [("A", 30, 60, 22), ("G", 30, 60, 18)],\n'
            '                              ("chrT", 1300): [("A", 30, 60, 40)], ("chrT", 2000): [("A", 30, 60, 19), ("G", 30, 60, 1), (None, 0, 60, 1), ("G", 9, 60, 30), ("G", 30, 19, 30)],\n'
            '                              ("chrT", 2200): [("A", 30, 60, 18), ("T", 30, 60, 1), (None, 0, 60, 1)], ("chrT", 2400): [("A", 30, 60, 14)]})\n',
        ),
        (
            '                               "--entry-rules", str(tmp / "own.tsv"), "--words", str(REPO / "assets" / "pgx_entry_words.tsv"), "--sex-table", str(tmp / "sex.tsv"), "--phased-vcf", str(tmp / "calls.vcf.gz"), "--gvcf", str(tmp / "ref.gvcf.gz"),\n',
            '                               "--entry-rules", str(tmp / "own.tsv"), "--words", str(REPO / "assets" / "pgx_entry_words.tsv"), "--sex-table", str(tmp / "sex.tsv"), "--phased-vcf", str(tmp / "calls.vcf.gz"), "--bam", str(tmp / "s.bam"),\n',
        ),
        (
            '        check("1 a reference block in bases", (pos["rs2"]["state"], pos["rs2"]["genotype"], pos["rs2"]["depth"]) == ("reference", "C/C", "38"), pos["rs2"])\n'
            '        for rs, words in (("rs6", "depth 24 below 25"), ("rs7", "verdict LowQual"), ("rs8", "no change of this one base"), ("rs9", "no reference block")):\n',
            '        check("1 counted bases as reference, in bases, with the source", (pos["rs2"]["state"], pos["rs2"]["genotype"], pos["rs2"]["depth"], pos["rs2"]["min_depth"], pos["rs2"]["read_from"], pos["rs1"]["read_from"]) ==\n'
            '              ("reference", "C/C", "38", "15", "counted bases", "main call file") and "counted bases: 0 of 38 counted reads" in got["REF1"]["detail"], pos["rs2"])\n'
            '        check("1 a base and a read of low quality do not count, a deletion does; 2 of 21 are below the share", (pos["rs20"]["counted_reads"], pos["rs20"]["another_base_reads"], pos["rs20"]["state"]) == ("21", "2", "reference"), pos["rs20"])\n'
            '        check("1 a share of exactly the limit disagrees", (pos["rs21"]["another_base_share"], pos["rs21"]["state"]) == ("0.100", "no call") and "reads disagree: 2 of 20" in pos["rs21"]["reason"]\n'
            '              and got["COUNT2"]["state"] == "not assessed" and "reads disagree" in got["COUNT2"]["reason"], pos["rs21"])\n'
            '        check("1 too few reads are no call", pos["rs22"]["state"] == "no call" and "14 reads counted, below 15" in pos["rs22"]["reason"], pos["rs22"])\n'
            '        for rs, words in (("rs6", "depth 24 below 25"), ("rs7", "verdict LowQual"), ("rs7", "reads disagree: 18 of 40"), ("rs8", "no change of this one base"), ("rs9", "0 reads counted, below 15")):\n',
        ),
        (
            '              and "A paper: increased risk, a drug (people)." in got["COMMON2"]["detail"], got["COMMON2"]["detail"])\n',
            '              and "A paper: increased risk, a drug (people) (counted bases" in got["COMMON2"]["detail"], got["COMMON2"]["detail"])\n',
        ),
        (
            '        for name, words in (("REPEAT1", "the repeat has no caller"), ("AWAY1", "not where it was said to be"), ("BARE1", "whole-gene: no caller yet"), ("GAP1", "no reference block"), ("LOW1", "depth 24 below 25"), ("SHALLOW", "mean depth over the gene interval 5 below 20")):\n',
            '        for name, words in (("REPEAT1", "the repeat has no caller"), ("AWAY1", "not where it was said to be"), ("BARE1", "whole-gene: no caller yet"), ("GAP1", "0 reads counted, below 15"), ("LOW1", "depth 24 below 25"), ("SHALLOW", "mean depth over the gene interval 5 below 20")):\n',
        ),
        (
            '        "--entry-rules", str(tmp / "own.tsv"), "--words", str(REPO / "assets" / "pgx_entry_words.tsv"), "--sex-table", str(tmp / "sex.tsv"), "--phased-vcf", str(tmp / "calls.vcf.gz"), "--gvcf", str(tmp / "ref.gvcf.gz"), "--out", str(tmp / "x"), "--out-positions", str(tmp / "y")],\n',
            '        "--entry-rules", str(tmp / "own.tsv"), "--words", str(REPO / "assets" / "pgx_entry_words.tsv"), "--sex-table", str(tmp / "sex.tsv"), "--phased-vcf", str(tmp / "calls.vcf.gz"), "--bam", str(tmp / "s.bam"), "--out", str(tmp / "x"), "--out-positions", str(tmp / "y")],\n',
        ),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'pgx_counted_bases_v1', '.pgxcountedbases.bak', EDITS))
