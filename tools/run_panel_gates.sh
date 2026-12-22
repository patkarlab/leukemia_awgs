#!/usr/bin/env bash
# run_panel_gates.sh [repository]
#
# The panel-consistency gate on every panel and the code-symbol gate,
# called as the pipeline calls them. Run by tools/apply_review_rows.py after it has written the asset
# tables. Exits non-zero when any panel has an open finding.
#
# PYTHON may name the interpreter (default: python3 on the path).
set -u
R=${1:-$(cd "$(dirname "$0")/.." && pwd)}
A=$R/assets
PY=${PYTHON:-python3}
common=(--cytobands "$A/chm13v2.0_cytobands_allchrs.bed"
        --dictionary-table "$A/al_fusion_dictionary.tsv"
        --anchors "$A/al_fusion_anchors.tsv"
        --lesion-targets "$A/al_lesion_targets.tsv"
        --exceptions "$A/panel_consistency_exceptions.tsv" --strict)
status=0

"$PY" "$R/bin/check_panel_consistency.py" --panel AL_v2 --disease-scope ANY \
    --t2t-chr "$A/aWGS_AL_v2_t2t_chr.bed" \
    --t2t-nc "$A/aWGS_AL_v2_t2t_NC_forMaskedY.bed" \
    --hg38 "$A/aWGS_AL_v2_hg38_chr.bed" \
    --gene-model "$A/aWGS_AL_v2_t2t_genes_chr.bed" \
    --hg38-gene-model "$A/aWGS_AL_v2_hg38_genes_chr.bed" \
    --anchor-windows "$A/aWGS_AL_v2_anchor_windows.tsv" \
    "${common[@]}" | tail -1
[ "${PIPESTATUS[0]}" -eq 0 ] || status=1

for p in AML ALL; do
    "$PY" "$R/bin/check_panel_consistency.py" --panel "$p" --disease-scope "$p" \
        --t2t-chr "$A/${p}_panel_t2t_chr.bed" \
        --t2t-nc "$A/${p}_panel_t2t_NC.bed" \
        --hg38 "$A/${p}_panel_hg38.bed" \
        --gene-model "$A/${p}_gene_model_t2t.bed" \
        --targets "$A/${p}_panel_targets.tsv" \
        "${common[@]}" | tail -1
    [ "${PIPESTATUS[0]}" -eq 0 ] || status=1
done

# The code of the pipeline names no gene, sample or case.
( cd "$R" && "$PY" bin/check_code_symbols.py --base . \
    --code bin modules subworkflows workflows --labels-only tests \
    --gene-bed assets/aWGS_AL_v2_t2t_genes_chr.bed assets/AML_gene_model_t2t.bed assets/ALL_gene_model_t2t.bed \
    --gene-table assets/al_fusion_dictionary.tsv:partner_a assets/al_fusion_dictionary.tsv:partner_b \
                 assets/al_fusion_anchors.tsv:anchor assets/al_lesion_targets.tsv:gene \
    --patterns assets/code_scan_patterns.tsv \
    --exceptions assets/code_symbol_exceptions.tsv ) || status=1
exit $status
