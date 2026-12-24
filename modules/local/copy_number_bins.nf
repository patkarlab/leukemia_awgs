// Copy number, first step: reads per 1 Mb bin of the hg38 alignment and
// their correction (bin/copy_number_bins.py, a port of the counting and
// normalisation of the SPARSH multiome ploidy engine; what was taken and
// what was changed is in assets/copy_number_port_source.tsv).
//
// Changed for an enriched panel: the enrichment term of the bias fit is the
// bases of the sample's own panel in the bin, and the regions of the
// exclusion lists (params.copy_number_exclude, the list ichorCNA uses, and
// params.copy_number_exclude_bins, the bins approved after review of the
// run lists) are left out before the fit.
//
// The reference files (params.copy_number_refs) are part of the pin: the
// step fails unless the folder holds exactly the files of the checksum
// table.
//
// The sex of the sample is that of the table of SAMPLE_SEX, the one source
// of every step. The step still reads the sex from the reads on the Y window
// of the rules table, writes that reading beside the sex and says whether
// the two agree; the reading decides nothing. Only a run without the T2T
// alignment has no such table: there the sex of the sample sheet is used
// where it is given, otherwise the reading from Y, and the record says so.

process COPY_NUMBER_BINS {
    tag      "${meta.id} [${meta.panel}]"
    label    'process_medium'
    conda    params.conda_awgs_sv

    input:
    tuple val(meta), path(bam), path(bai), path(panel_bed), val(sheet_sex), path(sex_table)
    path  rules
    path  exclude_bed
    path  refs_table

    output:
    tuple val(meta), path("${meta.id}.cn_bins.tsv"),  emit: bins
    tuple val(meta), path("${meta.id}.cn_bins.json"), emit: record
    path "versions.yml",                              emit: versions, topic: versions

    script:
    // sex_table: the table of SAMPLE_SEX; nothing ([]) in a run without the
    // T2T alignment, where the sex of the sheet is handed on instead
    def sex_arg = sex_table ? "--sex-table ${sex_table}" : (sheet_sex ? "--sheet-sex ${sheet_sex}" : '')
    """
    set -euo pipefail

    refs_state=\$(check_resource_files.py --folder ${params.copy_number_refs} --table ${refs_table})
    echo "copy number reference files: \$refs_state" >&2

    # Scripts that the command below imports. Named here so that a change in
    # one of them runs this step again on resume (a task is run again only
    # for the scripts of bin/ that its text names):
    #   copy_number_tables.py
    copy_number_bins.py count \\
        --sample      ${meta.id} \\
        --bam         ${bam} \\
        --threads     ${task.cpus} \\
        --bins        ${params.copy_number_refs}/${params.copy_number_bin_table} \\
        --panel-bed   ${panel_bed} \\
        --exclude-bed ${exclude_bed} \\
        ${sex_arg} \\
        --rules       ${rules} \\
        --out         ${meta.id}.cn_bins.tsv \\
        --json        ${meta.id}.cn_bins.json

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        copy_number_bins.py: \$(copy_number_bins.py --version | awk '{print \$NF}')
        check_resource_files.py: \$(check_resource_files.py --version | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.cn_bins.tsv ${meta.id}.cn_bins.json
    echo '"${task.process}": stub' > versions.yml
    """
}

// Per panel, across the samples of the run: bins that read equally low in
// every sample, listed as candidates for the exclusion list (a fault of the
// reference or of the mapping is the same in every sample; a deletion is
// not). The list is for review: the bins stay in the fit. With one sample
// the list says "not assessed".

process COPY_NUMBER_CANDIDATE_BINS {
    tag      "${panel}"
    label    'process_low'
    conda    params.conda_awgs_sv

    input:
    tuple val(panel), path(bin_tables)
    path  rules
    path  exclude_bed

    output:
    tuple val(panel), path("${panel}.cn_candidate_artefact_bins.tsv"), emit: table
    path "versions.yml",                                               emit: versions, topic: versions

    script:
    """
    set -euo pipefail

    # Scripts that the command below imports. Named here so that a change in
    # one of them runs this step again on resume (a task is run again only
    # for the scripts of bin/ that its text names):
    #   copy_number_tables.py
    copy_number_bins.py candidates \\
        --bin-tables  ${bin_tables} \\
        --exclude-bed ${exclude_bed} \\
        --rules       ${rules} \\
        --out         ${panel}.cn_candidate_artefact_bins.tsv

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        copy_number_bins.py: \$(copy_number_bins.py --version | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    touch ${panel}.cn_candidate_artefact_bins.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
