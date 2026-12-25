// SPARSH multiome as an optional add-on (params.sparsh_multiome, off by
// default): methylation-based virtual expression, signatures and subtype of
// the hg38 alignment, which keeps the modified-base tags of the reads.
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
// One pileup: when the SPARSH step ran in the same run and kept its
// alignment (params.methylation_shared_pileup), the tool does not make a
// pileup of its own. It reads the classifier's pileup by its own option
// --modkit_pileup, together with the reads aligned to the classifier's
// reference (--bam_build hg19), because it checks a pileup against the
// alignment it was made from. The tool marks such a pileup as coming from
// outside with settings it cannot verify; that is in its summary. Its
// positions are then on the classifier's reference. Otherwise the input is
// the placeholder and the tool piles up the hg38 alignment itself.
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
// Research use: the result is published beside the other results and feeds
// no classification.

process SPARSH_MULTIOME {
    tag      "${meta.id}"
    label    'process_medium'
    conda    params.conda_sparsh_multiome

    input:
    tuple val(meta), path(bam), path(bai), path(shared, stageAs: 'shared_pileup/*'), path(classifier, stageAs: 'classifier/*')
    path  pin_table
    path  weights_table

    output:
    tuple val(meta), path("${meta.id}.sparsh_multiome.status.tsv"), emit: status
    tuple val(meta), path("${meta.id}.sparsh_multiome"),            emit: results
    path "versions.yml",                                            emit: versions, topic: versions

    script:
    def copy_number_arg  = params.sparsh_multiome_no_ichorcna ? '--no_ichorcna' : ''
    def copy_number_note = params.sparsh_multiome_no_ichorcna
        ? "--no_ichorcna: the tool's own ploidy fit and allele scan are skipped; copy number is the pipeline's"
        : "the tool's own ploidy fit and allele scan are run (params.sparsh_multiome_no_ichorcna is off)"
    def copy_number_word = params.sparsh_multiome_no_ichorcna ? 'skipped by --no_ichorcna' : 'run'
    def predictions      = classifier.toString().tokenize('/').last() == 'NO_FILE' ? '' : "${classifier}/prediction"
    def shared_folder    = shared.toString().tokenize('/').last() == 'NO_FILE' ? '' : "${shared}"
    def shared_reference = "${params.sparsh_resources}/${params.sparsh_reference}"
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

    # The alignment and the pileup the tool reads: its own pileup of the
    # hg38 alignment, or the classifier's pileup with the alignment it was
    # made from, when the classifier's step of this run kept both.
    input_args="--bam ${bam} --bam_build hg38 --reference ${params.hg38_fasta}"
    pileup_note="the tool makes its own pileup of the hg38 alignment"
    pileup_word="its own, of the hg38 alignment"
    if [ -n "${shared_folder}" ] && [ -s "${shared_folder}/${meta.id}_pileup.bed.gz" ] && [ -s "${shared_folder}/${meta.id}.grch37.bam" ]; then
        input_args="--bam ${shared_folder}/${meta.id}.grch37.bam --bam_build hg19 --reference ${shared_reference} --modkit_pileup ${shared_folder}/${meta.id}_pileup.bed.gz"
        pileup_note="--modkit_pileup: the tool reads the pileup of the classifier's step, with the reads aligned to that tool's reference (--bam_build hg19)"
        pileup_word="the classifier's, of the reads aligned to its reference"
    fi

    summary_args=()
    if ! grep -q "not assessed" methylation_gate.tsv; then
        python ${params.sparsh_multiome_dir}/run_bam.py \\
            --sample       ${meta.id} \\
            \$input_args \\
            --weights_root ${params.sparsh_multiome_weights} \\
            --modkit_bin   ${params.sparsh_multiome_modkit} \\
            --samtools_bin ${params.conda_awgs_sv}/bin/samtools \\
            --threads      ${task.cpus} \\
            --device       cpu \\
            ${copy_number_arg} \\
            \$predictions_arg \\
            --out_dir      ${meta.id}.sparsh_multiome \\
            > sparsh_multiome.log 2>&1 || { tail -30 sparsh_multiome.log >&2; exit 1; }
        cp sparsh_multiome.log ${meta.id}.sparsh_multiome/
        rmdir ${meta.id}.sparsh_multiome/bam_staging 2>/dev/null || true      # the tool's empty staging folder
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
                      --fact "pileup read by=methylation_reader.route"
                      --fact "pileup settings verified by the tool=methylation_reader.pileup_settings_verified"
                      --fact "reference of the tool's positions=qc.genome_build")
        # which row of the status table the tool's page belongs to, for the report of the case
        page=\$(find ${meta.id}.sparsh_multiome -maxdepth 1 -name '${meta.id}.expr_report.html' | head -1)
        if [ -n "\$page" ]; then
            printf 'file\\trow\\tpage\\n%s\\t1\\t%s\\n' ${meta.id}.sparsh_multiome.status.tsv ${meta.id}.expr_report.html \\
                > ${meta.id}.sparsh_multiome/${meta.id}.expr_report.pages.tsv
        fi
    fi

    addon_status.py \\
        --sample          ${meta.id} \\
        --addon           sparsh_multiome \\
        --gate            methylation_gate.tsv \\
        "\${summary_args[@]}" \\
        --tool-version    "\$tool_version" \\
        --tool-state      "\$tool_state" \\
        --resources-state "\$resources_state" \\
        --tool-options    "${copy_number_note}; \$predictions_note; \$pileup_note" \\
        --use-note        "${params.addon_use_note}" \\
        --out             ${meta.id}.sparsh_multiome.status.tsv
    check_table_cells.py --table ${meta.id}.sparsh_multiome.status.tsv

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        sparsh_multiome: \$(GIT_OPTIONAL_LOCKS=0 git -C ${params.sparsh_multiome_dir} log -1 --format='%h %cs' 2>/dev/null || echo unknown)
        sparsh_multiome own ploidy fit and allele scan: ${copy_number_word}
        sparsh_multiome predictions of the classifier: \$predictions_word
        sparsh_multiome pileup: \$pileup_word
        modified_base_gate.py: \$(modified_base_gate.py --version | awk '{print \$NF}')
        addon_status.py: \$(addon_status.py --version | awk '{print \$NF}')
        check_pinned_clone.py: \$(check_pinned_clone.py --version | awk '{print \$NF}')
        check_resource_files.py: \$(check_resource_files.py --version | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    mkdir -p ${meta.id}.sparsh_multiome
    touch ${meta.id}.sparsh_multiome.status.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
