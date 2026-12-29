#!/usr/bin/env bash
#
# compare_t2t_outputs.sh
#
# Compares the T2T-track results of one sample between two output trees of
# this pipeline: the tree from before a change and the tree from after it.
# Ported from mm-awgs-nextflow, where it compared the bash pipeline with the
# Nextflow port. The fixed list of myeloma regions (IGH and its partners) is
# gone: the regions are the anchors of assets/al_fusion_anchors.tsv, placed
# from the panel BED.
#
# What is compared
#   Sniffles, CuteSV, Severus   records, PASS, per SVTYPE, breakends at each
#                               anchor, a digest of the record set
#   merged VCF                  the same, and the SUPP_VEC pattern counts
#   fusion tables               reportable junctions, the full annotated
#                               table and the translocation table, row by
#                               row: every junction lost, gained or changed
#                               is listed
#   focal duplication tables    one per target, row by row
#   gene and chromosome copy    row by row
#   number tables
#
# It reads only. It never writes into either tree.
#
# Usage
#   bin/compare_t2t_outputs.sh <sample> <old_root> <new_root>
#
#   <old_root>, <new_root>   the --outdir of each run (the directory that
#                            holds t2t/ and hg38/)
#
# Environment
#   PYTHON      python3 to use                        [python3]
#   ANCHORS     anchor table                          [assets/al_fusion_anchors.tsv]
#   PANEL_BED   chr-named T2T panel BED of the sample [assets/aWGS_AL_v2_t2t_chr.bed]
#               Set it for a sample run on a legacy panel.
#
# Exit status
#   0   no difference
#   1   at least one difference
#   2   nothing to compare (neither tree holds a result for the sample), or
#       a usage or tool error
#
# The output names junctions of a patient. Do not paste it into a tracked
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
ANCHORS="${ANCHORS:-$BIN/../assets/al_fusion_anchors.tsv}"
PANEL_BED="${PANEL_BED:-$BIN/../assets/aWGS_AL_v2_t2t_chr.bed}"

need_tools
for d in "$OLD" "$NEW"; do
    if [ ! -d "$d" ]; then echo "ERROR: not a directory: $d" >&2; exit 2; fi
done
for f in "$ANCHORS" "$PANEL_BED"; do
    if [ ! -s "$f" ]; then echo "ERROR: missing or empty: $f" >&2; exit 2; fi
done

echo "================================================================"
echo "T2T track, sample: $SAMPLE"
echo "  old: $OLD"
echo "  new: $NEW"
echo "  anchors: $ANCHORS"
echo "  panel:   $PANEL_BED"
echo "================================================================"

anchor_args=(--anchors "$ANCHORS" --panel-bed "$PANEL_BED")

banner "Sniffles2"
cmp_vcf "$OLD/t2t/calls/sniffles/$SAMPLE.sniffles.t2t.vcf.gz" \
        "$NEW/t2t/calls/sniffles/$SAMPLE.sniffles.t2t.vcf.gz" sv "${anchor_args[@]}"

banner "CuteSV"
cmp_vcf "$OLD/t2t/calls/cutesv/$SAMPLE.cutesv.t2t.vcf.gz" \
        "$NEW/t2t/calls/cutesv/$SAMPLE.cutesv.t2t.vcf.gz" sv "${anchor_args[@]}"

banner "Severus"
cmp_vcf "$OLD/t2t/calls/severus/$SAMPLE.severus.vcf" \
        "$NEW/t2t/calls/severus/$SAMPLE.severus.vcf" sv "${anchor_args[@]}"

banner "Merged VCF (SUPP_VEC bit order: Sniffles, CuteSV, Severus)"
cmp_vcf "$OLD/t2t/calls/merged/$SAMPLE.merged.vcf.gz" \
        "$NEW/t2t/calls/merged/$SAMPLE.merged.vcf.gz" sv --supp-vec "${anchor_args[@]}"

JUNCTION_KEY="sv_type,chrom_a,pos_a,chrom_b,pos_b"
JUNCTION_SHOW="sv_type,chrom_a,pos_a,gene_a,chrom_b,pos_b,gene_b,known_pair,tier,anchor,reportable"

banner "Fusion tables (rows)"
cmp_table "reportable junctions" \
    "$OLD/t2t/fusions/$SAMPLE.al_fusions.tsv" \
    "$NEW/t2t/fusions/$SAMPLE.al_fusions.tsv" \
    --key "$JUNCTION_KEY" --show "$JUNCTION_SHOW"
cmp_table "annotated junctions (all)" \
    "$OLD/t2t/fusions/$SAMPLE.leukemia_annotated.tsv" \
    "$NEW/t2t/fusions/$SAMPLE.leukemia_annotated.tsv" \
    --key "$JUNCTION_KEY" --show "$JUNCTION_SHOW"
cmp_table "translocations" \
    "$OLD/t2t/fusions/$SAMPLE.translocations.tsv" \
    "$NEW/t2t/fusions/$SAMPLE.translocations.tsv" \
    --key "$JUNCTION_KEY" --show "$JUNCTION_SHOW"

banner "Focal intragenic duplication (rows per target)"
cmp_tables_by_glob "intragenic duplication" \
    "$OLD/t2t/focal_dup" "$NEW/t2t/focal_dup" "$SAMPLE" ".intragenic_dup.tsv"

banner "Copy number from panel depth (rows)"
cmp_table "gene copy number" \
    "$OLD/t2t/gene_cnv/$SAMPLE.gene_cnv.tsv" \
    "$NEW/t2t/gene_cnv/$SAMPLE.gene_cnv.tsv" --key "region" --show "region,copy_number,call"
cmp_table "copy number segments" \
    "$OLD/t2t/gene_cnv/$SAMPLE.gene_cnv_segments.tsv" \
    "$NEW/t2t/gene_cnv/$SAMPLE.gene_cnv_segments.tsv" \
    --key "region,chrom,start,end" --show "region,chrom,start,end,copy_number,call"
cmp_table "chromosome copy number" \
    "$OLD/t2t/gene_cnv/$SAMPLE.chrom_cnv.tsv" \
    "$NEW/t2t/gene_cnv/$SAMPLE.chrom_cnv.tsv" --key "chrom" --show "chrom,copy_number,call"

finish "T2T track, $SAMPLE"
