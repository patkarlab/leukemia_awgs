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
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {'conf/modules.config': [('    }\n    withName: ICHORCNA {\n', '    }\n    withName: DEEPSOMATIC {\n        publishDir = [ path: { "${params.outdir}/hg38/calls/deepsomatic/${meta.id}" },\n                       mode: \'copy\', pattern: \'*.deepsomatic.{vcf.gz,vcf.gz.tbi,log}\' ]\n    }\n    withName: UNION_SMALL_VARIANTS {\n        publishDir = [ path: { "${params.outdir}/hg38/calls/small_variant_union/${meta.id}" },\n                       mode: \'copy\', pattern: \'*.small_variant_union.*\' ]\n    }\n    withName: ICHORCNA {\n')], 'conf/panels.config': [('            savana = true\n\n', '            savana = true\n            // Small variants: DeepSomatic runs beside Clair3 and ClairS-TO\n            // and the three call sets are joined, unfiltered, into one row\n            // per variant. A block without this key has neither step.\n            small_variant_union = true\n\n')], 'modules/local/clairs_to.nf': [('    tuple val(meta), path("clairs_to_out"),                                                emit: outdir\n', '    // No directory output: a process that declares a directory beside the\n    // files inside it publishes none of those files on this Nextflow version.\n')], 'nextflow.config': [('\n    // ===== ichorCNA (hg38 large CNV) =====\n', '\n    // ===== DeepSomatic and the small-variant union (hg38) =====\n    // Both run only on panels whose block sets small_variant_union = true.\n    deepsomatic_image         = \'google/deepsomatic:1.10.0\'\n    deepsomatic_model         = \'ONT_TUMOR_ONLY\'\n    deepsomatic_threads       = 32\n    // Callers of the union: column prefix, allele-fraction tag, and the\n    // verdicts by which each caller says "not a variant".\n    small_variant_callers     = "${projectDir}/assets/small_variant_callers.tsv"\n\n    // ===== ichorCNA (hg38 large CNV) =====\n'), ('    skip_clairs_to         = false\n    skip_ichorcna          = false\n', '    skip_clairs_to         = false\n    skip_deepsomatic       = false\n    skip_small_variant_union = false\n    skip_ichorcna          = false\n')], 'subworkflows/local/hg38_track.nf': [(' *   FLT3-ITD    dedicated caller; general-purpose callers under-call these\n *\n', ' *   FLT3-ITD    dedicated caller; general-purpose callers under-call these\n *   DeepSomatic and the small-variant union, on panels that ask for them\n *\n'), ("include { FOCAL_TANDEM_DUP    } from '../../modules/local/focal_tandem_dup.nf'\ninclude { panelPath           } from './utils.nf'\n", "include { FOCAL_TANDEM_DUP    } from '../../modules/local/focal_tandem_dup.nf'\ninclude { DEEPSOMATIC         } from '../../modules/local/deepsomatic.nf'\ninclude { UNION_SMALL_VARIANTS } from '../../modules/local/union_small_variants.nf'\ninclude { panelPath           } from './utils.nf'\n"), ('\n    emit:\n', '\n    // Small-variant union, for panels whose block sets\n    // small_variant_union = true: every record of every caller, one row per\n    // variant, each caller\'s verdict and figures beside it. Nothing is\n    // filtered. A block without the key runs neither DeepSomatic nor the\n    // union. The caller names are rows of params.small_variant_callers.\n    ch_union = Channel.empty()\n    if (!params.skip_small_variant_union && !params.skip_clair3_phased) {\n        ch_calls = CLAIR3_PHASED.out.merge_output\n            .filter { meta, vcf, tbi -> params.panels[meta.panel]?.small_variant_union }\n            .map    { meta, vcf, tbi -> tuple(meta, [["Clair3=${vcf.name}"], [vcf, tbi]]) }\n        if (!params.skip_clairs_to) {\n            ch_calls = ch_calls.mix(\n                CLAIRS_TO.out.snv_vcf.join(CLAIRS_TO.out.indel_vcf, by: 0)\n                    .filter { meta, snv, snv_tbi, indel, indel_tbi -> params.panels[meta.panel]?.small_variant_union }\n                    .map    { meta, snv, snv_tbi, indel, indel_tbi ->\n                        tuple(meta, [["ClairS-TO=${snv.name}", "ClairS-TO=${indel.name}"],\n                                     [snv, snv_tbi, indel, indel_tbi]]) })\n        }\n        if (!params.skip_deepsomatic) {\n            DEEPSOMATIC(with_bed.filter { meta, bam, bai, bed -> params.panels[meta.panel]?.small_variant_union })\n            ch_calls = ch_calls.mix(\n                DEEPSOMATIC.out.vcf.map { meta, vcf, tbi ->\n                    tuple(meta, [["DeepSomatic=${vcf.name}"], [vcf, tbi]]) })\n        }\n        UNION_SMALL_VARIANTS(\n            ch_calls.groupTuple(by: 0, size: [true, !params.skip_clairs_to, !params.skip_deepsomatic].count { it })\n                .map { meta, sets ->\n                    def ordered = sets.sort { a, b -> a[0][0] <=> b[0][0] }\n                    tuple(meta, ordered.collectMany { it[0] }, ordered.collectMany { it[1] })\n                },\n            file(params.small_variant_callers, checkIfExists: true),\n            file(params.hg38_fasta, checkIfExists: true),\n            file(params.hg38_fai,   checkIfExists: true)\n        )\n        ch_union = UNION_SMALL_VARIANTS.out.vcf\n    }\n\n    emit:\n'), ('    clairs_to_outdir     = params.skip_clairs_to     ? Channel.empty() : CLAIRS_TO.out.outdir\n', '    small_variant_union  = ch_union\n')], 'subworkflows/local/utils.nf': [("                    'collapse_bnd_mates', 'nanomonsv', 'savana']\n", "                    'collapse_bnd_mates', 'nanomonsv', 'savana',\n                    'small_variant_union']\n")]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "small_variant_union_v1", ".smallunion.bak", EDITS))
