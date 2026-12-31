/*
 * JUNCTION_EVIDENCE
 *
 * Counts, from the T2T alignments, the distinct molecules behind each
 * reportable junction of the annotated fusion table, and describes its
 * support in the columns "evidence" and "default_view". Nothing is gated:
 * "reportable" is what ANNOTATE_AL_FUSIONS wrote from the name, the
 * anchor, the tier and the exclusion list. The values of the panel's
 * rules (assets/al_evidence_rules.tsv, the panel block's evidence_rules)
 * are the dashboard's default view, which the reader can change.
 *
 * A panel without the key sends the NO_FILE placeholder. Its table is
 * passed through byte for byte, so the legacy panels' output is what
 * AUGMENT_SV_SUPPORT wrote. This process publishes the table for every
 * panel; AUGMENT_SV_SUPPORT's output is an intermediate.
 *
 *   <id>.leukemia_annotated.tsv   the table, with junction_callers,
 *                                 support_molecules, junction_reads,
 *                                 evidence and default_view where the
 *                                 panel has rules
 *
 * The two strands of a molecule can be two reads. They are told from two
 * molecules by the pore and the time of each read, which the alignment to
 * T2T does not carry: the step looks the supporting reads up by name in the
 * files of the sequencer, which are handed in for that alone. They are read
 * side by side; the merged file of the same reads takes four times as long.
 *
 * junction_ids_v1: where the panel has rules the table also says which
 * rows are one junction (junction_id, junction_rows) and how far the
 * nearest other junction lies (nearest_junction_bp, nearest_junction_id).
 * The distance is junction_tolerance_bp of the same rules, the row the
 * molecules and the callers of a junction are read with. The report
 * reads the columns and groups nothing itself.
 *
 * exchange_pairing_v1: and which junctions between two chromosomes are
 * one exchange (exchange_id), the rows MERGE_TRANSLOCATIONS writes as one.
 * The pairing distance is exchange_pairing_bp of the same rules; the
 * clusters are made by the functions of merge_translocations.py with the
 * anchor table and the spread that step is given, and that step checks
 * that its rows are these ids.
 */
process JUNCTION_EVIDENCE {
    tag   "${meta.id} [${meta.panel}]"
    label 'process_low'

    input:
    // The table is staged under another name: the output has the name the
    // input was published under before this process existed.
    // The value: whether a junction is counted for the row's own
    // type; handed in by the workflow from the panel block, as the merge is.
    // After it the anchor table of the panel: its column
    // dispersed_breakpoints, for the exchange ids, as MERGE_TRANSLOCATIONS
    // reads it.
    tuple val(meta), path(table, stageAs: 'evidence_in.tsv'), path(bam), path(bai), path(reads, stageAs: 'sequencer/*'), path(rules, stageAs: 'evidence_rules/*'), val(by_orientation), path(anchors), path(known_places, stageAs: 'known_places/*'), path(receptor_loci, stageAs: 'receptor_loci/*'), path(gene_model, stageAs: 'gene_model/*')

    output:
    tuple val(meta), path("${meta.id}.leukemia_annotated.tsv"), emit: annotated
    // The rules this table was described with, for the dashboard, which
    // opens the Rearrangements tab at their values. Not written for a
    // panel without rules.
    tuple val(meta), path("${meta.id}.evidence_rules.tsv"), emit: rules, optional: true
    path "versions.yml",                                        emit: versions, topic: versions

    script:
    def no_rules = rules.toString().tokenize('/').last() == 'NO_FILE'
    // junctions_by_orientation_v1: only for a panel whose block sets
    // junctions_by_orientation = true.
    def type_arg = by_orientation ? '--by-type' : ''
    // Of a junction in a mobile element of the panel's known places the reads say whether
    // the whole element was inserted; a panel without places keeps its table as it is.
    def loci_arg = receptor_loci.toString().tokenize('/').last() == 'NO_FILE' ? '' : "--receptor-loci ${receptor_loci} --panel-genes-bed ${gene_model}"
    def elements = known_places.toString().tokenize('/').last() == 'NO_FILE' ? 'cp evidence_in.tsv placed.tsv' : "mobile_elements.py --table evidence_in.tsv --bam ${bam} --known-places ${known_places} --rules ${rules} ${loci_arg} --output placed.tsv"
    if (no_rules)
        """
        set -euo pipefail
        cp evidence_in.tsv ${meta.id}.leukemia_annotated.tsv

        cat <<-END_VERSIONS > versions.yml
        "${task.process}":
            junction_evidence: not applied (panel ${meta.panel} has no evidence_rules)
        END_VERSIONS
        """
    else
        """
        set -euo pipefail

        # Scripts that the commands below import. Named here, without a mark
        # behind the name, so that a change in one of them runs this step
        # again on resume:
        #   type_breakends_by_orientation.py strand_pairs.py evidence_rules.py
        #   merge_translocations.py annotate_al_fusions.py panel_labels.py
        #   known_places.py pgx_depth_facts.py mobile_elements.py
        #   copy_number_tables.py
        ${elements}

        count_junction_molecules.py \\
            --table  placed.tsv \\
            --bam    ${bam} \\
            --reads-from ${reads} --threads ${task.cpus} \\
            --rules  ${rules} \\
            --output counted.tsv ${type_arg}

        describe_junction_evidence.py \\
            --table  counted.tsv \\
            --rules  ${rules} \\
            --output described.tsv

        # which rows are one junction, the nearest other junction, and which
        # junctions are one exchange
        junction_ids.py \\
            --table  described.tsv \\
            --rules  ${rules} \\
            --anchors ${anchors} \\
            --event-max-spread ${params.tra_event_max_spread} \\
            --output ${meta.id}.leukemia_annotated.tsv ${type_arg}

        cp ${rules} ${meta.id}.evidence_rules.tsv

        cat <<-END_VERSIONS > versions.yml
        "${task.process}":
            count_junction_molecules.py: \$(count_junction_molecules.py --version 2>&1 | awk '{print \$NF}')
            describe_junction_evidence.py: \$(describe_junction_evidence.py --version 2>&1 | awk '{print \$NF}')
            junction_ids.py: \$(junction_ids.py --version 2>&1 | awk '{print \$NF}')
        END_VERSIONS
        """

    stub:
    """
    touch ${meta.id}.leukemia_annotated.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
