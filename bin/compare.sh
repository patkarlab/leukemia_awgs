#!/usr/bin/env bash
#
# compare.sh
#
# The regression comparison of two output trees of this pipeline: runs
# compare_t2t_outputs.sh and compare_hg38_outputs.sh for each sample and
# exits non-zero on any difference. It says what changed between two runs.
# It does not say which run is right: that is judged against orthogonal
# results, outside this script.
#
# Usage
#   bin/compare.sh [--track both|t2t|hg38] <old_root> <new_root> [sample ...]
#
#   <old_root>   --outdir of the run before the change
#   <new_root>   --outdir of the run after it
#   sample       sample ids to compare. Default: every sample found in
#                either tree (from the annotated fusion tables and the
#                Clair3 directories), so a sample present in one tree only
#                is reported and not skipped.
#   --track      compare one track only, for runs made with
#                --skip_t2t_track or --skip_hg38_track. Default: both, and
#                then a track with no result in either tree is a failure,
#                because half of the evidence was not compared.
#
# Environment: PYTHON, ANCHORS, PANEL_BED, as in the two scripts it runs.
#
# Exit status
#   0   every sample compared on every track asked for, no difference
#   1   at least one difference, or a track asked for that had nothing to
#       compare in a sample whose other track did
#   2   nothing to compare at all, or a usage or tool error
#
# The output names calls of patients. Do not paste it into a tracked file
# or a commit message.

set -euo pipefail

BIN="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

usage() {
    echo "Usage: $0 [--track both|t2t|hg38] <old_root> <new_root> [sample ...]" >&2
    exit 2
}

TRACK="both"
if [ "${1:-}" = "--track" ]; then
    TRACK="${2:-}"
    shift 2 || usage
fi
case "$TRACK" in both|t2t|hg38) ;; *) usage ;; esac
if [ $# -lt 2 ]; then usage; fi
OLD="$1"; NEW="$2"; shift 2
for d in "$OLD" "$NEW"; do
    if [ ! -d "$d" ]; then echo "ERROR: not a directory: $d" >&2; exit 2; fi
done

# strip_suffix <suffix>: from the names on stdin, those ending with the suffix,
# with the suffix removed.
strip_suffix() {
    awk -v e="$1" 'length($0) > length(e) && substr($0, length($0) - length(e) + 1) == e {
                       print substr($0, 1, length($0) - length(e)) }'
}

samples_in() {
    local root="$1"
    if [ "$TRACK" != "hg38" ]; then
        { ls "$root/t2t/fusions" 2> /dev/null || true; } | strip_suffix ".leukemia_annotated.tsv"
    fi
    if [ "$TRACK" != "t2t" ]; then
        { ls "$root/hg38/clair3_phased" 2> /dev/null || true; }
    fi
}

if [ $# -gt 0 ]; then
    SAMPLES=("$@")
else
    mapfile -t SAMPLES < <( { samples_in "$OLD"; samples_in "$NEW"; } | sort -u )
fi
if [ "${#SAMPLES[@]}" -eq 0 ]; then
    echo "Nothing to compare: no sample found under $OLD or $NEW." >&2
    exit 2
fi

word() {
    case "$1" in
        0) echo "same" ;;
        1) echo "DIFFERS" ;;
        2) echo "NOTHING TO COMPARE" ;;
        *) echo "not asked for" ;;
    esac
}

n_same=0; n_diff=0; n_partial=0; n_empty=0
summary=()
for s in "${SAMPLES[@]}"; do
    # 9 stands for "this track was not asked for".
    t2t=9; hg38=9
    if [ "$TRACK" != "hg38" ]; then
        t2t=0;  "$BIN/compare_t2t_outputs.sh"  "$s" "$OLD" "$NEW" || t2t=$?
    fi
    if [ "$TRACK" != "t2t" ]; then
        hg38=0; "$BIN/compare_hg38_outputs.sh" "$s" "$OLD" "$NEW" || hg38=$?
    fi
    asked=()
    for rc in "$t2t" "$hg38"; do
        if [ "$rc" -eq 9 ]; then continue; fi
        if [ "$rc" -gt 2 ]; then
            echo "ERROR: a comparison script failed for $s (exit $rc)" >&2
            exit 2
        fi
        asked+=("$rc")
    done
    summary+=("$(printf '  %-36s T2T: %-20s hg38: %s' "$s" "$(word "$t2t")" "$(word "$hg38")")")
    any_diff=0; any_same=0; any_empty=0
    for rc in "${asked[@]}"; do
        case "$rc" in
            0) any_same=1 ;;
            1) any_diff=1 ;;
            2) any_empty=1 ;;
        esac
    done
    if [ "$any_diff" -eq 1 ]; then
        n_diff=$((n_diff + 1))
    elif [ "$any_empty" -eq 1 ] && [ "$any_same" -eq 1 ]; then
        n_partial=$((n_partial + 1))
    elif [ "$any_empty" -eq 1 ]; then
        n_empty=$((n_empty + 1))
    else
        n_same=$((n_same + 1))
    fi
done

echo ""
echo "================================================================"
echo "Summary: old $OLD"
echo "         new $NEW"
echo "================================================================"
printf '%s\n' "${summary[@]}"
echo ""
echo "${#SAMPLES[@]} sample(s): $n_same same, $n_diff with a difference," \
     "$n_partial with one track not compared, $n_empty with nothing to compare."
if [ "$n_partial" -gt 0 ]; then
    echo "A track had no result in either tree. If that track was skipped on" \
         "purpose in both runs, compare the other alone with --track."
fi

if [ "$n_diff" -gt 0 ] || [ "$n_partial" -gt 0 ]; then exit 1; fi
if [ "$n_same" -eq 0 ]; then exit 2; fi
if [ "$n_empty" -gt 0 ]; then exit 1; fi
exit 0
