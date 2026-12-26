// The files ANNOVAR reads are part of its pin: its scripts and the tables
// of the protocol. They are staged into one folder, which then holds
// exactly them, and the folder is compared with the checksum table
// (bin/check_resource_files.py): every listed file with its size and
// checksum, and no file that the table does not list. Run once for a run,
// before the first ANNOVAR task; the tables are tens of gigabytes, so the
// check is not repeated for every sample.

process CHECK_ANNOVAR_FILES {
    label    'process_low'
    conda    params.conda_awgs_sv

    input:
    path scripts, stageAs: 'annovar/*'
    path tables,  stageAs: 'annovar/humandb/*'
    path files_table

    output:
    path "annovar_files.checked.txt", emit: checked
    path "versions.yml",              emit: versions, topic: versions

    script:
    """
    set -euo pipefail

    check_resource_files.py --folder annovar --table ${files_table} > annovar_files.checked.txt
    cat annovar_files.checked.txt

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        check_resource_files.py: \$(check_resource_files.py --version | awk '{print \$NF}')
        annovar_files: \$(cat annovar_files.checked.txt)
    END_VERSIONS
    """

    stub:
    """
    echo "stub" > annovar_files.checked.txt
    echo '"${task.process}": stub' > versions.yml
    """
}
