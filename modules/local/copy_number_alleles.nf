// Copy number, second step: allele counts of the hg38 alignment
// (bin/copy_number_alleles.py).
//
//   off target   at the sites of the two-read list covered by exactly two
//                reads, whether the two reads show different alleles, per
//                1 Mb bin (ported as written from the SPARSH multiome
//                engine; assets/copy_number_port_source.tsv)
//   on target    reference and alternate reads at the population sites
//                inside the sample's own panel, every site kept
//   windows      per panel window, the heterozygous-looking sites seen
//                against the number expected from the population
//                frequencies
//
// One pass over the alignment serves all three. The reference files
// (params.copy_number_refs) are checked against their checksum table.

process COPY_NUMBER_ALLELES {
    tag      "${meta.id} [${meta.panel}]"
    label    'process_medium'
    conda    params.conda_awgs_sv

    input:
    tuple val(meta), path(bam), path(bai), path(panel_bed)
    path  rules
    path  exclude_bed
    path  refs_table

    output:
    tuple val(meta), path("${meta.id}.cn_two_read_bins.tsv"), path("${meta.id}.cn_on_target_sites.tsv.gz"), emit: counts
    tuple val(meta), path("${meta.id}.cn_windows.tsv"),       emit: windows
    tuple val(meta), path("${meta.id}.cn_alleles.json"),      emit: record
    path "versions.yml",                                      emit: versions, topic: versions

    script:
    """
    set -euo pipefail

    refs_state=\$(check_resource_files.py --folder ${params.copy_number_refs} --table ${refs_table})
    echo "copy number reference files: \$refs_state" >&2

    # Scripts that the command below imports. Named here so that a change in
    # one of them runs this step again on resume (a task is run again only
    # for the scripts of bin/ that its text names):
    #   copy_number_bins.py copy_number_tables.py
    copy_number_alleles.py count \\
        --sample          ${meta.id} \\
        --bam             ${bam} \\
        --threads         ${task.cpus} \\
        --bins            ${params.copy_number_refs}/${params.copy_number_bin_table} \\
        --two-read-sites  ${params.copy_number_refs}/${params.copy_number_two_read_sites} \\
        --on-target-sites ${params.copy_number_refs}/${params.copy_number_on_target_sites} \\
        --panel-bed       ${panel_bed} \\
        --exclude-bed     ${exclude_bed} \\
        --rules           ${rules} \\
        --out-two-read    ${meta.id}.cn_two_read_bins.tsv \\
        --out-sites       ${meta.id}.cn_on_target_sites.tsv.gz \\
        --out-windows     ${meta.id}.cn_windows.tsv \\
        --json            ${meta.id}.cn_alleles.json

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        copy_number_alleles.py: \$(copy_number_alleles.py --version | awk '{print \$NF}')
        check_resource_files.py: \$(check_resource_files.py --version | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.cn_two_read_bins.tsv ${meta.id}.cn_on_target_sites.tsv.gz
    touch ${meta.id}.cn_windows.tsv ${meta.id}.cn_alleles.json
    echo '"${task.process}": stub' > versions.yml
    """
}

// Per panel, across the samples of the run: panel windows with too few
// heterozygous-looking sites in every sample, listed as candidates for a
// fault of the site list or of the mapping and left out of the allele
// readings by that general rule. With one sample the list says
// "not assessed" and nothing is left out.

process COPY_NUMBER_EXCLUDED_WINDOWS {
    tag      "${panel}"
    label    'process_low'
    conda    params.conda_awgs_sv

    input:
    tuple val(panel), path(window_tables)
    path  rules

    output:
    tuple val(panel), path("${panel}.cn_excluded_windows.tsv"), emit: table
    path "versions.yml",                                        emit: versions, topic: versions

    script:
    """
    set -euo pipefail

    # Scripts that the command below imports. Named here so that a change in
    # one of them runs this step again on resume (a task is run again only
    # for the scripts of bin/ that its text names):
    #   copy_number_bins.py copy_number_tables.py
    copy_number_alleles.py windows \\
        --window-tables ${window_tables} \\
        --rules         ${rules} \\
        --out           ${panel}.cn_excluded_windows.tsv

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        copy_number_alleles.py: \$(copy_number_alleles.py --version | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    touch ${panel}.cn_excluded_windows.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
