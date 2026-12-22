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

EDITS = {'conf/modules.config': [('    }\n    withName: ICHORCNA {\n', '    }\n    withName: QUERY_VARIANT_SERVICES {\n        publishDir = [ path: { "${params.outdir}/hg38/calls/small_variants/${meta.id}" },\n                       mode: \'copy\', pattern: \'*.services.tsv\' ]\n    }\n    withName: ICHORCNA {\n')], 'nextflow.config': [('\n    // ===== ichorCNA (hg38 large CNV) =====\n', '\n    // ===== Outside services for the selected rows =====\n    // Services, order, default addresses, pauses and the names of the\n    // environment variables that hold credentials: the table. An address is\n    // replaced here without a code change, for example\n    //   variant_service_endpoints = [VariantValidator: \'http://localhost:5001\']\n    variant_services          = "${projectDir}/assets/variant_services.tsv"\n    variant_service_endpoints = [:]\n    // One cache for all samples and runs; holds answers only.\n    variant_service_cache     = \'/goast/leukemia_awgs_refs/service_cache\'\n    // true: read the cache only, send nothing.\n    variant_services_offline  = false\n\n    // ===== ichorCNA (hg38 large CNV) =====\n'), ('    skip_oncovi            = false\n    skip_ichorcna          = false\n', '    skip_oncovi            = false\n    skip_variant_services  = false\n    skip_ichorcna          = false\n')], 'subworkflows/local/hg38_track.nf': [("include { SCORE_ONCOVI        } from '../../modules/local/score_oncovi.nf'\ninclude { panelPath           } from './utils.nf'\n", "include { SCORE_ONCOVI        } from '../../modules/local/score_oncovi.nf'\ninclude { QUERY_VARIANT_SERVICES } from '../../modules/local/query_variant_services.nf'\ninclude { panelPath           } from './utils.nf'\n"), ('                ch_small_variants = SCORE_ONCOVI.out.table\n            }\n        }\n    }\n', '                ch_small_variants = SCORE_ONCOVI.out.table\n            }\n\n            // Outside services for the selected rows: position and alleles\n            // only, through the shared cache.\n            if (!params.skip_variant_services) {\n                QUERY_VARIANT_SERVICES(ch_small_variants,\n                                       file(params.variant_services, checkIfExists: true))\n                ch_small_variants = QUERY_VARIANT_SERVICES.out.table\n            }\n        }\n    }\n')]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "variant_services_v1", ".services.bak", EDITS))
