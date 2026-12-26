// ANNOVAR on the records of the small-variant path, with the command and
// the tables of the targeted pipeline (bin/run_annovar_tables.py). Which
// tables are used is params.annovar_protocol; every file ANNOVAR will read
// is looked for before it starts, and a missing one is named.
//
// The scripts and tables are staged into one folder, so ANNOVAR can read
// nothing but the files that CHECK_ANNOVAR_FILES compared with their
// checksums; `checked` is that step's result.
//
// ANNOVAR's answers are written keyed by the record of the call file
// (chromosome, position, reference, alternate), since ANNOVAR writes
// insertions and deletions in a form of its own.

process ANNOVAR_SMALL_VARIANTS {
    tag      "${meta.id}"
    label    'process_medium'
    conda    params.conda_awgs_sv

    input:
    tuple val(meta), path(vcf), path(tbi)
    path  scripts, stageAs: 'annovar/*'
    path  tables,  stageAs: 'annovar/humandb/*'
    path  checked

    output:
    tuple val(meta), path("${meta.id}.annovar.tsv"),        emit: table
    tuple val(meta), path("${meta.id}.annovar_tables.tsv"), emit: tables
    path "versions.yml",                                    emit: versions, topic: versions

    script:
    """
    set -euo pipefail

    run_annovar_tables.py \\
        --vcf         ${vcf} \\
        --annovar-dir annovar \\
        --db          annovar/humandb \\
        --build       ${params.annovar_build} \\
        --protocol    '${params.annovar_protocol}' \\
        --out-prefix  annovar_run/${meta.id} \\
        --out-table   ${meta.id}.annovar.tsv \\
        --out-tables  ${meta.id}.annovar_tables.tsv

    # ANNOVAR's own files are large copies of what the keyed table holds
    rm -rf annovar_run

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        run_annovar_tables.py: \$(run_annovar_tables.py --version | awk '{print \$NF}')
        annovar: \$( { perl annovar/table_annovar.pl 2>&1 || true; } | grep -m1 'Version:' | sed -e 's/.*Date: //' -e 's/ .*//')
        annovar_protocol: "${params.annovar_protocol}"
    END_VERSIONS
    """

    stub:
    """
    touch ${meta.id}.annovar.tsv ${meta.id}.annovar_tables.tsv
    echo '"${task.process}": stub' > versions.yml
    """
}
