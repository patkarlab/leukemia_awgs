/*
 * SMALL_VARIANT_READS
 *
 * What the reads of the alignment to GRCh38 say beside the calls, for the
 * report of a case, and the same in the normals:
 *
 *   hg38/calls/small_variants/<id>/<id>.variant_strands.tsv
 *                          each row of the clinical table: its reads on each
 *                          strand, whether it is C to T or G to A at a CpG, the
 *                          normals, and one line of words where all three point to
 *                          an error of the assay
 *   hg38/calls/small_variants/<id>/<id>.hotspot_reads.tsv
 *                          each hotspot of the panel: all reads, the changed
 *                          ones and what they are, whatever the callers say
 *   hg38/calls/small_variants/<id>/<id>.hotspot_changes.tsv
 *                          one row for each change of each hotspot
 *
 * No filter, label or table of variants reads any of it, and no call is made.
 *
 * The table of the normals (params.normals_hg38) names their alignments, or the
 * small records that stand for them (bin/normal_record.py), with their sizes: the
 * table is the input, the files are read where they lie.
 */
process SMALL_VARIANT_READS {
    tag   "${meta.id} [${meta.panel}]"
    label 'process_low'
    conda params.conda_awgs_sv

    input:
    tuple val(meta), path(table, stageAs: 'clinical/*'), path(every, stageAs: 'every/*'), path(every_index, stageAs: 'every/*'), path(bam), path(bai), path(hotspots, stageAs: 'hotspots/*'), path(rules, stageAs: 'evidence_rules/*')
    path normals
    path fasta
    path fai
    path transcripts
    path regions
    path read_rules
    path fact_rules

    output:
    tuple val(meta), path("${meta.id}.variant_strands.tsv"), emit: strands
    tuple val(meta), path("${meta.id}.hotspot_reads.tsv"),   emit: hotspots
    tuple val(meta), path("${meta.id}.hotspot_changes.tsv"), emit: changes
    path "versions.yml",                                     emit: versions, topic: versions

    script:
    def compared = normals.name == 'NO_FILE' ? '' : "--normals ${normals}"
    """
    set -euo pipefail

    # Scripts that the commands below import, named so that a change in one
    # of them runs this step again on resume:
    #   normal_reads.py normal_record.py cnv_normals.py allele_molecules.py alignment_facts.py
    #   evidence_rules.py strand_pairs.py
    variant_strands.py \\
        --table      ${table} \\
        --bam        ${bam} \\
        --reference  ${fasta} ${compared} \\
        --read-rules ${read_rules} \\
        --fact-rules ${fact_rules} \\
        --output     ${meta.id}.variant_strands.tsv &
    strands=\$!

    hotspot_reads.py \\
        --hotspots    ${hotspots} \\
        --regions     ${regions} \\
        --transcripts ${transcripts} \\
        --variants    ${every} \\
        --bam         ${bam} \\
        --reference   ${fasta} ${compared} \\
        --read-rules  ${read_rules} \\
        --fact-rules  ${fact_rules} \\
        --rules       ${rules} \\
        --output         ${meta.id}.hotspot_reads.tsv \\
        --output-changes ${meta.id}.hotspot_changes.tsv
    wait \$strands

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        variant_strands.py: \$(variant_strands.py --version | awk '{print \$NF}')
        hotspot_reads.py: \$(hotspot_reads.py --version | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.variant_strands.tsv ${meta.id}.hotspot_reads.tsv ${meta.id}.hotspot_changes.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
