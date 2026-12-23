#!/usr/bin/env python3
"""
Sex readings: every reading of a sample's sex, side by side.

The sex a sample is read with is that of SAMPLE_SEX. Three other steps
make a reading of their own, on other reads or by another measure, and
each was written in a different place or not at all: the counting step of
the copy number fit (reads on a window of Y, hg38 alignment), the allele
step (sites that two reads cover on X, hg38 alignment) and the gene-level
step (depth of the panel's bins on X, T2T alignment; in its log only).

New step SAMPLE_SEX_READINGS (bin/sample_sex_readings.py,
modules/local/sample_sex_readings.nf) writes <id>.sample_sex_readings.tsv
beside the sex table, under t2t/qc/<id>/: one row per reading, four rows.

  depth of X and Y      the figures of the sex table; limits of
                        assets/sample_sex_rules.tsv
  reads on Y            the density in the record of the counting step;
                        limits and window of assets/copy_number_rules.tsv
  two-read rate on X    sites off target that exactly two reads cover, on X
                        outside the regions present twice in either sex:
                        the share whose two reads differ, from the two-read
                        bin table of the allele step. One parent's X shows
                        no such site beyond the error rate. Limits: the two
                        rows of assets/copy_number_rules.tsv by which the
                        fit takes the single X of a male as its one-parent
                        level
  on-target depth of X  median depth of the panel's bins on X outside those
                        regions against the panel's autosomal bins, from
                        the per-bin table of the gene-level step

Each row gives the value, the limit, the file of the value, the rules table
and rows of the limit, what the reading shows, the sex that fits it (one
copy of X or one parent's X: male; two: female) and whether that is the
sex followed: agrees, disagrees, does not decide, or not compared where
the sex of the sample is not determined. The reading the sex rests on is
marked. A reading whose step did not run for the sample is written "not
available" with the reason; its limit is written all the same.

The table decides nothing and no step reads it. It runs for every sample
that SAMPLE_SEX reads, the samples of the legacy panels included: one new
file, no existing file changed. For a panel without the copy number fit or
without a rules table of the gene-level step, those readings are "not
available".

One limit had no row: the figure by which the gene-level script calls a
sample "one X" or "two X" in its log (0.75) is a constant of that script.
It is now the row on_target_two_x_min_x_to_autosome of
assets/sample_sex_rules.tsv, provisional, and the readings step takes it
from there. The script's log message is left as it is until the gene-level
step takes its expected copies from SAMPLE_SEX. bin/sample_sex.py does not
read the new row.

The reading of the record of the counting step is checked against the
limits quoted beside it: a rules table that does not give the reading the
record holds is refused, so the table cannot quote limits the step did not
use.

Two details differ from the steps the readings come from, on purpose. The
fit counts the two-read sites of the whole of X; this table leaves out the
bins that touch a region present twice in either sex, where a male sample
can show two alleles. The gene-level step's own figure is the median of
all its bins on X; this table leaves out the bins inside those regions.

The copy number subworkflow hands out the record of the counting step and
the two-read bin table, the T2T subworkflow the per-bin table of the
gene-level step. The three are joined to the sex table as remainders, so
that a sample without one of them keeps its row.

tests/test_sample_sex_readings.py: 57 checks on constructed input: the
four rows of a male sample; bins that touch a two-copy region left out,
for the reference asked for; readings that disagree and that do not
decide, at and beside each limit; a sample that follows the sheet; a
sample not determined; inputs not given; ten refusals; the limits as
rows of the two rules tables and none in the script; the module, the
wiring and the publishing.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {'assets/sample_sex_rules.tsv': [('#                         decides nothing\n# x_two_copy_regions_<reference>\n', "#                         decides nothing\n# on_target_two_x_min_x_to_autosome\n#                         no rule of the step above: the limit by which the\n#                         table of readings (bin/sample_sex_readings.py)\n#                         reads the depth of the panel's bins on X against\n#                         the panel's autosomal bins, as the gene-level step\n#                         measures it. At or above it the reading shows two\n#                         copies of X. Provisional, no basis recorded: it is\n#                         the figure in the message of the gene-level script.\n#                         Three male samples of this assay read 0.49 to 0.56\n#                         (the highest in the sample with a gain over part of\n#                         X). The reading decides nothing.\n# x_two_copy_regions_<reference>\n"), ('min_autosomal_reads\t1000000\nx_two_copy_regions_hg38\tchrX:10001-2781479,chrX:155701383-156030895\n', 'min_autosomal_reads\t1000000\non_target_two_x_min_x_to_autosome\t0.75\nx_two_copy_regions_hg38\tchrX:10001-2781479,chrX:155701383-156030895\n')], 'conf/modules.config': [("                       pattern: '*.sample_sex.tsv' ]\n    }\n", '                       pattern: \'*.sample_sex.tsv\' ]\n    }\n    // The readings of the sex that the steps make, beside the sex followed.\n    withName: SAMPLE_SEX_READINGS {\n        publishDir = [ path: { "${params.outdir}/t2t/qc/${meta.id}" }, mode: \'copy\', overwrite: true,\n                       pattern: \'*.sample_sex_readings.tsv\' ]\n    }\n')], 'subworkflows/local/copy_number.nf': [('    bins        = COPY_NUMBER_BINS.out.bins\n    hypotheses  = COPY_NUMBER_FIT.out.index\n', '    bins        = COPY_NUMBER_BINS.out.bins\n    bins_record   = COPY_NUMBER_BINS.out.record                  // meta, the record of the counting step\n    two_read_bins = COPY_NUMBER_ALLELES.out.counts               // meta, the two-read bin table of the allele step\n        .map { meta, two_read, _sites -> tuple(meta, two_read) }\n    hypotheses  = COPY_NUMBER_FIT.out.index\n')], 'subworkflows/local/t2t_track.nf': [('    gene_cnv      = params.skip_gene_cnv    ? Channel.empty() : GENE_CNV.out.genes\n    sniffles_vcf  = params.skip_sv_calling ? Channel.empty() : SNIFFLES.out.vcf\n', '    gene_cnv      = params.skip_gene_cnv    ? Channel.empty() : GENE_CNV.out.genes\n    gene_cnv_bins = params.skip_gene_cnv    ? Channel.empty() : GENE_CNV.out.bins   // written with a rules table only\n    sniffles_vcf  = params.skip_sv_calling ? Channel.empty() : SNIFFLES.out.vcf\n')], 'workflows/al_awgs.nf': [("include { SAMPLE_SEX    } from '../modules/local/sample_sex.nf'\ninclude { COPY_NUMBER   } from '../subworkflows/local/copy_number.nf'\n", "include { SAMPLE_SEX    } from '../modules/local/sample_sex.nf'\ninclude { SAMPLE_SEX_READINGS } from '../modules/local/sample_sex_readings.nf'\ninclude { COPY_NUMBER   } from '../subworkflows/local/copy_number.nf'\n"), ('                    HG38_TRACK.out.ichorcna_seg)\n    }\n', '                    HG38_TRACK.out.ichorcna_seg)\n    }\n\n    // The readings of a sample\'s sex that the steps make, side by side, for\n    // every sample SAMPLE_SEX read: that step\'s own, the reading of the\n    // counting step and of the allele step of the copy number fit, and the\n    // reading of the gene-level step. A step that did not run for a sample\n    // leaves its reading "not available". The table decides nothing and no\n    // step reads it.\n    if (!params.skip_t2t_track) {\n        copy_number_ran = params.copy_number && !params.skip_hg38_track\n        SAMPLE_SEX_READINGS(\n            SAMPLE_SEX.out.sex\n                .join(copy_number_ran ? COPY_NUMBER.out.bins_record   : Channel.empty(), by: 0, remainder: true)\n                .join(copy_number_ran ? COPY_NUMBER.out.two_read_bins : Channel.empty(), by: 0, remainder: true)\n                .join(T2T_TRACK.out.gene_cnv_bins,                                       by: 0, remainder: true)\n                .filter { row -> row[1] != null }\n                .map { row -> tuple(row[0], row[1], row[2] ?: [], row[3] ?: [], row[4] ?: []) },\n            file(params.sample_sex_rules,  checkIfExists: true),\n            file(params.copy_number_rules, checkIfExists: true)\n        )\n    }\n')]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "sample_sex_readings_v1", ".sexreadings.bak", EDITS))
