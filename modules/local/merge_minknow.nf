process MERGE_MINKNOW {
    tag   "${meta.id}"
    label 'process_medium'

    input:
    tuple val(meta), path(minknow_input)

    output:
    tuple val(meta), path("${meta.id}.minknow.merged.bam"), emit: merged_bam
    tuple val(meta), path("${meta.id}.primary_reads.txt"),  emit: primary_reads
    path "versions.yml",                                    emit: versions, topic: versions

    script:
    // The P2i / MinKNOW writes one BAM per ~1.5 h of sequencing, so a sample's
    // reads arrive as a FOLDER of many BAMs. This step concatenates them into
    // a single BAM that both realign steps then consume.
    //
    // We use `samtools cat`, NOT `samtools merge`:
    //   - All chunk BAMs come from the same run with identical @SQ headers, so
    //     concatenation is valid (samtools cat requires matching references).
    //   - cat just glues BGZF blocks: fast, no coordinate re-sort.
    //   - The next pipeline step is `samtools fastq`, which reads every record
    //     regardless of order, so a globally-sorted merge would be wasted work.
    //
    // The input path may be either a DIRECTORY (real P2i output) or a SINGLE
    // BAM file (a sample sheet may point at one realigned BAM). Both
    // are handled so existing sheets keep working.
    //
    // The primary records are counted here, once, for the steps that compare
    // their own output with the input. The count is made on the input files,
    // several files side by side, while the copy is written: it needs no
    // second pass over the merged file, and a read lost anywhere between the
    // sequencer's files and an alignment shows in the comparison.
    """
    set -euo pipefail

    # Collect the input BAM(s) into a file list.
    bam_list=\$(mktemp)
    if [ -d "${minknow_input}" ]; then
        # Directory: take every *.bam at its top level. Point the sample sheet
        # at the folder that directly contains the pass BAMs (e.g. .../bam_pass).
        find "${minknow_input}/" -maxdepth 1 -name '*.bam' | sort > "\$bam_list"
    else
        # Single file: pass through (cat of one BAM just copies the blocks).
        echo "${minknow_input}" > "\$bam_list"
    fi

    n_bam=\$(wc -l < "\$bam_list")
    if [ "\$n_bam" -eq 0 ]; then
        echo "ERROR: no .bam files found in input '${minknow_input}' for sample ${meta.id}" >&2
        exit 1
    fi
    echo "Merging \$n_bam BAM chunk(s) for sample ${meta.id}"

    # Count the primary records of the input files, one line for a file: as
    # many files at a time as the step has processors, and where there are
    # fewer files than processors the rest goes to the reading of each.
    side_by_side=\$(( n_bam < ${task.cpus} ? n_bam : ${task.cpus} ))
    tr '\\n' '\\0' < "\$bam_list" \\
        | xargs -0 -n 1 -P "\$side_by_side" samtools view -@ \$(( ${task.cpus} / side_by_side - 1 )) -c -F 0x900 > counts.txt &
    counting=\$!

    # Concatenate. -b takes a file-of-filenames. No sort, no index needed.
    samtools cat -b "\$bam_list" -o ${meta.id}.minknow.merged.bam

    # Sanity: confirm the merged BAM is structurally valid and non-empty.
    samtools quickcheck ${meta.id}.minknow.merged.bam
    wait "\$counting"                # a file that could not be read stops the step here
    n_counted=\$(wc -l < counts.txt)
    if [ "\$n_counted" -ne "\$n_bam" ]; then
        echo "ERROR: \$n_counted of \$n_bam input files were counted for ${meta.id}" >&2
        exit 1
    fi
    n_reads=\$(awk '{ n += \$1 } END { printf "%d", n }' counts.txt)
    echo "Primary records of the input of ${meta.id}: \$n_reads"
    if [ "\$n_reads" -eq 0 ]; then
        echo "ERROR: the input of ${meta.id} contains zero reads" >&2
        exit 1
    fi
    echo "\$n_reads" > ${meta.id}.primary_reads.txt

    rm -f "\$bam_list" counts.txt

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        samtools: \$(samtools --version | head -1 | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.minknow.merged.bam
    echo 0 > ${meta.id}.primary_reads.txt
    echo '"${task.process}": stub' > versions.yml
    """
}
