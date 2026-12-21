# shellcheck shell=bash
#
# compare_common.sh
#
# Shared by compare_t2t_outputs.sh and compare_hg38_outputs.sh; sourced, not
# run. Needs python3 only (set PYTHON to choose one). Keeps two tallies:
#
#   COMPARED   values or tables that existed on at least one side
#   DIFFS      of those, the ones that differ
#
# A file that is absent or empty on both sides is reported and counted in
# neither tally. A script that compared nothing exits 2, so that pointing it
# at the wrong directory cannot pass for "no difference".

COMPARED=0
DIFFS=0

COMPARE_BIN="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON="${PYTHON:-python3}"

need_tools() {
    if ! command -v "$PYTHON" > /dev/null 2>&1; then
        echo "ERROR: python3 not found. Put it on PATH or set PYTHON." >&2
        exit 2
    fi
}

# cmp_vcf <old vcf> <new vcf> <sv|small> [compare_vcf_counts.py options...]
# One row per figure the helper prints; its "#note" lines are shown as text.
cmp_vcf() {
    local old="$1" new="$2" mode="$3"; shift 3
    local lines label o n
    if ! lines=$("$PYTHON" "$COMPARE_BIN/compare_vcf_counts.py" \
                    --old "$old" --new "$new" --mode "$mode" "$@"); then
        echo "ERROR: compare_vcf_counts.py failed on $old / $new" >&2
        exit 2
    fi
    while IFS=$'\t' read -r label o n; do
        if [ "$label" = "#note" ]; then
            echo "  ($o)"
        else
            cmp_row "$label" "$o" "$n"
        fi
    done <<< "$lines"
}

# cmp_row <label> <old value> <new value>
cmp_row() {
    local label="$1" o="$2" n="$3" flag=""
    if [ "$o" = "NA" ] && [ "$n" = "NA" ]; then
        flag="   (absent on both sides)"
    else
        COMPARED=$((COMPARED + 1))
        if [ "$o" != "$n" ]; then
            DIFFS=$((DIFFS + 1))
            if [[ "$o" =~ ^-?[0-9]+$ && "$n" =~ ^-?[0-9]+$ ]]; then
                flag="   <-- diff=$((n - o))"
            else
                flag="   <-- differs"
            fi
        fi
    fi
    printf "  %-46s %12s %12s%s\n" "$label" "$o" "$n" "$flag"
}

# cmp_table <label> <old file> <new file> [compare_tables.py options...]
cmp_table() {
    local label="$1" old="$2" new="$3"; shift 3
    local rc=0
    "$PYTHON" "$COMPARE_BIN/compare_tables.py" --label "$label" \
        --old "$old" --new "$new" "$@" || rc=$?
    case "$rc" in
        0) COMPARED=$((COMPARED + 1)) ;;
        1) COMPARED=$((COMPARED + 1)); DIFFS=$((DIFFS + 1)) ;;
        3) ;;
        *) echo "ERROR: compare_tables.py failed on $label (exit $rc)" >&2
           exit 2 ;;
    esac
}

# cmp_tables_by_glob <label prefix> <old dir> <new dir> <sample> <suffix> [options...]
# Compares every <sample>.<something><suffix> found on either side, for the
# results that come one file per target (the focal duplication callers).
cmp_tables_by_glob() {
    local prefix="$1" old_dir="$2" new_dir="$3" sample="$4" suffix="$5"; shift 5
    local names name
    # The name must start with "<sample>." and end with the suffix, so a
    # sample whose name begins with another's does not pick up its files.
    names=$( { ls "$old_dir" 2> /dev/null || true; ls "$new_dir" 2> /dev/null || true; } \
             | awk -v s="$sample." -v e="$suffix" \
                   'index($0, s) == 1 && length($0) > length(s) + length(e) &&
                    substr($0, length($0) - length(e) + 1) == e' \
             | sort -u )
    if [ -z "$names" ]; then
        printf "  %-46s %12s %12s   (absent on both sides)\n" \
               "$prefix" "NA" "NA"
        return
    fi
    for name in $names; do
        local what="${name#"$sample".}"
        cmp_table "$prefix ${what%"$suffix"}" "$old_dir/$name" "$new_dir/$name" "$@"
    done
}

banner() {
    echo ""
    echo "================================================================"
    echo "$*"
    echo "================================================================"
    printf "  %-46s %12s %12s\n" "" "OLD" "NEW"
}

# finish <what was compared>
finish() {
    echo ""
    if [ "$COMPARED" -eq 0 ]; then
        echo "$1: nothing to compare. Neither tree holds a usable result for this sample."
        exit 2
    fi
    echo "$1: $DIFFS difference(s) in $COMPARED comparison(s)."
    if [ "$DIFFS" -gt 0 ]; then exit 1; fi
    exit 0
}

# first_match <dir> <suffix>
# The one file in <dir> whose name ends with <suffix>; empty when there is
# none. More than one is an error: the caller would be guessing.
first_match() {
    local dir="$1" suffix="$2" found n
    found=$(ls "$dir" 2> /dev/null | awk -v e="$suffix" \
        'length($0) >= length(e) && substr($0, length($0) - length(e) + 1) == e' || true)
    n=$(printf '%s' "$found" | grep -c . || true)
    if [ "$n" -gt 1 ]; then
        echo "ERROR: more than one file ending in $suffix under $dir" >&2
        exit 2
    fi
    if [ "$n" -eq 1 ]; then echo "$dir/$found"; fi
}

# colon_value <file> <key>
# The value after "<key>:" on the first line that starts with it (ichorCNA's
# params.txt); NA when the file or the line is absent.
colon_value() {
    local file="$1" key="$2" v
    if [ ! -s "$file" ]; then echo "NA"; return; fi
    v=$(awk -F: -v k="$key" 'index($0, k ":") == 1 { gsub(/[ \t\r]/, "", $2); print $2; exit }' "$file")
    echo "${v:-NA}"
}
