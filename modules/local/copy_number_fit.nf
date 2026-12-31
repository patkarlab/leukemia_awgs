// Copy number, the fit and the hypotheses (bin/copy_number_fit.py, with
// bin/copy_number_engine.py and bin/copy_number_karyotype.py).
//
// The fits of the SPARSH multiome ploidy engine, ported as written, are
// taken as hypotheses: the distinct solutions by the engine's own penalty
// and the best fit of every starting ploidy. Each hypothesis is scored on
// depth and alleles together and written as a complete result of its own:
//
//   <sample>.cn_hypotheses.tsv           the index: ploidy, purity, both parts
//                                        of the penalty, the karyotype line,
//                                        the default and what decided it
//   <sample>.cn_h<k>.segments.tsv        hypothesis k: total and minor copies,
//   <sample>.cn_h<k>.arms.tsv            cell fraction, measured against
//                                        predicted allele values
//   <sample>.cn_h<k>.karyotype.json/.txt chromosome count, line, abnormalities,
//                                        and the two lines in the notation of
//                                        ISCN (bin/copy_number_iscn.py): with
//                                        cytogenetic bands, and with genome
//                                        build, bases, copies, share of cells.
//                                        Sex chromosomes are written against
//                                        the copies of the table of sex
//                                        complements for the ploidy level
//   <sample>.cn_calibration.tsv          reference bias and spread of the
//                                        on-target allele counts
//   <sample>.cn_fit.json                 the record of the fit
//   <sample>.cn_allele_segments.tsv      the stretches of one minor share
//                                        inside every arm, read from the
//                                        on-target sites alone. They take no
//                                        part in the choice of the default;
//                                        where a stretch of one copy state
//                                        holds more than one, the segment
//                                        table of every hypothesis has a row
//                                        for each part
//
// The default is a rule's choice and is named as such, with what decided it
// (depth and alleles, depth alone, or convention). A reader may take any
// other hypothesis: its files are complete.
//
// The stated blast percentage and the flow DNA index of the sample sheet
// are written beside the result. They are passed to no rule. The blast
// percentage reaches the step through its environment.

process COPY_NUMBER_FIT {
    tag      "${meta.id} [${meta.panel}]"
    label    'process_low'
    conda    params.conda_awgs_sv

    input:
    // The named changes of a karyotype come with the sample: a panel may have
    // its own.
    tuple val(meta), path(bins), path(two_read), path(sites), path(candidate_bins), path(excluded_windows), env('STATED_BLAST_PERCENT'), val(dna_index), path(rules), path(classes), path(lesions)
    path  port_source
    path  refs_table
    path  level_files
    path  cytobands
    path  iscn_terms
    path  sex_complement

    output:
    tuple val(meta), path("${meta.id}.cn_hypotheses.tsv"),  emit: index
    tuple val(meta), path("${meta.id}.cn_h[0-9]*.*"),       emit: hypotheses
    tuple val(meta), path("${meta.id}.cn_calibration.tsv"), emit: calibration
    tuple val(meta), path("${meta.id}.cn_fit.json"),        emit: record
    tuple val(meta), path("${meta.id}.cn_allele_segments.tsv"), emit: allele_segments
    path "versions.yml",                                    emit: versions, topic: versions

    script:
    // The stated blast percentage reaches the step through its environment
    // and the script reads it there: it is on no command line and in no
    // task script. "." stands for a value that was not stated.
    def blast_arg = '--blast-percent-env STATED_BLAST_PERCENT'
    def index_arg = dna_index ? "--dna-index ${dna_index}" : ''
    // How often the off-target sites of every bin are heterozygous in the
    // population: with that table every stretch has its own balanced level of
    // the two-read rate. The table lies in its own folder, checked against its
    // own checksum table (level_files). No table named: one level per sample.
    def het_table   = params.copy_number_two_read_heterozygosity
    def level_check = het_table
        ? "level_state=\$(check_resource_files.py --folder ${params.copy_number_two_read_level_refs} --table ${level_files})"
        : "level_state='not given'"
    def het_arg     = het_table
        ? "--two-read-heterozygosity ${params.copy_number_two_read_level_refs}/${het_table}" : ''
    """
    set -euo pipefail

    refs_state=\$(check_resource_files.py --folder ${params.copy_number_refs} --table ${refs_table})
    ${level_check}

    # Scripts that the command below imports. Named here so that a change in
    # one of them runs this step again on resume (a task is run again only
    # for the scripts of bin/ that its text names):
    #   copy_number_engine.py copy_number_karyotype.py copy_number_iscn.py copy_number_alleles.py copy_number_bins.py copy_number_tables.py
    copy_number_fit.py \\
        --sample           ${meta.id} \\
        --bins             ${bins} \\
        --two-read         ${two_read} \\
        --on-target-sites  ${sites} \\
        --candidate-bins   ${candidate_bins} \\
        --excluded-windows ${excluded_windows} \\
        --rules            ${rules} \\
        --classes          ${classes} \\
        --lesions          ${lesions} \\
        --sex-complement   ${sex_complement} \\
        --cytobands        ${cytobands} \\
        --iscn-terms       ${iscn_terms} \\
        --genome-build     ${params.copy_number_genome_build} \\
        --port-source      ${port_source} \\
        --reference-files  "\$refs_state" \\
        --two-read-level-files "\$level_state" \\
        ${blast_arg} ${index_arg} ${het_arg} \\
        --out-dir          .

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        copy_number_fit.py: \$(copy_number_fit.py --version | awk '{print \$NF}')
        copy_number_iscn.py: \$(copy_number_iscn.py --version | awk '{print \$NF}')
        engine_source_commit: \$(grep -v '^#' ${port_source} | awk -F'\\t' 'NR==2 {print \$6}')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.cn_hypotheses.tsv ${meta.id}.cn_h1.segments.tsv ${meta.id}.cn_h1.arms.tsv
    touch ${meta.id}.cn_h1.karyotype.json ${meta.id}.cn_h1.karyotype.txt
    touch ${meta.id}.cn_calibration.tsv ${meta.id}.cn_fit.json ${meta.id}.cn_allele_segments.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
