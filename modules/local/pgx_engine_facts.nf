// Facts of the star-allele engine, read once per panel from the pinned image
// itself, and the regions of the reference-call run derived from them:
//
//   - the engine's version, checked against params.pharmcat_version;
//   - its positions file (every allele-defining position it knows);
//   - the dates of its allele definition tables;
//   - a BED of windows around the positions that belong to an entry of the
//     panel's pharmacogenomic entries table (pgx_reference_regions.py; the
//     padding and the lead-in windows are values of the rules table).
//
// Nothing here depends on a sample.

process PGX_ENGINE_FACTS {
    tag      "${panel}"
    label    'process_low'
    conda    params.conda_awgs_sv

    input:
    tuple val(panel), path(entries_table)
    path  rules_table

    output:
    tuple val(panel), path("engine_positions.vcf.gz"),
                      path("engine_version.txt"),
                      path("engine_definitions.tsv"),          emit: facts
    tuple val(panel), path("${panel}.pgx_reference_regions.bed"), emit: regions
    path "versions.yml",                                        emit: versions, topic: versions

    script:
    // With -profile images the step runs in an image that holds the tool (task.container); without, it starts the tool's image itself.
    def tool = task.container ? params.image_tool : "docker run --rm --user \$(id -u):\$(id -g) -v \$(pwd):/work -w /work ${params.pharmcat_image}"
    """
    set -euo pipefail

    # Scripts that the command below imports. Named here so that a change in
    # one of them runs this step again on resume (a task is run again only
    # for the scripts of bin/ that its text names):
    #   pgx_prepare_calls.py sex_table.py
    # The lines of the helper script stand at the indentation of this block.
    # The task's text loses the indentation that all of its lines share: a
    # line at the left margin would leave every other line indented, and the
    # version block below would not find its end.
    cat > engine_facts.sh <<'EOS'
    set -eu
    java -jar /pharmcat/pharmcat.jar --version > engine_version.txt
    cp /pharmcat/pharmcat_positions.vcf.bgz engine_positions.vcf.gz
    printf 'gene\\tallele_definition_date\\n' > engine_definitions.tsv
    for f in \$(unzip -Z1 /pharmcat/pharmcat.jar | grep 'definition/alleles/.*_translation.json\$'); do
        g=\$(basename "\$f" _translation.json)
        d=\$(unzip -p /pharmcat/pharmcat.jar "\$f" | grep -o '"modificationDate" *: *"[^"]*"' | head -1 | sed 's/.*: *"//; s/"\$//')
        [ -n "\$d" ] && printf '%s\\t%s\\n' "\$g" "\$d" >> engine_definitions.tsv
    done
    EOS
    ${tool} sh engine_facts.sh

    found=\$(awk '{print \$NF}' engine_version.txt | head -1)
    if [ "\$found" != "${params.pharmcat_version}" ]; then
        echo "ERROR: the image gives PharmCAT \$found, the pipeline is set to ${params.pharmcat_version}" >&2
        exit 1
    fi
    if [ "\$(wc -l < engine_definitions.tsv)" -lt 2 ]; then
        echo "ERROR: no allele definition date could be read from the image" >&2
        exit 1
    fi

    pgx_reference_regions.py \\
        --positions-vcf engine_positions.vcf.gz \\
        --entries-table ${entries_table} \\
        --rules-table   ${rules_table} \\
        --out           ${panel}.pgx_reference_regions.bed

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        pharmcat: \$found
        pharmcat_image: ${params.pharmcat_image}
        pgx_reference_regions.py: \$(pgx_reference_regions.py --version | awk '{print \$NF}')
    END_VERSIONS
    """

    stub:
    """
    touch engine_positions.vcf.gz engine_version.txt engine_definitions.tsv ${panel}.pgx_reference_regions.bed
    echo '"${task.process}": stub' > versions.yml
    """
}
