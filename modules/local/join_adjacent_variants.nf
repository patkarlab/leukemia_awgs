// Single-base variants that lie next to each other on the same molecules are
// joined into one record, so that the change is annotated as the one change
// it is (bin/join_adjacent_variants.py). The evidence is the reads: how many
// carry every alternate base, and what share of the reads with the rarer
// base carry the others too. The thresholds are rows of
// params.small_variant_rules (rule "mnv"); no record is removed: a joined
// record stands before its first component and the components name it.
//
// `phased` is a phased call file of one caller; it adds the evidence
// PHASE_SET and decides nothing. Where there is none, a file named NO_FILE
// is passed.

process JOIN_ADJACENT_VARIANTS {
    tag      "${meta.id}"
    label    'process_low'
    conda    params.conda_awgs_sv

    input:
    tuple val(meta), path(vcf), path(tbi), path(bam), path(bai), path(phased), path(phased_tbi)
    path  rules
    path  callers_table
    path  fasta
    path  fai

    output:
    tuple val(meta), path("${meta.id}.small_variant_joined.vcf.gz"),
                     path("${meta.id}.small_variant_joined.vcf.gz.tbi"), emit: vcf
    tuple val(meta), path("${meta.id}.small_variant_joined.runs.tsv"),   emit: runs
    path "versions.yml",                                                 emit: versions, topic: versions

    script:
    def phase = phased.name != 'NO_FILE' ? "--phased-vcf ${phased}" : ''
    """
    set -euo pipefail

    # Scripts that the command below imports. Named here so that a change in
    # one of them runs this step again on resume (a task is run again only
    # for the scripts of bin/ that its text names):
    #   small_variant_assets.py
    join_adjacent_variants.py \\
        --sample        ${meta.id} \\
        --vcf           ${vcf} \\
        --bam           ${bam} \\
        --fasta         ${fasta} \\
        --rules         ${rules} \\
        --callers-table ${callers_table} \\
        ${phase} \\
        --out-vcf       ${meta.id}.small_variant_joined.vcf \\
        --out-table     ${meta.id}.small_variant_joined.runs.tsv

    bgzip -f ${meta.id}.small_variant_joined.vcf
    tabix -p vcf -f ${meta.id}.small_variant_joined.vcf.gz

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        join_adjacent_variants.py: \$(join_adjacent_variants.py --version | awk '{print \$NF}')
        pysam: \$(python3 -c 'import pysam; print(pysam.__version__)')
    END_VERSIONS
    """

    stub:
    """
    echo | gzip > ${meta.id}.small_variant_joined.vcf.gz
    touch ${meta.id}.small_variant_joined.vcf.gz.tbi
    touch ${meta.id}.small_variant_joined.runs.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
