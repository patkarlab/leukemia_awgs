#!/usr/bin/env bash
#
# compare_hg38_outputs.sh
#
# Compares the hg38-track results of one sample between two output trees of
# this pipeline: the tree from before a change and the tree from after it.
# Ported from mm-awgs-nextflow, where it compared the bash pipeline with the
# Nextflow port.
#
# What is compared
#   Clair3                 records, PASS and a digest of the record set
#                          (site, alleles, filter, genotype), for the merged
#                          and the phased VCF
#   VEP candidates table   row by row
#   clinical and filtered  row by row: every variant lost, gained or changed
#   variant tables         is listed; the tables of one caller, which only a
#                          panel without the report of a case has
#   clinical table of all  the same for the table of all callers (Filter PASS
#   callers                and the rows the pipeline adds) of a panel with the
#                          report of a case, and the rows under each Filter
#   ClairS-TO              records, PASS and digest, SNV and indel VCF
#   ichorCNA               tumour fraction and ploidy as written in
#                          params.txt, and the segment table row by row
#   focal tandem           one table per target, row by row
#   duplication
#
# It reads only. It never writes into either tree.
#
# Usage
#   bin/compare_hg38_outputs.sh <sample> <old_root> <new_root>
#
# Environment
#   PYTHON      python3 to use   [python3]
#
# Exit status
#   0   no difference
#   1   at least one difference
#   2   nothing to compare (neither tree holds a result for the sample), or
#       a usage or tool error
#
# The output names variants of a patient. Do not paste it into a tracked
# file or a commit message.

set -euo pipefail

BIN="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=bin/compare_common.sh
source "$BIN/compare_common.sh"

if [ $# -ne 3 ]; then
    echo "Usage: $0 <sample> <old_root> <new_root>" >&2
    exit 2
fi
SAMPLE="$1"; OLD="$2"; NEW="$3"

need_tools
for d in "$OLD" "$NEW"; do
    if [ ! -d "$d" ]; then echo "ERROR: not a directory: $d" >&2; exit 2; fi
done

echo "================================================================"
echo "hg38 track, sample: $SAMPLE"
echo "  old: $OLD"
echo "  new: $NEW"
echo "================================================================"

C3="hg38/clair3_phased/$SAMPLE/clair3_out"
banner "Clair3, merged output"
cmp_vcf "$OLD/$C3/merge_output.vcf.gz" "$NEW/$C3/merge_output.vcf.gz" small
banner "Clair3, phased output"
cmp_vcf "$OLD/$C3/phased_merge_output.vcf.gz" "$NEW/$C3/phased_merge_output.vcf.gz" small

VARIANT_KEY="chrom,pos,ref,alt,transcript"
VARIANT_SHOW="chrom,pos,ref,alt,gene,consequence,tumor_af"
ANN="hg38/calls/annotated_clair3/$SAMPLE"
banner "VEP candidates (rows)"
cmp_table "somatic candidates" \
    "$OLD/$ANN/$SAMPLE.somatic_candidates.tsv" \
    "$NEW/$ANN/$SAMPLE.somatic_candidates.tsv" --key "$VARIANT_KEY" --show "$VARIANT_SHOW"

FILT="hg38/calls/al_filtered/$SAMPLE/al_filtered"
banner "Filtered variant tables (rows)"
cmp_table "clinical variants" \
    "$(first_match "$OLD/$FILT" ".al_clinical.tsv")" \
    "$(first_match "$NEW/$FILT" ".al_clinical.tsv")" --key "$VARIANT_KEY" --show "$VARIANT_SHOW"
cmp_table "filtered variants" \
    "$(first_match "$OLD/$FILT" ".al_filtered.tsv")" \
    "$(first_match "$NEW/$FILT" ".al_filtered.tsv")" --key "$VARIANT_KEY" --show "$VARIANT_SHOW"
cmp_table "filter summary" \
    "$OLD/$FILT/al_filter_summary.tsv" "$NEW/$FILT/al_filter_summary.tsv"

ALL="hg38/calls/small_variants/$SAMPLE/$SAMPLE.small_variants"
if [ -e "$OLD/$ALL.pass.tsv" ] || [ -e "$NEW/$ALL.pass.tsv" ]; then
    banner "Clinical table of all callers (rows)"
    cmp_table "clinical variants, all callers" "$OLD/$ALL.pass.tsv" "$NEW/$ALL.pass.tsv" \
        --key "Chr,Start,End,Ref,Alt" --show "Chr,Start,Ref,Alt,Gene,Consequence,Filter,VAF_pct"
    cmp_table "rows under each Filter value" "$OLD/$ALL.filter_counts.tsv" "$NEW/$ALL.filter_counts.tsv" \
        --key "Filter"
fi

CTO="hg38/calls/clairs_to/$SAMPLE"
banner "ClairS-TO, SNV"
cmp_vcf "$OLD/$CTO/snv_$SAMPLE.vcf.gz" "$NEW/$CTO/snv_$SAMPLE.vcf.gz" small
banner "ClairS-TO, indel"
cmp_vcf "$OLD/$CTO/indel_$SAMPLE.vcf.gz" "$NEW/$CTO/indel_$SAMPLE.vcf.gz" small

ICH="hg38/calls/ichorcna/$SAMPLE/ichorcna_out"
banner "ichorCNA"
cmp_row "tumour fraction" \
    "$(colon_value "$OLD/$ICH/$SAMPLE.params.txt" "Tumor Fraction")" \
    "$(colon_value "$NEW/$ICH/$SAMPLE.params.txt" "Tumor Fraction")"
cmp_row "ploidy" \
    "$(colon_value "$OLD/$ICH/$SAMPLE.params.txt" "Ploidy")" \
    "$(colon_value "$NEW/$ICH/$SAMPLE.params.txt" "Ploidy")"
cmp_table "segments" "$OLD/$ICH/$SAMPLE.seg.txt" "$NEW/$ICH/$SAMPLE.seg.txt"

banner "Focal tandem duplication (rows per target)"
cmp_tables_by_glob "tandem duplication" \
    "$OLD/hg38/focal_dup" "$NEW/hg38/focal_dup" "$SAMPLE" ".tandem_dup.tsv"

finish "hg38 track, $SAMPLE"
