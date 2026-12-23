process SURVIVOR_MERGE {
    tag      "${meta.id}"
    label    'process_low'

    input:
    // Three caller VCFs in fixed order: Sniffles, CuteSV, Severus.
    // Sniffles and CuteSV are .vcf.gz; Severus is plain .vcf.
    // SAVANA is the optional fourth and last; NO_FILE when the panel does
    // not run it, and the merge is then the three-caller merge as before.
    // The last value says whether one record is kept per breakend pair. It
    // is handed in by the workflow, which reads it from the panel block:
    // a script that reads the panel block itself makes the whole block part
    // of the cache key of the task, and any new key of the panel then
    // reruns the merge and every table after it.
    tuple val(meta), path(sniffles_vcf_gz), path(cutesv_vcf_gz), path(severus_vcf), path(savana_vcf, stageAs: 'savana_in/*'), val(collapse_mates)

    output:
    tuple val(meta), path("${meta.id}.merged.vcf.gz"), path("${meta.id}.merged.vcf.gz.tbi"), emit: merged_vcf
    path "versions.yml",                                                                       emit: versions

    script:
    // collapse_bnd_mates_v1: only for a panel whose block sets
    // collapse_bnd_mates = true; every other panel merges as before.
    def collapse = collapse_mates ? 'yes' : 'no'
    def savana = savana_vcf.toString().tokenize('/').last() == 'NO_FILE' ? '' : savana_vcf.toString()
    """
    set -euo pipefail

    # SURVIVOR consumes plain (uncompressed) VCFs only.
    zcat ${sniffles_vcf_gz} > sniffles.vcf
    zcat ${cutesv_vcf_gz}   > cutesv.vcf
    if [[ "${severus_vcf}" == *.gz ]]; then
        zcat ${severus_vcf} > severus.vcf
    else
        cp ${severus_vcf} severus.vcf
    fi

    # Severus writes both mates of each breakend; Sniffles and cuteSV write
    # one record per junction. Keep one record per junction, the mate that
    # sorts first, so a junction enters the merge once per caller and its
    # callers are not split over two rows. No-op on a file without MATEIDs.
    # The published caller VCFs are not changed.
    callers="sniffles cutesv severus"
    if [[ -n "${savana}" ]]; then
        cp ${savana} savana.vcf
        callers="\$callers savana"
    fi
    if [[ "${collapse}" == yes ]]; then
        for c in \$callers; do
            collapse_bnd_mates.py \${c}.vcf --output \${c}.collapsed.vcf
            mv \${c}.collapsed.vcf \${c}.vcf
        done
    fi

    # The caller order written to vcflist.txt is the order SURVIVOR uses for
    # SUPP_VEC bits. We MUST keep this exact order — downstream MM annotation
    # decodes 100/010/001 as sniffles/cutesv/severus respectively.
    # SAVANA, where it runs, is appended last so that the first three bits
    # mean what they always meant.
    : > vcflist.txt
    for c in \$callers; do echo \${c}.vcf >> vcflist.txt; done

    # SURVIVOR merge args (matches production survivor_merge_t2t.sh):
    #   max_dist_bp     ${params.survivor_max_dist}
    #   min_callers     ${params.survivor_min_callers}
    #   take_type       ${params.survivor_take_type}    same SV type required
    #   take_strand     ${params.survivor_take_strand}  strand match required
    #   estimate_dist   ${params.survivor_estimate_dist} 0 = use actual positions
    #   min_size        ${params.survivor_min_size}
    SURVIVOR merge \\
        vcflist.txt \\
        ${params.survivor_max_dist} \\
        ${params.survivor_min_callers} \\
        ${params.survivor_take_type} \\
        ${params.survivor_take_strand} \\
        ${params.survivor_estimate_dist} \\
        ${params.survivor_min_size} \\
        ${meta.id}.merged.vcf

    # SURVIVOR's output is sorted at chromosome granularity but not strictly
    # position-sorted within chromosomes. bcftools sort handles this AND
    # bgzips in one pass.
    mkdir -p bcftools_tmp
    bcftools sort \\
        -O z \\
        -o ${meta.id}.merged.vcf.gz \\
        --temp-dir bcftools_tmp \\
        ${meta.id}.merged.vcf

    tabix -p vcf -f ${meta.id}.merged.vcf.gz

    # Cleanup intermediate plain VCFs
    rm -f sniffles.vcf cutesv.vcf severus.vcf savana.vcf ${meta.id}.merged.vcf
    rm -rf bcftools_tmp

    # version_probe_guard_v1. SURVIVOR prints 27 lines for --version. A
    # reader that stops at the first line closes the pipe on it; with
    # pipefail the probe then counts as failed and a fallback after the
    # pipe is written as a second line of the file. The producer of each
    # probe is guarded, as in mm-awgs-nextflow, so that its exit cannot
    # reach the probe. SURVIVOR's version is on the line that begins
    # "Version:", not on the first line; awk reads to the end and prints
    # that word, or "unknown".
    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        SURVIVOR: \$( { SURVIVOR --version 2>&1 || true; } | awk '/^Version:/ {v = \$NF} END {print (v == "" ? "unknown" : v)}')
        bcftools: \$( { bcftools --version || true; } | head -1 | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.merged.vcf.gz ${meta.id}.merged.vcf.gz.tbi
    echo '"${task.process}": stub' > versions.yml
    """
}
