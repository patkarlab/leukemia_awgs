#!/usr/bin/env python3
"""
apply_exact_allele_fact.py

A row labelled COMMON_POLYMORPHISM by VEP's highest frequency of any
population says, in a column of its own, whether the exact allele is common
in the sources joined by exact allele. VEP's frequency is that of the known
variant it matched at the position; the sources joined by exact allele hold
the allele itself, so the two can lie on different sides of the value of
the rule. The rule and the label do not change.

  bin/small_variant_facts.py          exact_allele_not_common
  bin/merge_variant_annotations.py    Max_AF_Populations, the population
                                      VEP's highest frequency comes from
  tools, tests                        follow

The rows of the column table, of the rules table and of the report's asset
tables are added in the same commit. (Laboratory, 27 Dec 2026.)
"""

import sys

import patchlib

EDITS = {
    'bin/small_variant_facts.py': [
        (
            '  duplicated_region_copy   for such a row: how many regions of the table it\n'
            '                           overlaps, and the copy most alike with its\n'
            '                           identity and place\n'
            '\n',
            '  duplicated_region_copy   for such a row: how many regions of the table it\n'
            '                           overlaps, and the copy most alike with its\n'
            '                           identity and place\n'
            '\n'
            'A fact on the rows labelled common\n'
            '----------------------------------\n'
            '  exact_allele_not_common  for a row the filter labelled as a common\n'
            '                           polymorphism by its own highest frequency (Max_AF,\n'
            "                           VEP's highest of any population): whether the\n"
            '                           exact allele is common in the sources joined by\n'
            '                           exact allele (max_population_frequency) at the\n'
            '                           same value of the rules table. yes: it is listed\n'
            '                           there at or below the value; no: above it; "no\n'
            '                           record": those sources do not list the allele; not\n'
            '                           assessed, with the reason, outside the regions\n'
            '                           they were looked up in. The missing word on a row\n'
            '                           with another label (every row of the clinical\n'
            '                           table, therefore), and on a joined record that\n'
            '                           takes the label from its components.\n'
            '\n',
        ),
        (
            '__version__ = "0.1.0"',
            '__version__ = "0.2.0"',
        ),
        (
            'WRITES = (PANEL, ON_PANEL, EXCLUDED, GENE_LISTS, IN_REGION, REGION_COPY)\n'
            'READS = ("Chr", "Start", "End", "Gene", "Filter")\n',
            'EXACT = "exact_allele_not_common"\n'
            'MAX_AF, EXACT_AF, STATUS = "Max_AF", "max_population_frequency", "population_status"\n'
            'COMMON = "common_polymorphism"\n'
            'WRITES = (PANEL, ON_PANEL, EXCLUDED, GENE_LISTS, IN_REGION, REGION_COPY, EXACT)\n'
            'READS = ("Chr", "Start", "End", "Gene", "Filter", MAX_AF, EXACT_AF, STATUS)\n',
        ),
        (
            '        self.no_table = "%s: %s" % (self.not_assessed, rules.value(RULE, "no_regions_table"))\n'
            '        self.in_region = 0\n',
            '        self.no_table = "%s: %s" % (self.not_assessed, rules.value(RULE, "no_regions_table"))\n'
            '        self.in_region = 0\n'
            '        self.common, self.limit = rules.label(COMMON), rules.number(COMMON, "max_af_above")\n'
            '        self.no_record = rules.value(RULE, "exact_no_record_word")\n'
            '        self.exact = {}\n'
            '\n'
            '    def exact_allele(self, row):\n'
            '        """The cell of exact_allele_not_common of one row."""\n'
            '        own = self.rules.number_of(row[MAX_AF])\n'
            '        if row["Filter"] != self.common or own is None or own <= self.limit:\n'
            '            return self.missing\n'
            '        frequency = self.rules.number_of(row[EXACT_AF])\n'
            '        if frequency is not None:\n'
            '            cell = self.no if frequency > self.limit else self.yes\n'
            '        elif row[STATUS].startswith(self.not_assessed):\n'
            '            cell = row[STATUS]\n'
            '        elif row[EXACT_AF].startswith(self.not_assessed):\n'
            '            cell = row[EXACT_AF]\n'
            '        else:\n'
            '            cell = self.no_record\n'
            '        self.exact[cell] = self.exact.get(cell, 0) + 1\n'
            '        return cell\n',
        ),
        (
            '            EXCLUDED: self.yes if symbol and any(symbol.startswith(prefix)\n'
            '                                                 for prefix in self.excluded) else self.no}\n',
            '            EXCLUDED: self.yes if symbol and any(symbol.startswith(prefix)\n'
            '                                                 for prefix in self.excluded) else self.no,\n'
            '            EXACT: self.exact_allele(row)}\n',
        ),
        (
            '                     "region; columns written as not assessed: %d and %d\\n"\n'
            '                     % (rows_all, in_all, rows_clinical, facts.in_region - in_all,\n'
            '                        len(absent_all), len(absent_clinical)))\n',
            '                     "region; columns written as not assessed: %d and %d\\n"\n'
            '                     % (rows_all, in_all, rows_clinical, facts.in_region - in_all,\n'
            '                        len(absent_all), len(absent_clinical)))\n'
            '    sys.stderr.write("small_variant_facts.py: rows labelled %s by their own %s, by %s: %s\\n"\n'
            '                     % (facts.common, MAX_AF, EXACT,\n'
            '                        ", ".join("%s %d" % pair for pair in sorted(facts.exact.items())) or "none"))\n',
        ),
    ],
    'bin/merge_variant_annotations.py': [
        (
            '    ("MANE_PLUS_CLINICAL", "MANE_PLUS_CLINICAL"),\n'
            '])\n',
            '    ("MANE_PLUS_CLINICAL", "MANE_PLUS_CLINICAL"), ("Max_AF_Populations", "MAX_AF_POPS"),\n'
            '])\n',
        ),
        (
            '__version__ = "0.1.0"',
            '__version__ = "0.2.0"',
        ),
    ],
    'tests/test_merge_variant_annotations.py': [
        (
            '       "AF", "gnomADe_AF", "gnomADg_AF", "MAX_AF"]\n',
            '       "AF", "gnomADe_AF", "gnomADg_AF", "MAX_AF", "MAX_AF_POPS"]\n',
        ),
        (
            '                    AF="0.1", gnomADe_AF="0.2", gnomADg_AF="0.3", MAX_AF="0.4")],\n',
            '                    AF="0.1", gnomADe_AF="0.2", gnomADg_AF="0.3", MAX_AF="0.4",\n'
            '                    MAX_AF_POPS="gnomADe_XYZ&XYZ")],\n',
        ),
        (
            '              and own[-17:-2] == group_s\n'
            '              and own[-2:] == ["max_population_frequency", "population_status"]\n',
            '              and own[-18:-3] == group_s\n'
            '              and own[-3:] == ["max_population_frequency", "population_status", "Max_AF_Populations"]\n'
            '              and (r1["Max_AF"], r1["Max_AF_Populations"]) == ("0.4", "gnomADe_XYZ&XYZ")\n',
        ),
    ],
    'tests/test_report_variant_browser.py': [
        (
            '        check(f"3 {tid}: the panel has lists of ticks, a text box and typed numbers, and no set of show buttons",\n'
            '              {"ticks", "contains"} <= {c["kind"] for c in controls}\n'
            '              and any(c["kind"] in ("box", "lowest", "highest") for c in controls)\n'
            '              and all(c["kind"] != "show" for c in controls), str([c["kind"] for c in controls]))\n'
            '        check(f"3 {tid}: every control starts on any: the page opens on every row of the table",\n'
            '              all(c["start"] == "any" for c in controls) and tables[tid]["default_filters"] == {},\n'
            '              str(tables[tid]["default_filters"]))\n',
            '        shows = [c for c in controls if c["kind"] == "show"]\n'
            '        check(f"3 {tid}: the panel has lists of ticks, a text box and typed numbers, and at most one set of show "\n'
            '              f"buttons, which starts on the button of every row",\n'
            '              {"ticks", "contains"} <= {c["kind"] for c in controls}\n'
            '              and any(c["kind"] in ("box", "lowest", "highest") for c in controls)\n'
            '              and len(shows) <= 1\n'
            '              and all([b["filters"] for b in c["buttons"] if b["start"]] == [{}] for c in shows),\n'
            '              str([c["kind"] for c in controls]))\n'
            '        check(f"3 {tid}: every control starts on any: the page opens on every row of the table",\n'
            '              all(c["start"] == "any" for c in controls if c["kind"] != "show")\n'
            '              and tables[tid]["default_filters"] == {},\n'
            '              str(tables[tid]["default_filters"]))\n',
        ),
    ],
    'tests/test_small_variant_facts.py': [
        (
            '       "duplicated_region_copy"]\n'
            'PASSES = 0\n',
            '       "duplicated_region_copy", "exact_allele_not_common"]\n'
            'EXACT = OWN[-1]\n'
            'PASSES = 0\n',
        ),
        (
            '    check("11 the rules: the words of the step (yes and no, the wording of the copy, the two "\n',
            '    check("11 the rules: the words of the step (yes, no and no record, the wording of the copy, the two "\n',
        ),
        (
            '          sorted(keys) == ["all_rows_word", "duplicated_copy_template", "no_regions_table",\n',
            '          sorted(keys) == ["all_rows_word", "duplicated_copy_template", "exact_no_record_word",\n'
            '                           "no_regions_table",\n',
        ),
        (
            '    counts = (work / "out.counts.tsv").read_text().split("\\n")\n'
            '    check("8 the counts',
            '    common = rules.label("common_polymorphism")\n'
            '    limit = rules.number("common_polymorphism", "max_af_above")\n'
            '    above, below = str(limit * 2), str(limit)\n'
            '    looked = "not assessed: outside the regions of the made-up extract"\n'
            '    asked = [  # Filter, Max_AF, max_population_frequency, population_status, the cell\n'
            '        (common, above, below, "made up: listed", "yes"),\n'
            '        (common, above, above, "made up: listed", "no"),\n'
            '        (common, above, ".", "absent from made-up genomes and exomes", "no record"),\n'
            '        (common, above, ".", looked, looked),\n'
            '        (common, above, "not assessed: made-up reason", ".", "not assessed: made-up reason"),\n'
            '        (common, ".", ".", "absent from made-up genomes and exomes", "."),  # the components\' label\n'
            '        (common, below, below, "made up: listed", "."),\n'
            '        ("PASS", above, below, "made up: listed", "."),\n'
            '        (other, above, below, "made up: listed", ".")]\n'
            '    write(work / "common.tsv", head_all,\n'
            '          [row(head_all, "chrT", 100 + n, "GENEAA", label=label, Max_AF=own,\n'
            '               max_population_frequency=exact, population_status=status)\n'
            '           for n, (label, own, exact, status, _cell) in enumerate(asked)])\n'
            '    done = run([FACTS, "--all-rows", work / "common.tsv", "--clinical", work / "clinical.tsv"] + base\n'
            '               + region_arguments(work)\n'
            '               + ["--out-all", work / "common.out.tsv", "--out-clinical", work / "common.clin.tsv",\n'
            '                  "--out-counts", work / "common.counts.tsv"])\n'
            '    _head, held, _names = read(work / "common.out.tsv") if done.returncode == 0 else ([], [], [])\n'
            '    check("7b a row labelled common by its own highest frequency says whether the exact allele is "\n'
            '          "common at the same value of the rules table: yes at or below it, no above it, no "\n'
            '          "record where the sources do not list the allele, and the reason where they were not "\n'
            '          "looked up; every other row, a joined record that has the label of its components "\n'
            '          "among them, holds the missing word; Filter is unchanged",\n'
            '          [r[EXACT] for r in held] == [cell for *_rest, cell in asked]\n'
            '          and [r["Filter"] for r in held] == [label for label, *_rest in asked]\n'
            '          and "no record 1" in done.stderr and "yes 1" in done.stderr,\n'
            '          f"{done.returncode} {[r[EXACT] for r in held]} {done.stderr[-300:]}")\n'
            '\n'
            '    counts = (work / "out.counts.tsv").read_text().split("\\n")\n'
            '    check("8 the counts',
        ),
    ],
    'tools/make_report_example.py': [
        (
            '    ("GENE12", "chr6", 60_000_000, "A", "G", "synonymous_variant", "LOW", "p.(Ser5=)", "c.15A>G",\n'
            '     1.0, 41, 3, 0.9992, ".", "COMMON_POLYMORPHISM"),\n',
            '    ("GENE12", "chr6", 60_000_000, "A", "G", "synonymous_variant", "LOW", "p.(Ser5=)", "c.15A>G",\n'
            '     1.0, 41, 3, 0.9992, ".", "COMMON_POLYMORPHISM"),\n'
            "    # two rows labelled common by VEP's highest frequency, whose exact allele is\n"
            '    # not common (VARIANT_EXACT_ALLELE)\n'
            '    ("GENE4", "chr3", 30_330_000, "C", "T", "missense_variant", "MODERATE", "p.(Pro31Leu)", "c.92C>T",\n'
            '     0.47, 58, 3, 0.021, ".", "COMMON_POLYMORPHISM"),\n'
            '    ("GENE8", "chr4", 40_010_000, "T", "G", "missense_variant", "MODERATE", "p.(Phe9Cys)", "c.26T>G",\n'
            '     0.52, 46, 2, 0.044, ".", "COMMON_POLYMORPHISM"),\n',
        ),
        (
            'VARIANT_CLASSES = {"missense_variant": "nonsynonymous",',
            '# The frequency of the exact allele where it is not the one VEP gives, by\n'
            '# chromosome and position; None: no record of the exact allele.\n'
            'VARIANT_EXACT_ALLELE = {("chr3", 30_330_000): 0.0004, ("chr4", 40_010_000): None}\n'
            'VARIANT_CLASSES = {"missense_variant": "nonsynonymous",',
        ),
        (
            '    genomic = made_up_description(chrom, f"{pos}{ref}>{alt}")\n'
            '    cells = dict(\n',
            '    genomic = made_up_description(chrom, f"{pos}{ref}>{alt}")\n'
            '    exact = VARIANT_EXACT_ALLELE.get((chrom, pos), population)\n'
            '    cells = dict(\n',
        ),
        (
            '        max_population_frequency="." if population is None else f"{population:g}",\n'
            '        population_status=("absent from the made-up population table" if population is None\n',
            '        Max_AF_Populations="." if population is None else "madeup_POPULATION",\n'
            '        max_population_frequency="." if exact is None else f"{exact:g}",\n'
            '        population_status=("absent from the made-up population table" if exact is None\n',
        ),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'exact_allele_fact_v1', '.exactallele.bak', EDITS))
