#!/usr/bin/env python3
"""
# Handoff: tool outputs on aWGS_AL_v2 (in progress)

Branch `overhaul/v0.2`. Nothing pushed. This note is written as the phase goes;
sections are added as each part closes.

Limit of every statement below: regression only. Calls are reported; which are
true is for the laboratory to judge against its orthogonal results.

## Copy number

### 1. ichorCNA reports tumour fraction 0 on all three validation samples (open, parked 22 Dec 2026)

Nothing in ichorCNA or its settings was changed. ICHORKARYO, the karyotype
plots and GENEBAF are not ported. Four decisions are open (below).

**Cause.** The ichorCNA run script (`runIchorCNA.R`, 0.4.0) sets the normal
fraction to 1, which prints as tumour fraction 0, when on the training
chromosomes the largest altered segment has 50 bins or fewer
(`--minSegmentBins`) and 5% or less of the bins are altered
(`--altFracThreshold`). The pipeline trains on the even chromosomes only
(`params.ichorcna_chrtrain`).

- Acute myeloid case: the only event is the loss of chromosome 7, which is not
  a training chromosome, so nothing counts as altered.
- B-lymphoblastic case: the only event is a 27 Mb loss on distal 4q (27 bins,
  2% of the bins), below both limits.
- Mixed phenotype case: no segment is called; 0 is the only possible output.

The segments are called the same in every variant below; only the reported
fraction changes.

**Scratch fits on the run's own bin counts** (tumour fraction):

| setting | acute myeloid (49% blasts) | B-lymphoblastic (90%) | mixed phenotype (89%) |
|---|---|---|---|
| as run (even chromosomes) | 0 | 0 | 0 |
| train on all autosomes | 0.89 | 0 | 0 |
| all autosomes, limits lowered to 5 bins and 0.1% | 0.89 | 0.77 | 0 |
| even chromosomes, limits off | 0 | 0.77 | 0 |
| started from 1 minus blasts, estimated | 0.89 | 0.77 | 0 |
| fixed at 1 minus blasts | 0.49 | 0.90 | 0 (printed although the fit was fixed at 0.89) |

Starting the fit from the blast percentage changes nothing. Fixing it there
returns the number put in, and the reset rule still prints 0 when no segment
is altered.

**Chromosome 7 in the acute myeloid case.**

- Depth: log2 ratio -0.85 over all 158 bins, 1.11 copies on average, one copy
  in 89% of cells.
- Allele fractions (Clair3 single-nucleotide calls at depth 20 or more, 11,308
  sites on chromosome 7): 2% lie between 0.35 and 0.65, against 59% on the
  other autosomes; the major-allele group has median 0.906, one copy in 90% of
  cells. The minor-allele group (median 0.19) is biased upward because the
  caller misses the lowest fractions and is not relied on.
- Known results: FISH 95%; blasts 49%.

**Consequences for a purity rule.** The blast percentage is not the clone
fraction (49% against about 90% here). A leukaemia without a chromosomal copy
change gives ichorCNA nothing to estimate from, so 0 means "not estimable",
not "no tumour". The IKZF1 deletion of the B-lymphoblastic case (51 kb) is far
below the 1 Mb bins and comes from the structural and gene-level calls.

**Open decisions (laboratory).**

1. Training set: all autosomes, or the even chromosomes as now.
2. Reset rule: keep 50 bins and 5%, or lower them.
3. Wording when no segment is altered: "not estimable from copy number"
   instead of 0.
4. Blast percentage: left out of the fit, a start value, or a fixed value.

Scratch files: `/goast/tmp/claude_phase1/ichor/` (run script, per-setting
output, allele-fraction script).

### 2. Gene-level copy number reference (decided 22 Dec 2026, not yet done)

No panel of normals exists. The run-mate route stays; every output is to be
labelled "run-mate reference, no panel of normals" and the reference becomes a
parameter.

## Small variants (part B), built on the design of the targeted pipeline

Limit of everything below: regression and scratch runs only. Which calls are
true is the laboratory's to judge against its own results.

### What runs now on aWGS_AL_v2 (legacy panels unchanged)

| step | process | commit |
|---|---|---|
| every record of Clair3, ClairS-TO and DeepSomatic, one row per variant | DEEPSOMATIC, UNION_SMALL_VARIANTS | 7fcf79e |
| gnomAD v4.1 and ClinVar by exact allele (self-tested), VEP 113, all-rows table, selection label | ANNOTATE_SMALL_VARIANTS | 8da3014 |
| OncoVI on the selection | SCORE_ONCOVI | 21cd08f |
| VariantValidator, GeneBe, MobiDetails, OncoKB on the selection, shared cache | QUERY_VARIANT_SERVICES | 24acc03 |
| Filter label, all-rows and PASS tables | LABEL_SMALL_VARIANTS | 2728309 |
| optional expected-variant check | CHECK_EXPECTED_VARIANTS | 3b21294 |

No step removes a row. Rows per sample in the scratch runs: 287,248
(B-lymphoblastic), 290,436 (acute myeloid), 287,156 (mixed phenotype), in and
out of every step. Selection: 199 / 289 / 215 rows.

Reference data, outside the repository, each with a VERSION.tsv:
`/goast/leukemia_awgs_refs/gnomad/v4.1_panel_AL_v2_2026-12-22` (3.6 GB),
`/goast/leukemia_awgs_refs/clinvar/2026-12-22` (file date 15 Dec 2026),
`/goast/leukemia_awgs_refs/service_cache` (26 MB),
`/goast/leukemia_awgs_refs/envs/oncovi` (OncoVI's own environment).

To have the service credentials in the run, start it as
`bin/with_service_credentials.py -- nextflow run ...`; without them GeneBe and
OncoKB read "not assessed" and nothing fails.

### Not yet run for real

The six processes have run under Nextflow as stubs only. Their scripts ran by
hand, in order, on the three samples. The first real run is the closing run of
this phase.

### Findings

1. ClairS-TO published nothing on any panel (directory output declared beside
   its files). Fixed in 7fcf79e.
2. VEP's cache missed 457 of 4,357 gnomAD v4.1 records sampled (all rare);
   the extract returns all of them. VEP's clinical-significance field is not
   specific to the allele and is no longer carried.
3. Clair3 and ClairS-TO report 43 to 46 rows per sample up to 34 bp past
   interval ends. The gnomAD extract is padded by 1 kb, and a row outside the
   regions of an extract reads "not assessed", never "absent".
4. OncoVI stops on a protein notation it cannot read; the step isolates such a
   row and scores the rest.
5. OncoKB calls two intronic indels of the acute myeloid sample "Likely
   Oncogenic" through its genomic-change lookup; shown as OncoKB gives it.

### Decisions of 22 Dec 2026 on part B, as applied

| decision | what changed | commit |
|---|---|---|
| a ClinVar oncogenicity (oncogenic, likely oncogenic) or any somatic clinical impact entry keeps a row in the selection whatever its frequency | `assets/small_variant_selection.tsv`, rule kind `always_present` | 48700e7 |
| OncoVI's value columns read "not scored" on every unscored row | `bin/score_oncovi.py` | 48700e7 |
| NO_CALLER_PASS and LOW_ALT_READS (fewer than 5) active by default | `assets/small_variant_filters.tsv` | 0c8d0cf |
| no empty cell in the all-rows table ('.' where there is no value), with a test on the output | `bin/label_small_variants.py`, new `bin/check_table_cells.py`, run by the module on both tables | 0c8d0cf |
| all-rows table compressed and indexed by position; PASS table plain | `<id>.small_variants.all.tsv.gz` and `.tbi`, about 46 MB per sample instead of 460 MB | 0c8d0cf |
| per service: transcript and consequence it assumed, and a flag where that differs from VEP | four columns per service, one rule (`compare` in `bin/query_variant_services.py`) | 6114474 |
| OncoVI clone checked against the pin at the start of the step | `assets/oncovi_pin.tsv`, `bin/check_pinned_clone.py` | d87100e |

Scratch results on the three samples (B-lymphoblastic / acute myeloid / mixed
phenotype), regression only:

- Selection 211 / 312 / 224 rows (was 199 / 289 / 215). The 12 / 23 / 9 rows
  added are all common variants that carry a somatic clinical impact entry
  in ClinVar; their entries read "Tier IV - Benign/Likely benign" (29),
  "no classification for the single variant" (12) and "Tier III - Unknown"
  (3). No row was added through an oncogenicity entry.
- PASS rows 15 / 17 / 28 (were 19 / 83 / 34). Every known variant keeps PASS:
  NRAS p.Gln61His, PAX5 p.Ile289Phe, FLT3 p.Ala352Pro, KDM6B p.Ser271Gly and
  SETBP1 p.Glu1403Asp in the acute myeloid sample; FLT3 p.Asp835Glu and the
  WT1 frameshift p.Thr382ArgfsTer9 (PASS verdict of one caller, 14 reads of
  59) in the mixed phenotype sample. Most of the rows that leave PASS in the
  acute myeloid sample are calls in DUX4 with one or two reads.
- Two rows that OncoVI scores "Likely Oncogenic" leave PASS and stay in the
  all-rows table with their label: a DDX10 frameshift in the acute myeloid
  sample (21 reads of 51; reported by DeepSomatic alone, with its germline
  verdict; NO_CALLER_PASS) and FLT3 p.Asp835Tyr in the mixed phenotype sample
  (2 reads of 38, DeepSomatic alone; LOW_ALT_READS; OncoKB "Oncogenic").
- Selected rows flagged as differing from VEP by at least one service:
  13 / 23 / 16, none a PASS row. By service: VariantValidator 0 / 0 / 0,
  GeneBe 11 / 18 / 14, MobiDetails 0 / 0 / 0, OncoKB 3 / 5 / 2. Nearly all
  come from the service reading the variant on another transcript. Four are
  on the same transcript: OncoKB reads an intronic variant near a splice site
  as a splice-region variant where VEP does not; three of these are the rows
  OncoKB calls "Likely Oncogenic" (finding 5 above), which is why. "Not
  compared" is frequent and expected: MobiDetails holds about a quarter of
  the selected variants, and OncoKB states a consequence only for genes it
  curates.
- OncoVI clone: at the pinned commit, no tracked file changed. The two files
  that differ are added files, the decompressed copies of two resource files
  the commit holds compressed. The check passes as "pin plus the 2 recorded
  added files".

### Open, for the laboratory

- **The earlier Clair3-only path (VEP_ANNOTATE_CLAIR3, FILTER_AL_REPORT) still
  runs beside the new one on aWGS_AL_v2 and still feeds the report on this
  panel. It is retired in the reporting phase.** Until then the report does
  not show the union tables.
- "Any somatic clinical impact entry" brings common polymorphisms into the
  selection (previous section). If only some tiers should do that, the rule
  is one row of the selection table.
- The difference flag ignores the version of a transcript (NM_x.4 against
  NM_x.5 is the same transcript to the rule); both versions are in the
  columns.
- The services, DeepSomatic and OncoVI steps have not yet run under Nextflow
  (previous section "Not yet run for real").


## Germline (part C)

Limit: regression and scratch runs only. Every sample is a tumour with no
matched normal, so nothing below proves a germline origin; the tables say so
on every row. The wording of the flag is "possible germline", nothing
stronger.

### What runs now on aWGS_AL_v2 (legacy panels unchanged)

| step | where | commit |
|---|---|---|
| the panel's 91 germline-role genes as a table derived from the bundle's gene table (MD5 of the source in its header, `--check` reproduces it) | `bin/derive_gene_roles.py`, `assets/aWGS_AL_v2_germline_genes.tsv`, panel key `germline_genes` | 0f271d9, ca8cab5 |
| column `germline_role_gene` and flag `possible_germline` (with `possible_germline_evidence`) on every row of the all-rows and PASS tables; no row moved or dropped, Filter unchanged | LABEL_SMALL_VARIANTS, `assets/small_variant_flags.tsv` | 0f271d9 |
| germline candidates table: every Clair3 call in those genes, with zygosity, phase set and haplotype from the phased call file, and all annotation columns | GERMLINE_CANDIDATES, `assets/germline_candidate_rules.tsv` | 81f6d07 |
| structural variants with a breakend inside such a gene, or a deletion or duplication spanning one | GERMLINE_GENE_SV | 81f6d07 |

`params.germline_disclosure` (default true) writes neither table when false.
The flag in the small-variant tables is a caution on a somatic row and is not
switched by it.

### For the laboratory to decide

- The two allele-fraction values of the flag: 0.30 to 0.70, and 0.85 or
  above. Measured on the three samples: of the common autosomal sites Clair3
  genotypes heterozygous at 20 reads or more, 96 to 99% lie between 0.30 and
  0.70 (5th to 95th percentile 0.34 to 0.63; widest in the acute myeloid
  sample); of those it genotypes homozygous, 96 to 97% lie at 0.85 or above.
- Three further rules are in the flags table, not active: the germline
  verdict of DeepSomatic, the non-somatic verdict of ClairS-TO, and presence
  in gnomAD.
- Whether `germline_disclosure` should default to true.

### Scratch results (B-lymphoblastic / acute myeloid / mixed phenotype)

- PASS rows carrying the flag: 12 of 15, 17 of 17, 23 of 28. The known
  somatic NRAS p.Gln61His carries it: at 49 to 90% blasts a clonal
  heterozygous somatic variant has the allele fraction of a germline one.
  The flag is a caution on the row, not a finding.
- Germline candidates: 9,396 / 9,354 / 9,342 rows; 17 / 29 / 19 in the
  selection; 4 / 2 / 3 with Filter PASS; none with a ClinVar pathogenic or
  likely pathogenic classification. About 53 to 55% of the rows are phased.
- Structural rows in these genes: 117 / 114 / 106; reportable 12 / 2 / 2.

### Open (phase 6 of the brief, not done here)

- Intragenic deletions and duplications and loss of heterozygosity in these
  genes: copy number is parked (first section of this note).
- Read-level handling of pseudogene and gene-conversion alleles.
- Genetic rescue in bone marrow failure and the clonal haematopoiesis
  markers of aplastic anaemia; both need copy number and allelic state.
- The reproduction of the gene table from the bundle is checked by
  `bin/derive_gene_roles.py --check`, by hand: the bundle is not in the
  repository, so the pipeline's own gate checks the table's checksum only.
- The two processes have run under Nextflow as stubs only; their scripts ran
  by hand on the three samples. First real run: the closing run of the phase.

## Correction of 22 Dec 2026: two rules only (supersedes the rule and flag text of parts B and C above)

Decision: no hard filtering and no evidence rules; the reader decides germline
or somatic, pathogenic or benign. Wherever the sections above describe
NO_CALLER_PASS, LOW_ALT_READS, LOW_CALLERS, the ClinVar benign label,
OFF_PANEL or EXCLUDED_LOCUS as labels, the column Filter_all, the selection
table or the flag possible_germline, that text is history: all of it is
removed from code, assets, parameters and tests (commit "Small variants: two
rules only").

As built:

- `assets/small_variant_filters.tsv` holds the two rules, taken from the
  targeted pipeline's variant filter. (1) common: highest population frequency
  above 0.01 (gnomAD v4.1 genomes and exomes, every population); no frequency
  is never common; tried first. (2) non-exonic: no consequence of the kept set
  of 14 terms, unless ClinVar reads Pathogenic or Likely_pathogenic.
- Filter has three values: PASS, common, non-exonic. The all-rows table is
  otherwise as before (compressed, indexed, no empty cell).
- The PASS table is the PASS rows with every column: each caller's verdict,
  reads, depth and fraction; panel membership and excluded locus are columns.
- OncoVI and the outside services receive exactly the PASS rows.
- The germline candidates table is the PASS rows of the genes with the
  germline role, whichever caller calls them, with the tumour-sample statement
  on each row. No column interprets origin.
- Columns that are arithmetic over the callers and stay: n_callers_pass,
  best_alt_reads, best_depth, best_allele_fraction. The per-service
  differs-from-VEP columns stay (decision 4 of the earlier message).

Regression on the three December samples (scratch run of the real scripts,
services live; limit: regression only, truth is the laboratory's to judge):

| sample | PASS before | PASS now | of these on panel genes | common | non-exonic | germline candidates |
|---|---|---|---|---|---|---|
| B-lymphoblastic | 15 | 171 | 32 | 268,191 | 18,886 | 6 |
| acute myeloid | 17 | 282 | 119 | 269,578 | 20,576 | 6 |
| mixed phenotype | 28 | 178 | 48 | 266,030 | 20,948 | 7 |

No row is PASS through the ClinVar exception in these samples. Every known
variant reads PASS: in the acute myeloid case NRAS p.Gln61His, PAX5
p.Ile289Phe, FLT3 p.Ala352Pro, KDM6B p.Ser271Gly, SETBP1 p.Glu1403Asp (all
three callers); in the mixed phenotype case FLT3 p.Asp835Glu (three callers)
and WT1 p.Thr382ArgfsTer9 (Clair3 alone).

Open: PASS now includes rows of genes outside the panel (calls come from the
whole genome; on_panel is a column). Synonymous variants are in the kept set
as in the targeted pipeline (about a third of the PASS rows). The old
Clair3-only path still feeds the report; retired in the reporting phase.
`germline_disclosure` defaults to true; not yet confirmed.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {'assets/small_variant_filters.tsv': [('# The two rules of the small-variant tables (bin/small_variant_table.py),\n# taken from the targeted pipeline (nf-core-tspipe, bin/variant_filter.py).\n# They give every row its Filter label: PASS, common or non-exonic. No row is\n', '# The rules of the small-variant tables (bin/small_variant_table.py). The\n# frequency and the exonic rule are taken from the targeted pipeline\n# (nf-core-tspipe, bin/variant_filter.py). They give every row its Filter\n# label, tried in this order: off panel, common, non-exonic, PASS. No row is\n'), ('#\n# 1. common_above: a row whose highest population frequency (gnomAD v4.1\n', '#\n# 0. off_panel_padding: a row no base of which lies inside a panel interval\n#    (the hg38 panel BED of the run) padded by this number of bases on each\n#    side reads "off panel". The value is the padding of the gnomAD extract\n#    (its VERSION.tsv: panel intervals padded by 1 kb), so that a row inside\n#    is a row whose population frequency was looked up.\n# 1. common_above: a row whose highest population frequency (gnomAD v4.1\n'), ('rule\tcolumn\tvalue\ncommon_above\tmax_population_frequency\t0.01\n', 'rule\tcolumn\tvalue\noff_panel_padding\tpanel_bed\t1000\ncommon_above\tmax_population_frequency\t0.01\n')], 'bin/label_small_variants.py': [('The Filter column is not made here. It comes with the table (PASS, common or\nnon-exonic, written by bin/small_variant_table.py from the two rules of the\n', 'The Filter column is not made here. It comes with the table (off panel, common,\nnon-exonic or PASS, written by bin/small_variant_table.py from the rules of the\n'), ('FILTER_VALUES = ("PASS", "common", "non-exonic")\n', 'FILTER_VALUES = ("off panel", "common", "non-exonic", "PASS")\n')], 'bin/small_variant_table.py': [('  Filter                     PASS, common or non-exonic: the two rules of the\n                             filters table, in that order; a label, no row is\n                             removed. common: highest population frequency\n', '  Filter                     off panel, common, non-exonic or PASS: the rules\n                             of the filters table, in that order; a label, no\n                             row is removed. off panel: the row lies outside\n                             the panel intervals padded by the value of the\n                             table. common: highest population frequency\n'), ('import argparse\nimport csv\n', 'import argparse\nimport bisect\nimport csv\n'), ('__version__ = "0.3.0"\nPASS, COMMON, NON_EXONIC = "PASS", "common", "non-exonic"\n', '__version__ = "0.4.0"\nOFF_PANEL, PASS, COMMON, NON_EXONIC = "off panel", "PASS", "common", "non-exonic"\n'), ('    """The two rules: common_above (column, value); exonic (column, kept\n', '    """The rules: off_panel_padding (bases added to each side of a panel\n    interval); common_above (column, value); exonic (column, kept\n'), ('    rules = {"exonic": set(), "unless": [], "common": None}\n', '    rules = {"exonic": set(), "unless": [], "common": None, "padding": None}\n'), ('            rules["common"] = (col, float(val))\n        elif rule == "exonic":\n', '            rules["common"] = (col, float(val))\n        elif rule == "off_panel_padding":\n            if rules["padding"] is not None or not val.isdigit():\n                raise TableError(f"{path}: off_panel_padding is given once, as a whole number of bases")\n            rules["padding"] = int(val)\n        elif rule == "exonic":\n'), ('    if rules["common"] is None or not rules["exonic"]:\n        raise TableError(f"{path}: common_above and exonic are required")\n', '    if rules["common"] is None or not rules["exonic"] or rules["padding"] is None:\n        raise TableError(f"{path}: off_panel_padding, common_above and exonic are required")\n'), ('    return rules\n\n', '    return rules\n\n\ndef load_panel_intervals(path, padding):\n    """chrom -> (starts, ends) of the panel intervals, each padded and the\n    overlapping ones merged (0-based, half-open)."""\n    raw = {}\n    for ln in open(path):\n        if not ln.strip() or ln.startswith(("#", "track", "browser")):\n            continue\n        c = ln.rstrip("\\n").split("\\t")\n        raw.setdefault(c[0], []).append((max(0, int(c[1]) - padding), int(c[2]) + padding))\n    if not raw:\n        raise TableError(f"{path}: no interval")\n    panel = {}\n    for chrom, spans in raw.items():\n        merged = []\n        for s, e in sorted(spans):\n            if merged and s <= merged[-1][1]:\n                merged[-1][1] = max(merged[-1][1], e)\n            else:\n                merged.append([s, e])\n        panel[chrom] = ([m[0] for m in merged], [m[1] for m in merged])\n    return panel\n\n\ndef inside_panel(panel, chrom, pos, ref):\n    """True when any base of the reference allele lies in a padded interval."""\n    if chrom not in panel:\n        return False\n    starts, ends = panel[chrom]\n    first, last = int(pos) - 1, int(pos) - 1 + max(1, len(ref))\n    i = bisect.bisect_left(starts, last) - 1\n    return i >= 0 and ends[i] > first\n\n'), ('def label(row, rules):\n    """(Filter, reason). The frequency rule first, as in the targeted pipeline."""\n', 'def label(row, rules, panel):\n    """(Filter, reason). Off panel first; then the frequency rule before the\n    consequence rule, as in the targeted pipeline."""\n    if not inside_panel(panel, row["chrom"], row["pos"], row["ref"]):\n        return OFF_PANEL, f"outside the panel intervals padded by {rules[\'padding\']} bases"\n'), ('    ap.add_argument("--filters-table", required=True, type=Path)\n    ap.add_argument("--sample", required=True)\n', '    ap.add_argument("--filters-table", required=True, type=Path)\n    ap.add_argument("--panel-bed", required=True, type=Path,\n                    help="panel intervals; a row outside them, padded as the filters table says, reads \'off panel\'")\n    ap.add_argument("--sample", required=True)\n'), ('        rules = load_filters(args.filters_table)\n        info_ids, csq, notes = [], None, []\n', '        rules = load_filters(args.filters_table)\n        panel = load_panel_intervals(args.panel_bed, rules["padding"])\n        info_ids, csq, notes = [], None, []\n'), ('                              f"variant, MANE Select first; no row removed\\n")\n                    w = csv.DictWriter(out, fieldnames=cols, delimiter="\\t",\n', '                              f"variant, MANE Select first; no row removed\\n")\n                    out.write(f"# Filter, tried in this order: {OFF_PANEL} (outside the panel intervals "\n                              f"padded by {rules[\'padding\']} bases), {COMMON} ({rules[\'common\'][0]} above "\n                              f"{rules[\'common\'][1]:g}), {NON_EXONIC}, {PASS}\\n")\n                    w = csv.DictWriter(out, fieldnames=cols, delimiter="\\t",\n'), ('                row["Filter"], why = label(row, rules)\n', '                row["Filter"], why = label(row, rules, panel)\n')], 'modules/local/annotate_small_variants.nf': [('        --filters-table   ${filters_table} \\\\\n        --sample          ${meta.id} \\\\\n', '        --filters-table   ${filters_table} \\\\\n        --panel-bed       ${panel_bed} \\\\\n        --sample          ${meta.id} \\\\\n')], 'modules/local/label_small_variants.nf': [('// The Filter column (PASS, common, non-exonic) comes with the table and is\n', '// The Filter column (off panel, common, non-exonic, PASS) comes with the table and is\n')], 'tests/test_label_small_variants.py': [('  2. a Filter value other than PASS, common, non-exonic is refused, and so\n', '  2. a Filter value other than off panel, common, non-exonic, PASS is refused, and so\n'), ('        row(80, "One", ("PASS", "9", "30", "0.3"), None, "IGQ1", "missense_variant", "PASS"),\n', '        row(80, "One", ("PASS", "9", "30", "0.3"), None, "IGQ1", "missense_variant", "off panel"),\n'), ('          a["50"]["Filter"] == "PASS" and a["80"]["Filter"] == "PASS" and a["80"]["excluded_locus"] == "yes")\n', '          a["50"]["Filter"] == "PASS" and a["80"]["Filter"] == "off panel" and a["80"]["excluded_locus"] == "yes")\n'), ('          and counts == {"PASS": "7", "common": "2", "non-exonic": "1"}, counts)\n', '          and list(counts.items()) == [("off panel", "1"), ("common", "2"), ("non-exonic", "1"), ("PASS", "6")], counts)\n')], 'tests/test_small_variant_annotation.py': [('        "rule\\tcolumn\\tvalue\\n"\n        "common_above\\tmax_population_frequency\\t0.01\\n"\n', '        "rule\\tcolumn\\tvalue\\n"\n        "off_panel_padding\\tpanel_bed\\t50\\n"\n        "common_above\\tmax_population_frequency\\t0.01\\n"\n'), ('    p = subprocess.run([sys.executable, str(TABLE), "--in-vcf", str(tmp / "v.vcf"), "--sources-table",\n', '    # panel: one interval whose padded start is the base of the first row, and a second that\n    # the padding joins to it\n    (tmp / "panel.bed").write_text("chrT\\t149\\t450\\nchrT\\t500\\t850\\n")\n    TABLE_ARGS = [sys.executable, str(TABLE), "--panel-bed", str(tmp / "panel.bed")]\n    p = subprocess.run(TABLE_ARGS + ["--in-vcf", str(tmp / "v.vcf"), "--sources-table",\n'), ('    check("only the three labels", {x["Filter"] for x in t.values()} == {"PASS", "common", "non-exonic"})\n', '    check("only the four labels", {x["Filter"] for x in t.values()} == {"off panel", "PASS", "common", "non-exonic"})\n    check("the order of the labels is stated above the header",\n          any("tried in this order: off panel" in n and "padded by 50 bases" in n for n in notes), notes[-1])\n'), ('    check("a row with no frequency is never common", o["Filter"] == "PASS")\n', '    check("outside the padded panel intervals: off panel, whatever its consequence", o["Filter"] == "off panel" and\n          o["in_selection"] == "no" and "padded by 50 bases" in o["selection_reason"], o["selection_reason"])\n    check("a row with no frequency is never common", b["max_population_frequency"] == "" and b["Filter"] == "PASS")\n    # without padding the first row lies one base before the interval; a deletion that\n    # reaches into an interval is inside\n    (tmp / "sel0.tsv").write_text((tmp / "sel.tsv").read_text().replace("panel_bed\\t50", "panel_bed\\t0"))\n    (tmp / "panel0.bed").write_text("chrT\\t149\\t250\\nchrT\\t401\\t850\\n")\n    subprocess.run([sys.executable, str(TABLE), "--panel-bed", str(tmp / "panel0.bed"), "--in-vcf", str(tmp / "v.vcf"),\n                    "--sources-table", str(tmp / "sources.tsv"), "--filters-table", str(tmp / "sel0.tsv"),\n                    "--sample", "S", "--out", str(tmp / "t0.tsv")], check=True, capture_output=True)\n    body0 = [l.split("\\t") for l in (tmp / "t0.tsv").read_text().splitlines() if not l.startswith("#")]\n    t0 = {(int(x[2]), x[3], x[4]): dict(zip(body0[0], x)) for x in body0[1:]}\n    check("off panel is tried first: a common row outside reads off panel", t0[(100, "A", "G")]["Filter"] == "off panel")\n    check("a row inside an interval, and a row between two intervals",\n          t0[(200, "C", "T")]["Filter"] != "off panel" and t0[(300, "G", "GA")]["Filter"] == "off panel")\n    check("a deletion whose last base lies in an interval is inside", t0[(400, "TCA", "T")]["Filter"] == "non-exonic",\n          t0[(400, "TCA", "T")]["Filter"])\n    check("rows inside keep their label", all(t0[k]["Filter"] == t[k]["Filter"] for k in t\n                                              if t0[k]["Filter"] != "off panel"))\n'), ('    subprocess.run([sys.executable, str(TABLE), "--in-vcf", str(tmp / "v.vcf"), "--sources-table",\n', '    subprocess.run(TABLE_ARGS + ["--in-vcf", str(tmp / "v.vcf"), "--sources-table",\n'), ('        q = subprocess.run([sys.executable, str(TABLE), "--in-vcf", str(tmp / "v.vcf"), "--sources-table",\n', '        q = subprocess.run(TABLE_ARGS + ["--in-vcf", str(tmp / "v.vcf"), "--sources-table",\n'), ('    subprocess.run([sys.executable, str(TABLE), "--in-vcf", str(tmp / "v2.vcf"), "--sources-table",\n', '    subprocess.run(TABLE_ARGS + ["--in-vcf", str(tmp / "v2.vcf"), "--sources-table",\n'), ('check("the pipeline\'s table: two rules and the exception, nothing else",\n      {r[0] for r in real} == {"common_above", "exonic", "exonic_unless"} and\n', 'check("the pipeline\'s table: the padding, two rules and the exception, nothing else",\n      {r[0] for r in real} == {"off_panel_padding", "common_above", "exonic", "exonic_unless"} and\n      [r[2] for r in real if r[0] == "off_panel_padding"] == ["1000"] and\n')]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "off_panel_label_v1", ".offpanel.bak", EDITS))
