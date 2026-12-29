process SAVANA {
    tag      "${meta.id}"
    label    'process_high'

    // Fourth structural-variant caller, ported from mm-awgs-nextflow.
    // Tumour-only (`savana to`), ONT model, its own conda environment.
    //
    // The VCF used downstream is the unfiltered classified.vcf. SAVANA's
    // somatic model labels low-support junctions PREDICTED_NOISE, among
    // them junctions confirmed by FISH in the myeloma validation, so its
    // class is carried as an annotation (filter_savana) and filters
    // nothing. classified.somatic.vcf is published for comparison only.

    input:
    tuple val(meta), path(bam), path(bai)

    output:
    tuple val(meta), path("${meta.id}.savana.vcf"),          emit: vcf
    tuple val(meta), path("${meta.id}.savana.somatic.vcf"),  emit: somatic_vcf
    path "versions.yml",                                       emit: versions, topic: versions

    script:
    def snp_arg = params.savana_snp_resource ? "-vg ${params.savana_snp_resource}" : ''
    """
    set -euo pipefail
    mkdir -p savana_out

    savana to \\
        --tumour ${bam} \\
        --ref ${params.t2t_fasta} \\
        --outdir savana_out \\
        --sample ${meta.id} \\
        --ont \\
        --threads ${task.cpus} \\
        --min_support ${params.savana_min_support} \\
        --overwrite \\
        ${snp_arg}

    # Normalize both outputs to predictable names. SAVANA prefixes with the
    # --sample value, which is meta.id here, but the suffix has varied between
    # versions so each candidate is tried rather than assumed.
    for pair in \\
        "${meta.id}.savana.vcf:savana_out/${meta.id}.classified.vcf" \\
        "${meta.id}.savana.somatic.vcf:savana_out/${meta.id}.classified.somatic.vcf"
    do
        dest="\${pair%%:*}"
        src="\${pair#*:}"
        if [ -s "\$src" ]; then
            cp "\$src" "\$dest"
        else
            # Fall back to a glob in case the sample prefix differs.
            alt=\$(find savana_out -maxdepth 1 -name "*\$(basename "\$src" | sed 's/^[^.]*//')" | head -1)
            if [ -n "\$alt" ] && [ -s "\$alt" ]; then
                cp "\$alt" "\$dest"
            else
                echo "ERROR: SAVANA produced no \$(basename "\$src") for ${meta.id}" >&2
                ls -lR savana_out/ >&2 || true
                exit 1
            fi
        fi
    done

    n_all=\$(grep -vc '^#' ${meta.id}.savana.vcf || true)
    n_som=\$(grep -vc '^#' ${meta.id}.savana.somatic.vcf || true)
    echo "SAVANA ${meta.id}: \$n_all classified calls, \$n_som passing the somatic model"

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        savana: \$(savana --version 2>&1 | grep -o '[0-9]\\+\\.[0-9]\\+\\.[0-9]\\+' | head -1)
    END_VERSIONS
    """

    stub:
    """
    mkdir -p savana_out
    touch ${meta.id}.savana.vcf ${meta.id}.savana.somatic.vcf
    echo '"${task.process}": stub' > versions.yml
    """
}
