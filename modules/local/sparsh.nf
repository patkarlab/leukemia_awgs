// SPARSH, the methylation classifier, as an optional add-on (params.sparsh,
// off by default): the class of acute leukaemia that the DNA methylation of
// the reads fits best, read with the model the tool was published with.
//
// The tool is a pinned external dependency and nothing of it is edited:
//   - the checkout (params.sparsh_dir) must be the commit of the pin table
//     with no tracked file changed (check_pinned_clone.py);
//   - the resources folder (params.sparsh_resources: the model, the
//     reference its sites are placed on and the array manifest) must hold
//     exactly the files of the checksum table (check_resource_files.py);
//   - it runs in its own environment (params.conda_sparsh), made from the
//     tool's own environment file.
//
// Two steps.
//
// SPARSH_PILEUP. The tool reads methylation calls of reads aligned to its
// own reference (GRCh37) and to no other. The reads of the hg38 alignment,
// which keeps the modified-base tags, are returned to unaligned reads,
// aligned to the tool's reference and piled up. The commands are those of
// the tool's own sample runner (scripts/run_sample.py, steps bam and
// methylation), written here as one stream so that no second copy of the
// reads is kept on disk. The pileup is what the next step reads. The
// alignment is removed once the pileup is made, unless the multiome add-on
// of the same run reads the same alignment
// (params.methylation_shared_alignment): that tool makes its own methylation
// extraction from these reads, so the alignment then stays beside the
// pileup, in the work folder only.
//
// SPARSH. The tool's own step scripts on that pileup: bedmethyl_to_csv.py,
// ont_coverage.py, predict.py and report.py.
//
// Copy number: the tool's sample runner always ends with a copy number step
// of its own (scripts/karyotype.py) and has no option that leaves it out.
// The pipeline has its own copy number steps. So it calls the tool's step
// scripts one by one, as the tool's README describes for many samples, and
// never the copy number script.
//
// Input gate: an alignment without modified-base tags (a run basecalled
// without a methylation model) gives the status "not assessed: no
// methylation calls" and both steps end without an error. The tool's own
// quality check (the share of the model's sites the reads cover) is written
// to the status the same way.
//
// Paths of the server: the tool writes the folders of its model and of the
// task into its record of the run and its log. The files that are published
// are passed through server_paths.py, which strikes the folders of every
// such path and writes a table of what it did beside them; the tool's pages
// are never rewritten. The same script then reads the folder again as a
// gate: a file that still holds such a path stops the step.
//
// For the report of a case: the status row carries the tool's call, its
// level and its score beside the status, and the tool's page of the case is
// written so that it stands alone (its one link, to the tool's list of the
// samples of a run, is taken out; any other link stops the step), with a
// small index that names the row of the status table the page belongs to.
//
// Research use: the result is published beside the other results and feeds
// no classification.

process SPARSH_PILEUP {
    tag      "${meta.id}"
    label    'process_high'
    conda    params.conda_sparsh

    input:
    tuple val(meta), path(bam), path(bai)
    path  pin_table
    path  weights_table

    output:
    tuple val(meta), path("${meta.id}.methylation_gate.tsv"), path("${meta.id}.sparsh_input"), emit: input
    path "versions.yml",                                                                       emit: versions, topic: versions

    script:
    def reference = "${params.sparsh_resources}/${params.sparsh_reference}"
    def keep_alignment = (params.sparsh_multiome && params.methylation_shared_alignment) ? 'yes' : 'no'
    """
    set -euo pipefail
    export PYTHONDONTWRITEBYTECODE=1          # nothing is written into the checkout
    mkdir -p ${meta.id}.sparsh_input sort_tmp

    check_pinned_clone.py --clone ${params.sparsh_dir} --pin ${pin_table} >&2
    check_resource_files.py --folder ${params.sparsh_resources} --table ${weights_table} >&2

    # The gate reads the alignment with a library that the tool's own
    # environment does not hold: it runs with the pipeline's Python.
    ${params.conda_awgs_sv}/bin/python3 \$(command -v modified_base_gate.py) --bam ${bam} --sample ${meta.id} \\
        --reads ${params.methylation_gate_reads} --out ${meta.id}.methylation_gate.tsv

    if ! grep -q "not assessed" ${meta.id}.methylation_gate.tsv; then
        index=${reference}.map-ont.mmi
        [ -e "\$index" ] || index=${reference}
        reads=\$(samtools view -c -@ 15 -F 0x900 ${bam})
        samtools view -@ 4 -u -F 0x900 ${bam} \\
            | samtools reset -@ 2 -o - - \\
            | samtools fastq -@ 4 -T MM,ML,MN - \\
            | minimap2 -t ${task.cpus} -ax map-ont -y "\$index" - \\
            | samtools sort -@ 8 -m 1G -T sort_tmp/sort -o ${meta.id}.grch37.bam -
        samtools index -@ 8 ${meta.id}.grch37.bam
        aligned=\$(samtools view -c -@ 15 -F 0x900 ${meta.id}.grch37.bam)
        if [ "\$aligned" != "\$reads" ]; then
            echo "ERROR: ${meta.id}: \$aligned primary records after the alignment to the tool's reference, \$reads reads before" >&2
            exit 1
        fi
        modkit pileup --ref ${reference} -t ${task.cpus} \\
            --modified-bases 5mC 5hmC --combine-mods --cpg --suppress-progress \\
            ${meta.id}.grch37.bam ${meta.id}.sparsh_input/${meta.id}_pileup.bed
        gzip ${meta.id}.sparsh_input/${meta.id}_pileup.bed
        if [ "${keep_alignment}" = "yes" ]; then
            # the multiome add-on of this run makes its own extraction from this alignment
            mv ${meta.id}.grch37.bam ${meta.id}.grch37.bam.bai ${meta.id}.sparsh_input/
        else
            rm ${meta.id}.grch37.bam ${meta.id}.grch37.bam.bai
        fi
    fi
    rmdir sort_tmp

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        sparsh: \$(GIT_OPTIONAL_LOCKS=0 git -C ${params.sparsh_dir} log -1 --format='%h %cs' 2>/dev/null || echo unknown)
        sparsh alignment kept for the multiome add-on: ${keep_alignment}
        samtools: \$(samtools --version | head -1 | awk '{print \$2}')
        minimap2: \$(minimap2 --version)
        modkit: \$(modkit --version | awk '{print \$NF}')
        modified_base_gate.py: \$(${params.conda_awgs_sv}/bin/python3 \$(command -v modified_base_gate.py) --version | awk '{print \$NF}')
        check_pinned_clone.py: \$(check_pinned_clone.py --version | awk '{print \$NF}')
        check_resource_files.py: \$(check_resource_files.py --version | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    mkdir -p ${meta.id}.sparsh_input
    touch ${meta.id}.methylation_gate.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}

process SPARSH {
    tag      "${meta.id}"
    label    'process_medium'
    conda    params.conda_sparsh

    input:
    tuple val(meta), path(gate), path(pileup_folder)
    path  pin_table
    path  weights_table

    output:
    tuple val(meta), path("${meta.id}.sparsh.status.tsv"), emit: status
    tuple val(meta), path("${meta.id}.sparsh"),            emit: results
    path "versions.yml",                                   emit: versions, topic: versions

    script:
    def tool      = params.sparsh_dir
    def model     = "${params.sparsh_resources}/${params.sparsh_model}"
    def manifest  = "${params.sparsh_resources}/${params.sparsh_manifest}"
    def out       = "${meta.id}.sparsh"
    def asked     = "the tool's step scripts on reads aligned to its own reference; its copy number step is not run"
    def places    = [tool, params.sparsh_resources, params.conda_sparsh, params.conda_awgs_sv]
                        .collect { "--location ${it}" }.join(' ')
    """
    set -euo pipefail
    export PYTHONDONTWRITEBYTECODE=1          # nothing is written into the checkout
    export MPLCONFIGDIR=\$PWD/.mpl
    mkdir -p ${out}/methylation

    tool_state=\$(check_pinned_clone.py --clone ${tool} --pin ${pin_table})
    tool_version=\$(head -1 ${tool}/VERSION)
    resources_state=\$(check_resource_files.py --folder ${params.sparsh_resources} --table ${weights_table})
    echo "SPARSH: \$tool_state; resources: \$resources_state" >&2

    summary_args=()
    paths_note="paths of the server: no file of the tool"
    if ! grep -q "not assessed" ${gate}; then
        {
            python ${tool}/scripts/bedmethyl_to_csv.py --bedmethyl ${pileup_folder}/${meta.id}_pileup.bed.gz \\
                --manifest ${manifest} --sample ${meta.id} --out ${out}/methylation/${meta.id}.csv --strands both
            python ${tool}/scripts/ont_coverage.py --run ${model} ${out}/methylation/${meta.id}.csv \\
                --output ${out}/coverage.csv
            python ${tool}/scripts/predict.py --model_dir ${model} --samples ${out}/methylation/${meta.id}.csv \\
                --output_dir ${out}/prediction --device cpu
            python ${tool}/scripts/report.py --predictions_dir ${out}/prediction --output_dir ${out}/report
        } > sparsh.log 2>&1 || { tail -30 sparsh.log >&2; exit 1; }
        cp sparsh.log ${out}/
        pages=\$(find ${out}/report/cases -name '*.html' | wc -l)
        if [ "\$pages" != 1 ]; then
            echo "ERROR: the tool wrote \$pages pages for ${meta.id}; one is expected" >&2
            exit 1
        fi
        # the page of the case beside the folder of the tool's report, standing alone: its one link,
        # to the tool's list of the samples of a run, is taken out; a page with any other link stops the step
        sed 's#<nav class="nav"><a href="../index.html">All samples</a></nav>##' ${out}/report/cases/*.html \\
            > ${out}/${meta.id}.report.html
        links=\$(grep -oE '(href|src)="[^"]*"' ${out}/${meta.id}.report.html | grep -cvE '="(#|data:)' || true)
        if [ "\$links" != 0 ]; then
            echo "ERROR: the tool's page of ${meta.id} holds \$links link(s) the step does not know; it would not stand alone" >&2
            exit 1
        fi
        # which row of the status table the page belongs to, for the report of the case
        printf 'file\\trow\\tpage\\n%s\\t1\\t%s\\n' ${meta.id}.sparsh.status.tsv ${meta.id}.report.html \\
            > ${out}/${meta.id}.report.pages.tsv
        # the tool's row of the sample as the pipeline's steps read it; the tool's own verdict is its note
        table_row_record.py --table ${out}/prediction/predictions.csv --drop file \\
            --passed-when-empty note \\
            --passed-message "the reads cover {coverage_pct:.1f} per cent of the model's sites" \\
            --also run=${out}/prediction/prediction_info.json \\
            --json ${out}/${meta.id}.summary.json --tsv ${out}/${meta.id}.class_call.tsv
        check_table_cells.py --table ${out}/${meta.id}.class_call.tsv
        # Paths of the server are struck from what is published; then the gate reads the folder again.
        paths_note=\$(server_paths.py --folder ${out} --strip --never-edit '*.html' ${places} \\
            --report ${out}/${meta.id}.server_paths.tsv)
        check_table_cells.py --table ${out}/${meta.id}.server_paths.tsv
        server_paths.py --folder ${out} --check ${places} --report server_paths.check.tsv >&2
        # the call as the tool reports it, the level it reports it at, and the score that belongs to that level
        summary_args=(--summary ${out}/${meta.id}.summary.json --passed-field check.passed --message-field check.message
                      --call-field row.reported_call --level-field row.reported_level --score-field row.confidence
                      --score-by-level family=row.family_prob --score-by-level lineage=row.lineage_prob
                      --fact "most probable class=row.prediction" --fact "its probability=row.confidence"
                      --fact "second class=row.top2_class" --fact "its probability=row.top2_prob"
                      --fact "family=row.family" --fact "its probability=row.family_prob"
                      --fact "lineage=row.lineage" --fact "its probability=row.lineage_prob"
                      --fact "model's sites covered, per cent=row.coverage_pct" --fact "model=also.run.model_name")
    fi

    addon_status.py \\
        --sample          ${meta.id} \\
        --addon           sparsh \\
        --gate            ${gate} \\
        "\${summary_args[@]}" \\
        --tool-version    "\$tool_version" \\
        --tool-state      "\$tool_state" \\
        --resources-state "\$resources_state" \\
        --tool-options    "${asked}; \$paths_note" \\
        --use-note        "${params.addon_use_note}" \\
        --out             ${meta.id}.sparsh.status.tsv
    check_table_cells.py --table ${meta.id}.sparsh.status.tsv

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        sparsh: \$(GIT_OPTIONAL_LOCKS=0 git -C ${tool} log -1 --format='%h %cs' 2>/dev/null || echo unknown)
        sparsh own copy number step: not run
        python: \$(python --version | awk '{print \$2}')
        torch: \$(python -c 'import torch; print(torch.__version__)')
        table_row_record.py: \$(table_row_record.py --version | awk '{print \$NF}')
        server_paths.py: \$(server_paths.py --version | awk '{print \$NF}')
        addon_status.py: \$(addon_status.py --version | awk '{print \$NF}')
        check_table_cells.py: \$(check_table_cells.py --version | awk '{print \$NF}')
        check_pinned_clone.py: \$(check_pinned_clone.py --version | awk '{print \$NF}')
        check_resource_files.py: \$(check_resource_files.py --version | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    mkdir -p ${meta.id}.sparsh
    touch ${meta.id}.sparsh.status.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
