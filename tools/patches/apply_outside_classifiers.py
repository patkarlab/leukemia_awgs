#!/usr/bin/env python3
"""
The multiome add-on runs the tool's outside classifiers for a panel whose
block says so: AMLmapR, ALLCatchR2 and MD-ALL, in a pinned R environment.
Their answers are one table of the case and of the Methylation tab, with
ClinAML and BALL6 as left out and why.
"""

import sys

import patchlib

EDITS = {
    'bin/check_pinned_clone.py': [
        (
            '  added    a file that is not part of the commit, with its checksum and size\n'
            '\n',
            '  added    a file that is not part of the commit, with its checksum and size\n'
            '  r_version, r_package   rows of check_r_packages.py; passed over here\n'
            '\n',
        ),
        (
            '__version__ = "0.1.0"\n',
            '__version__ = "0.2.0"\n',
        ),
        (
            '    if any(r["kind"] not in ("commit", "added") for r in out):\n'
            '        raise SystemExit(f"check_pinned_clone: {path}: kind must be commit or added")\n',
            '    if any(r["kind"] not in ("commit", "added", "r_version", "r_package") for r in out):\n'
            '        raise SystemExit(f"check_pinned_clone: {path}: kind must be commit or added, or a kind of check_r_packages.py")\n',
        ),
    ],
    'conf/modules.config': [
        (
            "                       mode: 'copy', overwrite: true, pattern: '*.{sparsh_multiome.status.tsv,sparsh_multiome}' ]\n",
            "                       mode: 'copy', overwrite: true, pattern: '*.{sparsh_multiome.status.tsv,outside_classifiers.tsv,sparsh_multiome}' ]\n",
        ),
    ],
    'conf/panels.config': [
        (
            '            case_report = true\n'
            '\n',
            '            case_report = true\n'
            "            // The multiome add-on runs the tool's outside classifiers too\n"
            '            // (params.sparsh_multiome_outside switches them off). A panel\n'
            '            // without this key gets the add-on without them.\n'
            '            multiome_outside_classifiers = true\n'
            '\n',
        ),
    ],
    'modules/local/sparsh_multiome.nf': [
        (
            '//\n'
            '// Research use: the result is published beside the other results and feeds\n',
            '//\n'
            '// The outside classifiers (AMLmapR, ALLCatchR2, MD-ALL): programs of other\n'
            '// groups that the tool runs on the expression it predicts from methylation,\n'
            '// by its own option --run_r_classifiers. They run for a panel whose block\n'
            '// says multiome_outside_classifiers, while params.sparsh_multiome_outside is\n'
            '// on. The tool lists their answers as informational and takes none into its\n'
            '// own call. One table of the case holds them (bin/outside_classifiers.py),\n'
            '// with a row for each classifier that is left out and why.\n'
            '//\n'
            '// Research use: the result is published beside the other results and feeds\n',
        ),
        (
            '    path  log_masks\n'
            '\n',
            '    path  log_masks\n'
            '    path  outside_table\n'
            '\n',
        ),
        (
            '    tuple val(meta), path("${meta.id}.sparsh_multiome"),            emit: results\n'
            '    path "versions.yml",                                            emit: versions, topic: versions\n',
            '    tuple val(meta), path("${meta.id}.sparsh_multiome"),            emit: results\n'
            '    tuple val(meta), path("${meta.id}.outside_classifiers.tsv"),    emit: outside, optional: true\n'
            '    path "versions.yml",                                            emit: versions, topic: versions\n',
        ),
        (
            '    def shared_reference = "${params.sparsh_resources}/${params.sparsh_reference}"\n'
            '    def places           = [params.sparsh_multiome_dir, params.sparsh_multiome_weights, params.sparsh_multiome_modkit,\n'
            '                            params.conda_sparsh_multiome, params.conda_awgs_sv, params.hg38_fasta, shared_reference]\n',
            '    def shared_reference = "${params.sparsh_resources}/${params.sparsh_reference}"\n'
            "    // The outside classifiers: the tool's own option, for a panel that asks\n"
            '    // for them. ClinAML is told of a model folder that does not exist, so\n'
            '    // that it is not run whatever a user of the server has installed; BALL6\n'
            '    // needs an option of its own, which is not given.\n'
            '    def outside      = params.sparsh_multiome_outside && params.panels[meta.panel]?.multiome_outside_classifiers\n'
            "    def outside_arg  = outside ? '--run_r_classifiers --clinaml_model_dir clinaml_is_left_out' : ''\n"
            "    def outside_word = outside ? 'run by --run_r_classifiers' : 'not run'\n"
            '    def places           = [params.sparsh_multiome_dir, params.sparsh_multiome_weights, params.sparsh_multiome_modkit,\n'
            '                            params.conda_sparsh_multiome, params.conda_awgs_sv, params.hg38_fasta, shared_reference,\n'
            '                            outside ? file(params.sparsh_multiome_rscript).parent.parent : null].findAll()\n',
        ),
        (
            '\n'
            '    summary_args=()\n',
            '\n'
            '    # The R environment of the outside classifiers is the pinned one, and\n'
            "    # nothing of a user's own R is read.\n"
            '    outside_note=""\n'
            '    if [ "${outside ? \'yes\' : \'no\'}" = yes ]; then\n'
            '        r_state=\\$(check_r_packages.py --rscript ${params.sparsh_multiome_rscript} --pin ${pin_table})\n'
            '        echo "outside classifiers: \\$r_state" >&2\n'
            '        export SPARSH_RSCRIPT_BIN=${params.sparsh_multiome_rscript}\n'
            '        export R_LIBS_USER=/nonexistent R_PROFILE_USER=/nonexistent R_ENVIRON_USER=/nonexistent\n'
            '    fi\n'
            '\n'
            '    summary_args=()\n',
        ),
        (
            '            ${copy_number_arg} \\\\\n',
            '            ${copy_number_arg} ${outside_arg} \\\\\n',
        ),
        (
            '                      --fact "reference of the tool\'s positions=qc.genome_build")\n'
            "        # which row of the status table the tool's page belongs to, for the report of the case;\n",
            '                      --fact "reference of the tool\'s positions=qc.genome_build")\n'
            '        # what the outside classifiers said, one row per result; which were left out, with the reason\n'
            '        if [ "${outside ? \'yes\' : \'no\'}" = yes ]; then\n'
            '            outside_note="; \\$(outside_classifiers.py --case ${meta.id} --folder ${meta.id}.sparsh_multiome \\\\\n'
            '                --summary "\\$summary" --table ${outside_table} --use-note "${params.addon_use_note}" \\\\\n'
            '                --out ${meta.id}.outside_classifiers.tsv)"\n'
            '            check_table_cells.py --table ${meta.id}.outside_classifiers.tsv\n'
            '        fi\n'
            "        # which row of the status table the tool's page belongs to, for the report of the case;\n",
        ),
        (
            '        --tool-options    "${copy_number_note}; \\$predictions_note; \\$reads_note; \\$stated_note; \\$paths_note" \\\\\n',
            '        --tool-options    "${copy_number_note}; \\$predictions_note; \\$reads_note; \\$stated_note\\$outside_note; \\$paths_note" \\\\\n',
        ),
        (
            '        sparsh_multiome methylation extraction: \\$reads_word\n'
            "        modified_base_gate.py: \\$(modified_base_gate.py --version | awk '{print \\$NF}')\n",
            '        sparsh_multiome methylation extraction: \\$reads_word\n'
            '        sparsh_multiome outside classifiers: ${outside_word}\n'
            "        outside_classifiers.py: \\$(outside_classifiers.py --version | awk '{print \\$NF}')\n"
            "        check_r_packages.py: \\$(check_r_packages.py --version | awk '{print \\$NF}')\n"
            "        modified_base_gate.py: \\$(modified_base_gate.py --version | awk '{print \\$NF}')\n",
        ),
        (
            '    touch ${meta.id}.sparsh_multiome.status.tsv\n',
            '    touch ${meta.id}.sparsh_multiome.status.tsv ${meta.id}.outside_classifiers.tsv\n',
        ),
    ],
    'nextflow.config': [
        (
            '    sparsh_multiome_predictions = true\n'
            '    // One alignment per sample when both add-ons run: the multiome step\n',
            '    sparsh_multiome_predictions = true\n'
            '    // The outside classifiers the tool can run on the expression it predicts\n'
            '    // (its option --run_r_classifiers): AMLmapR, ALLCatchR2 and MD-ALL, for\n'
            '    // a panel whose block says multiome_outside_classifiers. They run in an\n'
            '    // R environment of their own, whose R and packages are pinned in the\n'
            "    // table of the tool's pin. ClinAML and BALL6 are left out; the table\n"
            '    // below holds the reason, and the report of the case prints it.\n'
            '    sparsh_multiome_outside   = true\n'
            "    sparsh_multiome_rscript   = '/goast/leukemia_awgs_refs/envs/multiome_classifiers_r/bin/Rscript'\n"
            '    sparsh_multiome_outside_table = "${projectDir}/assets/multiome_outside_classifiers.tsv"\n'
            '    // One alignment per sample when both add-ons run: the multiome step\n',
        ),
    ],
    'subworkflows/local/utils.nf': [
        (
            "                    'support_from_merged_records', 'case_report',\n",
            "                    'support_from_merged_records', 'case_report', 'multiome_outside_classifiers',\n",
        ),
    ],
    'tests/test_methylation_addon.py': [
        (
            '      \'--tool-options    "${copy_number_note}; \\\\$predictions_note; \\\\$reads_note; \\\\$stated_note; \\\\$paths_note"\' in module\n',
            '      \'--tool-options    "${copy_number_note}; \\\\$predictions_note; \\\\$reads_note; \\\\$stated_note\\\\$outside_note; \\\\$paths_note"\' in module\n',
        ),
        (
            '                 and t["id"] not in ("methylation_classifiers", "sparsh_class")) == sorted(written),\n',
            '                 and t["id"] not in ("methylation_classifiers", "sparsh_class", "outside_classifiers")) == sorted(written),\n',
        ),
    ],
    'tests/test_report_inputs.py': [
        (
            '    panels = (REPO / "conf" / "panels.config").read_text()\n'
            '    seen = set()\n',
            '    panels = (REPO / "conf" / "panels.config").read_text()\n'
            '    # by the workflow or by a step itself\n'
            '    readers = flow + "\\n".join(p.read_text() for p in sorted((REPO / "modules" / "local").glob("*.nf")))\n'
            '    seen = set()\n',
        ),
        (
            '                check(f"19 parameter {name} is read by the workflow",\n'
            '                      re.search(rf"\\bparams\\.{name}\\b", flow) is not None)\n',
            '                check(f"19 parameter {name} is read by the workflow or a step",\n'
            '                      re.search(rf"\\bparams\\.{name}\\b", readers) is not None)\n',
        ),
        (
            '                check(f"19 panel key {name} is read by the workflow",\n'
            '                      re.search(rf"\\]\\??\\.{name}\\b", flow) is not None)\n',
            '                check(f"19 panel key {name} is read by the workflow or a step",\n'
            '                      re.search(rf"\\]\\??\\.{name}\\b", readers) is not None)\n',
        ),
    ],
    'tools/make_report_example.py': [
        (
            '\n'
            'def status_options(module):\n',
            '\n'
            'OUTSIDE_ANSWERS = {\n'
            '    "AMLmapR_predictions.tsv": {"MADEUP_CLUSTER_1": "-0.41", "MADEUP_CLUSTER_2": "0.12345",\n'
            '                                "prediction": "MADEUP_CLUSTER_2", "pass_cutoff": "FALSE", "sample_id": CASE},\n'
            '    "ALLCatchR2_lineage.tsv": {"sample": CASE, "B-ALL": "0.8123456", "T-ALL": "0.1876544", "prediction": "B-ALL"},\n'
            '    "ALLCatchR2_BALL_subtypes.tsv": {"sample": CASE, "Score": "0.71", "Prediction": "MADEUP_SUBTYPE_1",\n'
            '                                     "Confidence": "made-up confidence", "Immuno": "made-up stage"},\n'
            '    "ALLCatchR2_TALL_subtypes.tsv": {"sample": CASE, "T-ALL main-cluster high-confidence": "",\n'
            '                                     "T-ALL main-cluster candidate": ""}}\n'
            '\n'
            '\n'
            'def status_options(module):\n',
        ),
        (
            '                 for cell, lineage, share, low, high in POPULATIONS])\n'
            '    shutil.rmtree(scratch)\n',
            '                 for cell, lineage, share, low, high in POPULATIONS])\n'
            '    # The outside classifiers of the multiome tool: made-up answers in the\n'
            "    # files and columns the classifiers write, read by the pipeline's script.\n"
            '    answers = multiome.parent / "classifiers"\n'
            '    answers.mkdir()\n'
            '    for name, row in OUTSIDE_ANSWERS.items():\n'
            '        write_table(answers / name, list(row), [row])\n'
            '    (answers / "r_classifiers_status.json").write_text(json.dumps(\n'
            '        {"AMLmapR": "completed", "ALLCatchR2": "completed", "MD_ALL": "not run: made-up reason"}) + "\\n")\n'
            '    shown = scratch / "summary.json"\n'
            '    shown.write_text(json.dumps({"r_classifier_calls": {"ALLCatchR2_Lineage": "made up", "ALLCatchR2_BALL": "made up"}}))\n'
            '    run([python, str(REPO / "bin" / "outside_classifiers.py"), "--case", CASE, "--folder", str(multiome.parent),\n'
            '         "--summary", str(shown), "--table", str(REPO / "assets" / "multiome_outside_classifiers.tsv"),\n'
            '         "--use-note", note.group(1), "--out",\n'
            '         str(out / "sparsh_multiome" / CASE / f"{CASE}.outside_classifiers.tsv")],\n'
            '        env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))\n'
            '    shutil.rmtree(answers)\n'
            '    shutil.rmtree(scratch)\n',
        ),
        (
            'their classes, families, lineages and markers stand for nothing. The status\n',
            'their classes, families, lineages and markers stand for nothing. So are\n'
            'the answers of the outside classifiers: no program was run. The status\n',
        ),
    ],
    'workflows/al_awgs.nf': [
        (
            '            file(params.addon_log_masks,               checkIfExists: true)\n',
            '            file(params.addon_log_masks,               checkIfExists: true),\n'
            '            file(params.sparsh_multiome_outside_table, checkIfExists: true)\n',
        ),
        (
            "            methylation_populations : multiome_files.map { meta, files -> tuple(meta, filesEnding(files, '.populations.tsv')) },\n"
            '            sparsh_status           : params.sparsh ? SPARSH.out.status : Channel.empty(),\n',
            "            methylation_populations : multiome_files.map { meta, files -> tuple(meta, filesEnding(files, '.populations.tsv')) },\n"
            '            outside_classifiers     : params.sparsh_multiome ? SPARSH_MULTIOME.out.outside : Channel.empty(),\n'
            '            sparsh_status           : params.sparsh ? SPARSH.out.status : Channel.empty(),\n',
        ),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'outside_classifiers_v1', '.outsideclassifiers.bak', EDITS))
