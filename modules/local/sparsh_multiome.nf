// SPARSH multiome as an optional add-on (params.sparsh_multiome, off by
// default): methylation-based virtual expression, signatures and subtype,
// from the modified-base tags of the reads. The tool is run as its own
// documentation of the pinned version says, with a sample sheet, and makes
// everything it computes except its copy number.
//
// The tool is a pinned external dependency and nothing of it is edited:
//   - the checkout (params.sparsh_multiome_dir) must be the commit of the pin
//     table with no tracked file changed (check_pinned_clone.py);
//   - the weights folder (params.sparsh_multiome_weights) must hold exactly
//     the files of the checksum table (check_resource_files.py);
//   - it runs in its own environment (params.conda_sparsh_multiome).
//
// Input gate: an alignment without modified-base tags (a run basecalled
// without a methylation model) gives the status "not assessed: no
// methylation calls" and the step ends without an error. The tool's own
// quality check (too few CpGs covered) is written to the status the same way.
//
// Copy number: the tool has a ploidy fit and an allele scan of its own
// (ichorCNA). The pipeline has its own copy number steps, so the add-on
// skips both by the tool's own option --no_ichorcna
// (params.sparsh_multiome_no_ichorcna, on by default). What was asked of the
// tool is written on the status row (tool_options) and in the versions file.
//
// Rearrangements: the tool has a search of its own for rearrangements. The
// pipeline has its own callers, so the add-on skips that search by the
// tool's own option --no_sv_screen; the reads at hot spots stay
// (params.sparsh_multiome_no_sv_screen, on by default). The tool then writes
// "not_run" for it, and its consensus rests on methylation and expression
// alone. The status row and the versions file say so.
//
// One alignment, the tool's own extraction: when the SPARSH step ran in the
// same run and kept its alignment (params.methylation_shared_alignment), the
// tool reads the reads aligned to the classifier's reference (--bam_build
// hg19) and makes its own methylation extraction from them. It does not
// read the classifier's pileup: at the pinned version the tool gives its
// signature readings only for an extraction it made itself, and its marrow
// population view only for reads on that reference. Its positions are then
// on the classifier's reference. Otherwise the input is the placeholder and
// the tool makes its extraction from the hg38 alignment; its marrow
// population view is then left out by the tool, and the status row says so.
//
// The reads outside the targets: for a panel that
// params.sparsh_multiome_off_target_panels names, while
// params.sparsh_multiome_off_target is on, the
// folder of that alignment comes from OFF_TARGET_READS, which left out the
// reads near a target. This step does not know it; OFF_TARGET_STATUS
// completes the status row and publishes it. The predictions of the
// classifier are still those of all reads. A finding that needs reads on
// a target (a mutation, a fusion, a structural variant, a copy number)
// cannot be read from such a run, and the report takes none from it.
//
// All reads as a second alignment: a methylation signature whose sites lie
// near targets loses them in such a run. For a panel whose block names
// signatures in multiome_second_alignment_signatures the folder with all
// reads on the classifier's reference is an input beside the first, and the
// tool reads it at the sites of those signatures alone, by its own columns
// second_bam and second_bam_signatures. Everything else rests on the first.
// Without it the input is the placeholder. Which was done is on the status
// row and in the versions file.
//
// A resumed run repeats this step when a word between its script marks or a
// parameter it names changes. The two values of the panel block it needs are
// read through panelValue: a script that names the map of the blocks itself
// is repeated for every sample whenever any panel changes.
//
// The stated values of the sample: the tool takes the blast percentage and
// the age in years, where the pipeline's sample sheet states them, and only
// through a sample sheet of its own. Both reach this step through the
// environment and are written to a one-row sheet inside the task, which is
// removed when the tool has ended. Where one is absent the tool is told
// nothing, and the status row says which is not stated. Neither is on a
// command line, in the task script, in a log line or in a file name: the
// tool's output is piped through mask_stated_values.py before the log is
// kept. The tool's own tables and its page show the value it was given.
//
// Paths of the server: the tool writes the work folder of the task, and with
// it the sample, into its summary, its lists and the data of its batch page.
// The files that are published are passed through server_paths.py, which
// strikes the folders of every such path and writes a table of what it did
// beside them. The tool's page of the sample is never rewritten. The batch
// page is rewritten only where its wording stays as it is; otherwise it is
// left out, and the status row says so. The same script then reads the
// folder again as a gate: a file that still holds such a path stops the
// step. The batch page as the tool wrote it stays in the work folder only,
// so that what a reader sees can be compared before and after.
//
// The classifier: when the SPARSH step ran in the same run, its results
// folder is an input and the predictions inside it are handed to the tool
// by the tool's own option --sparsh_predictions. The tool takes its lineage
// from the classifier's call and reads its lineage-bound patterns with it.
// Without the classifier the input is the placeholder assets/NO_FILE and
// the tool runs as before. Which was done is on the status row and in the
// versions file.
//
// For the report of a case: the status row carries the tool's call, its
// level and its score beside the status, with the tool's consensus and what
// it read (the lineage, the pileup, the reference of its positions), and a
// small index beside the tool's page names the row of the status table the
// page belongs to.
//
// The outside classifiers (AMLmapR, ALLCatchR2, MD-ALL): programs of other
// groups that the tool runs on the expression it predicts from methylation,
// by its own option --run_r_classifiers. They run for a panel whose block
// says multiome_outside_classifiers, while params.sparsh_multiome_outside is
// on. The tool lists their answers as informational and takes none into its
// own call. One table of the case holds them (bin/outside_classifiers.py),
// with a row for each classifier that is left out and why.
//
// Research use: the result is published beside the other results and feeds
// no classification.

include { panelValue } from '../../subworkflows/local/utils.nf'

process SPARSH_MULTIOME {
    tag      "${meta.id}"
    label    'process_medium'
    conda    params.conda_sparsh_multiome

    input:
    tuple val(meta), path(bam), path(bai), path(shared, stageAs: 'shared_alignment/*'), path(all_reads, stageAs: 'all_reads/*'), path(classifier, stageAs: 'classifier/*'), env('STATED_BLAST_PERCENT'), env('STATED_AGE_YEARS')
    path  pin_table
    path  weights_table
    path  log_masks
    path  outside_table

    output:
    tuple val(meta), path("${meta.id}.sparsh_multiome.status.tsv"), emit: status
    tuple val(meta), path("${meta.id}.sparsh_multiome"),            emit: results
    tuple val(meta), path("${meta.id}.outside_classifiers.tsv"),    emit: outside, optional: true
    path "versions.yml",                                            emit: versions, topic: versions

    script:
    def copy_number_arg  = params.sparsh_multiome_no_ichorcna ? '--no_ichorcna' : ''
    def copy_number_note = params.sparsh_multiome_no_ichorcna
        ? "--no_ichorcna: the tool's own ploidy fit and allele scan are skipped; copy number is the pipeline's"
        : "the tool's own ploidy fit and allele scan are run (params.sparsh_multiome_no_ichorcna is off)"
    def copy_number_word = params.sparsh_multiome_no_ichorcna ? 'skipped by --no_ichorcna' : 'run'
    def sv_screen_arg    = params.sparsh_multiome_no_sv_screen ? '--no_sv_screen' : ''
    def sv_screen_note   = params.sparsh_multiome_no_sv_screen
        ? "--no_sv_screen: the tool's own search for rearrangements is skipped; rearrangements are the pipeline's"
        : "the tool's own search for rearrangements is run (params.sparsh_multiome_no_sv_screen is off)"
    def sv_screen_word   = params.sparsh_multiome_no_sv_screen ? 'skipped by --no_sv_screen' : 'run'
    def predictions      = classifier.toString().tokenize('/').last() == 'NO_FILE' ? '' : "${classifier}/prediction"
    def shared_folder    = shared.toString().tokenize('/').last() == 'NO_FILE' ? '' : "${shared}"
    def all_folder       = all_reads.toString().tokenize('/').last() == 'NO_FILE' ? '' : "${all_reads}"
    def second_list      = all_folder ? panelValue(meta, 'multiome_second_alignment_signatures') ?: '' : ''
    def shared_reference = "${params.sparsh_resources}/${params.sparsh_reference}"
    // The outside classifiers: the tool's own option, for a panel that asks
    // for them. ClinAML is told of a model folder that does not exist, so
    // that it is not run whatever a user of the server has installed; BALL6
    // needs an option of its own, which is not given.
    def outside      = params.sparsh_multiome_outside && panelValue(meta, 'multiome_outside_classifiers')
    def outside_arg  = outside ? '--run_r_classifiers --clinaml_model_dir clinaml_is_left_out' : ''
    def outside_word = outside ? 'run by --run_r_classifiers' : 'not run'
    def places           = [params.sparsh_multiome_dir, params.sparsh_multiome_weights, params.sparsh_multiome_modkit,
                            params.conda_sparsh_multiome, params.conda_awgs_sv, params.hg38_fasta, shared_reference,
                            outside ? file(params.sparsh_multiome_rscript).parent.parent : null].findAll()
                               .collect { "--location ${it}" }.join(' ')
    """
    set -euo pipefail
    export PYTHONDONTWRITEBYTECODE=1          # nothing is written into the checkout
    export MPLCONFIGDIR=\$PWD/.mpl
    mkdir -p ${meta.id}.sparsh_multiome

    tool_state=\$(check_pinned_clone.py --clone ${params.sparsh_multiome_dir} --pin ${pin_table})
    tool_version=\$(head -1 ${params.sparsh_multiome_dir}/VERSION)
    resources_state=\$(check_resource_files.py --folder ${params.sparsh_multiome_weights} --table ${weights_table})
    echo "SPARSH multiome: \$tool_state; weights: \$resources_state" >&2

    modified_base_gate.py --bam ${bam} --sample ${meta.id} \\
        --reads ${params.methylation_gate_reads} --out methylation_gate.tsv

    # The classifier's predictions, when its step ran and wrote them.
    predictions_arg=""
    predictions_note="no predictions of the classifier were handed to the tool"
    predictions_word="not handed over"
    if [ -n "${predictions}" ] && [ -s "${predictions}/predictions.csv" ]; then
        predictions_arg="--sparsh_predictions ${predictions}"
        predictions_note="--sparsh_predictions: the tool reads the call of the classifier of this run"
        predictions_word="handed over by --sparsh_predictions"
    fi

    # The reads the tool makes its own extraction from: the hg38 alignment,
    # or the reads aligned to the classifier's reference, when the
    # classifier's step of this run kept them.
    reads="${bam}"
    reads_args="--bam_build hg38 --reference ${params.hg38_fasta}"
    reads_note="the tool makes its own extraction from the hg38 alignment; its marrow population view needs reads on the classifier's reference and is left out by the tool"
    reads_word="its own, of the hg38 alignment"
    if [ -n "${shared_folder}" ] && [ -s "${shared_folder}/${meta.id}.grch37.bam" ]; then
        reads="${shared_folder}/${meta.id}.grch37.bam"
        reads_args="--bam_build hg19 --reference ${shared_reference}"
        reads_note="the tool makes its own extraction from the reads aligned to the classifier's reference, which the classifier's step of this run kept (--bam_build hg19)"
        reads_word="its own, of the reads aligned to the classifier's reference"
    fi

    # All reads as a second alignment, for the signatures the panel block names.
    second_args=()
    second_note=""
    second_word="none"
    if [ -n "${second_list}" ] && [ -s "${all_folder}/${meta.id}.grch37.bam" ]; then
        second_args=(--column "second_bam=${all_folder}/${meta.id}.grch37.bam" --column "second_bam_signatures=${second_list}")
        second_note="; all reads were given beside the main input, as a second alignment read for ${second_list} alone (second_bam)"
        second_word="all reads, for ${second_list} alone"
    fi

    # The R environment of the outside classifiers is the pinned one, and
    # nothing of a user's own R is read.
    outside_note=""
    if [ "${outside ? 'yes' : 'no'}" = yes ]; then
        r_state=\$(check_r_packages.py --rscript ${params.sparsh_multiome_rscript} --pin ${pin_table})
        echo "outside classifiers: \$r_state" >&2
        export SPARSH_RSCRIPT_BIN=${params.sparsh_multiome_rscript}
        export R_LIBS_USER=/nonexistent R_PROFILE_USER=/nonexistent R_ENVIRON_USER=/nonexistent
    fi

    summary_args=()
    stated_note="the tool was not run"
    paths_note="paths of the server: no file of the tool"
    if ! grep -q "not assessed" methylation_gate.tsv; then
        # The tool's own sample sheet, one row. The stated values come from
        # the environment; the line printed names which were stated, by name.
        stated_note=\$(addon_sample_sheet.py \\
            --column "sample=${meta.id}" --column "bam=\$reads" "\${second_args[@]}" \\
            --stated "blast_pct=STATED_BLAST_PERCENT=blast percentage" \\
            --stated "age_years=STATED_AGE_YEARS=age in years" \\
            --out ${meta.id}.tsv)
        python ${params.sparsh_multiome_dir}/run_bam.py \\
            --sample_sheet ${meta.id}.tsv \\
            \$reads_args \\
            --weights_root ${params.sparsh_multiome_weights} \\
            --modkit_bin   ${params.sparsh_multiome_modkit} \\
            --samtools_bin ${params.conda_awgs_sv}/bin/samtools \\
            --threads      ${task.cpus} \\
            --device       cpu \\
            ${copy_number_arg} ${sv_screen_arg} ${outside_arg} \\
            \$predictions_arg \\
            --out_dir      ${meta.id}.sparsh_multiome \\
            2>&1 | mask_stated_values.py --rules ${log_masks} --addon sparsh_multiome \\
            > sparsh_multiome.log || { rm -f ${meta.id}.tsv; tail -30 sparsh_multiome.log >&2; exit 1; }
        rm -f ${meta.id}.tsv                                                   # the sheet held the stated values
        cp sparsh_multiome.log ${meta.id}.sparsh_multiome/
        find ${meta.id}.sparsh_multiome -type d -name bam_staging -empty -delete   # the tool's empty staging folder
        summary=\$(find ${meta.id}.sparsh_multiome -name '${meta.id}.summary.json' | head -1)
        if [ -z "\$summary" ]; then
            echo "ERROR: the tool wrote no summary for ${meta.id}" >&2
            exit 1
        fi
        # the call at the finest level the tool states it, the tier it reports, the probability of that row
        summary_args=(--summary "\$summary" --passed-field qc.qc_gate.passed --message-field qc.qc_gate.message
                      --call-field "step4_class_call_row.class|step4_class_call_row.family|step4_class_call_row.lineage"
                      --level-field step4_class_call_row.reporting_tier --score-field step4_class_call_row.probability
                      --fact "consensus call=clinical_signatures.consensus_diagnosis.consensus_call"
                      --fact "its confidence=clinical_signatures.consensus_diagnosis.consensus_confidence"
                      --fact "its tier=clinical_signatures.consensus_diagnosis.concordance_tier"
                      --fact "lineage of the call=step4_class_call_row.lineage"
                      --fact "lineage the tool reads its patterns in=gate_lineage"
                      --fact "methylation read by=methylation_reader.route"
                      --fact "extraction settings verified by the tool=methylation_reader.pileup_settings_verified"
                      --fact "reference of the tool's positions=qc.genome_build")
        # what the outside classifiers said, one row per result; which were left out, with the reason
        if [ "${outside ? 'yes' : 'no'}" = yes ]; then
            outside_note="; \$(outside_classifiers.py --case ${meta.id} --folder ${meta.id}.sparsh_multiome \\
                --summary "\$summary" --table ${outside_table} --use-note "${params.addon_use_note}" \\
                --out ${meta.id}.outside_classifiers.tsv)"
            check_table_cells.py --table ${meta.id}.outside_classifiers.tsv
        fi
        # which row of the status table the tool's page belongs to, for the report of the case;
        # with a sample sheet the tool writes the sample's files into a folder of the sample's name
        page=\$(find ${meta.id}.sparsh_multiome -name '${meta.id}.expr_report.html' | head -1)
        if [ -n "\$page" ]; then
            printf 'file\\trow\\tpage\\n%s\\t1\\t%s\\n' ${meta.id}.sparsh_multiome.status.tsv ${meta.id}.expr_report.html \\
                > "\$(dirname "\$page")/${meta.id}.expr_report.pages.tsv"
        fi
        # Paths of the server are struck from what is published; then the gate reads the folder again.
        mkdir -p as_written
        find ${meta.id}.sparsh_multiome -maxdepth 1 -name '*_batch_report.html' -exec cp {} as_written/ \\;
        paths_note=\$(server_paths.py --folder ${meta.id}.sparsh_multiome --strip \\
            --never-edit '*.expr_report.html' --leave-out '*_batch_report.html' \\
            ${places} \\
            --report ${meta.id}.sparsh_multiome/${meta.id}.server_paths.tsv)
        check_table_cells.py --table ${meta.id}.sparsh_multiome/${meta.id}.server_paths.tsv
        server_paths.py --folder ${meta.id}.sparsh_multiome --check ${places} --report server_paths.check.tsv >&2
    fi

    addon_status.py \\
        --sample          ${meta.id} \\
        --addon           sparsh_multiome \\
        --gate            methylation_gate.tsv \\
        "\${summary_args[@]}" \\
        --tool-version    "\$tool_version" \\
        --tool-state      "\$tool_state" \\
        --resources-state "\$resources_state" \\
        --tool-options    "${copy_number_note}; ${sv_screen_note}; \$predictions_note; \$reads_note\$second_note; \$stated_note\$outside_note; \$paths_note" \\
        --use-note        "${params.addon_use_note}" \\
        --out             ${meta.id}.sparsh_multiome.status.tsv
    check_table_cells.py --table ${meta.id}.sparsh_multiome.status.tsv

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        sparsh_multiome: \$(GIT_OPTIONAL_LOCKS=0 git -C ${params.sparsh_multiome_dir} log -1 --format='%h %cs' 2>/dev/null || echo unknown)
        sparsh_multiome own ploidy fit and allele scan: ${copy_number_word}
        sparsh_multiome own search for rearrangements: ${sv_screen_word}
        sparsh_multiome predictions of the classifier: \$predictions_word
        sparsh_multiome methylation extraction: \$reads_word
        sparsh_multiome second alignment: \$second_word
        sparsh_multiome outside classifiers: ${outside_word}
        outside_classifiers.py: \$(outside_classifiers.py --version | awk '{print \$NF}')
        check_r_packages.py: \$(check_r_packages.py --version | awk '{print \$NF}')
        modified_base_gate.py: \$(modified_base_gate.py --version | awk '{print \$NF}')
        addon_sample_sheet.py: \$(addon_sample_sheet.py --version | awk '{print \$NF}')
        mask_stated_values.py: \$(mask_stated_values.py --version | awk '{print \$NF}')
        server_paths.py: \$(server_paths.py --version | awk '{print \$NF}')
        addon_status.py: \$(addon_status.py --version | awk '{print \$NF}')
        check_pinned_clone.py: \$(check_pinned_clone.py --version | awk '{print \$NF}')
        check_resource_files.py: \$(check_resource_files.py --version | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    mkdir -p ${meta.id}.sparsh_multiome
    touch ${meta.id}.sparsh_multiome.status.tsv ${meta.id}.outside_classifiers.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
