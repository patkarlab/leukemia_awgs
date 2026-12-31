#!/usr/bin/env bash
# run_panel_gates.sh [repository]
#
# The panel-consistency gate on every panel and the code-symbol gate,
# called as the pipeline calls them. Run by tools/apply_review_rows.py after it has written the asset
# tables. Exits non-zero when any panel has an open finding.
#
# A panel whose files lie in a folder outside the repository (key folder of its
# block in conf/panels.config) is checked where that folder is, with the tables
# its block names; its genes are then looked for in the code as well.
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

# Panels with a folder of their own: the arguments of both checks, from the block.
more_beds=() more_tables=()
while IFS=$'\t' read -r p folder scope chr nc hg38 model hg38_model windows dictionary anchors lesions exceptions; do
    [ -n "$p" ] || continue
    if [ ! -d "$folder" ]; then
        echo "$p: its folder is not on this machine; not checked"
        continue
    fi
    "$PY" "$R/bin/check_panel_consistency.py" --panel "$p" --disease-scope "$scope" \
        --t2t-chr "$chr" --t2t-nc "$nc" --hg38 "$hg38" --gene-model "$model" \
        --hg38-gene-model "$hg38_model" --anchor-windows "$windows" \
        --cytobands "$A/chm13v2.0_cytobands_allchrs.bed" --dictionary-table "$dictionary" \
        --anchors "$anchors" --lesion-targets "$lesions" --exceptions "$exceptions" --strict | tail -1
    [ "${PIPESTATUS[0]}" -eq 0 ] || status=1
    more_beds+=("$model")
    more_tables+=("$dictionary:partner_a" "$dictionary:partner_b" "$anchors:anchor" "$lesions:gene")
done < <(PYTHONPATH="$R/tests" "$PY" - <<'BLOCKS'
import panel_blocks as blocks
for name in blocks.having("folder"):
    said = blocks.value(name, "folder").replace("params.", "")
    cells = [name, blocks.FOLDERS[said], blocks.value(name, "disease_scope").strip("'")]
    for key in ("t2t_chr", "t2t_nc", "hg38", "gene_model_t2t", "hg38_genes", "anchor_windows",
                "fusion_dictionary", "fusion_anchors", "lesion_targets", "panel_consistency_exceptions"):
        cells.append(str(blocks.path(name, key)))
    print("\t".join(cells))
BLOCKS
)

# The code of the pipeline names no gene, sample or case.
( cd "$R" && "$PY" bin/check_code_symbols.py --base . \
    --code bin modules subworkflows workflows --labels-only tests \
    --gene-bed assets/aWGS_AL_v2_t2t_genes_chr.bed assets/AML_gene_model_t2t.bed assets/ALL_gene_model_t2t.bed ${more_beds[@]+"${more_beds[@]}"} \
    --gene-table assets/al_fusion_dictionary.tsv:partner_a assets/al_fusion_dictionary.tsv:partner_b \
                 assets/al_fusion_anchors.tsv:anchor assets/al_lesion_targets.tsv:gene ${more_tables[@]+"${more_tables[@]}"} \
    --patterns assets/code_scan_patterns.tsv \
    --exceptions assets/code_symbol_exceptions.tsv ) || status=1
exit $status
