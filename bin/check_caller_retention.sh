#!/usr/bin/env bash
#
# check_caller_retention.sh
#
# Per sample, count the junctions of <id>.leukemia_annotated.tsv that carry
# each caller, the reportable ones and those in the default view. Run it on the results before a
# change to the merge (the collapse of breakend mates, a new caller) and on
# the results after it, and compare:
#
#   bin/check_caller_retention.sh results_before > before.tsv
#   bin/check_caller_retention.sh results_after  > after.tsv
#   paste before.tsv after.tsv
#
# A junction is a row between two chromosomes or spanning 100 kb or more;
# rows whose two breakends fall in the same 1 kb bins count once, so a
# caller that writes both mates is not counted twice. After the collapse of
# mates the counts per caller must be equal or higher, never lower: a drop
# in the severus column means the kept mate is in the wrong orientation for
# SURVIVOR to match it with Sniffles and cuteSV, and the change is to be
# reverted. Ported from mm-awgs-nextflow, which reads translocations.tsv.

set -euo pipefail
RESULTS="${1:?Usage: check_caller_retention.sh <results_dir>}"

printf 'sample\trows\tjunctions\tsniffles\tcutesv\tseverus\tsavana\tnanomonsv_yes\treportable\tdefault_view\n'
find "$RESULTS" -name '*.leukemia_annotated.tsv' | sort | while read -r f; do
  s=$(basename "$f" .leukemia_annotated.tsv)
  awk -F'\t' -v s="$s" '
    NR==1 { for (i=1;i<=NF;i++) h[$i]=i; next }
    { rows++
      a = $h["chrom_a"] ":" int($h["pos_a"]/1000)
      b = $h["chrom_b"] ":" int($h["pos_b"]/1000)
      k = (a < b) ? a "|" b : b "|" a
      if ($h["reportable"]=="yes") rep[k]=1
      if (("default_view" in h) && $h["default_view"]=="yes") dv[k]=1
      d = $h["pos_a"] - $h["pos_b"]; if (d < 0) d = -d
      if ($h["chrom_a"]==$h["chrom_b"] && d < 100000) next
      seen[k]=1
      c = tolower($h["callers"])
      if (c ~ /sniffles/) sn[k]=1
      if (c ~ /cutesv/)   cu[k]=1
      if (c ~ /severus/)  se[k]=1
      if (c ~ /savana/)   sa[k]=1
      if (("nanomonsv_confirmed" in h) && $h["nanomonsv_confirmed"]=="yes") na[k]=1
    }
    END { printf "%s\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\n", s, rows, length(seen),
          length(sn), length(cu), length(se), length(sa), length(na), length(rep), length(dv) }' "$f"
done
