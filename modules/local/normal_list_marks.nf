/*
 * NORMAL_LIST_MARKS
 *
 * In how many normals the place of a finding was found, from the lists of the
 * panel's normals (params.normal_lists, a folder outside the repository; bin/normal_lists.py):
 *
 *   normals/<id>/<id>.normals_junctions.tsv   the junctions, by junction_id
 *   normals/<id>/<id>.normals_variants.tsv    the rows of the tables of small variants
 *   normals/<id>/<id>.normals_segments.tsv    the segments of each hypothesis
 *   normals/<id>/<id>.normals_regions.tsv     the regions of the panel that read low in the normals
 *
 * Marks beside the findings: no call, tier, filter or table changes, and nothing
 * is deleted. A sample that is one of the normals is read against the others.
 *
 * The step runs only where a run names the lists.
 */
process NORMAL_LIST_MARKS {
    tag   "${meta.id} [${meta.panel}]"
    label 'process_low'
    conda params.conda_awgs_sv

    input:
    tuple val(meta), path(junctions, stageAs: 'junctions/*'), path(variants, stageAs: 'variants/*'), path(segments, stageAs: 'segments/*'), path(bam), path(bai), path(hotspots, stageAs: 'hotspots/*'), path(rules, stageAs: 'evidence_rules/*'), path(regions_of, stageAs: 'regions/*')
    path lists
    path normals
    path fasta
    path fai
    path transcripts
    path regions
    path list_rules
    path fact_rules

    output:
    tuple val(meta), path("${meta.id}.normals_junctions.tsv"), emit: junctions
    tuple val(meta), path("${meta.id}.normals_variants.tsv"),  emit: variants
    tuple val(meta), path("${meta.id}.normals_segments.tsv"),  emit: segments
    tuple val(meta), path("${meta.id}.normals_regions.tsv"),   emit: regions
    path "versions.yml",                                       emit: versions, topic: versions

    script:
    def compared = normals.name == 'NO_FILE' ? '' : "--normals ${normals}"
    def depths = regions_of ? "--regions-of ${regions_of}" : ''
    def altered = segments ? "--segments ${segments}" : ''
    """
    set -euo pipefail

    # Scripts that the command below imports, named so that a change in one
    # of them runs this step again on resume:
    #   normal_lists.py derive_normal_lists.py normal_reads.py normal_record.py hotspot_reads.py
    #   allele_molecules.py alignment_facts.py count_junction_molecules.py
    #   type_breakends_by_orientation.py evidence_rules.py strand_pairs.py cnv_normals.py
    mark_normal_lists.py \\
        --lists          ${lists} \\
        --rules          ${list_rules} \\
        --evidence-rules ${rules} \\
        --fact-rules     ${fact_rules} \\
        --reference      ${fasta} \\
        --bam            ${bam} ${compared} \\
        --junctions      ${junctions} \\
        --variants       ${variants} ${altered} ${depths} \\
        --hotspots       ${hotspots} \\
        --regions        ${regions} \\
        --transcripts    ${transcripts} \\
        --output-prefix  ${meta.id}

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        mark_normal_lists.py: \$(mark_normal_lists.py --version | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.normals_junctions.tsv ${meta.id}.normals_variants.tsv ${meta.id}.normals_segments.tsv ${meta.id}.normals_regions.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
