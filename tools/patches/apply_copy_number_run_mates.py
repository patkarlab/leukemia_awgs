#!/usr/bin/env python3
"""
apply_copy_number_run_mates.py

Wires the step COPY_NUMBER_RUN_MATES: for every stretch and every arm of a
sample, in how many run-mates the same region is of one parent at unchanged
copies. The step completes the tables of the fit and publishes them in
their place; no other step reads the completed tables, and no rule reads
the columns. (Laboratory, 25 and 27 Dec 2026.)

  subworkflows, workflows, conf   the step, what it publishes, what the
                                  report is handed
  tools, tests                    follow

New files (the script, the module, the test) and the rows of the asset
tables are added in the same commit.
"""

import sys

import patchlib

EDITS = {
    'conf/modules.config': [
        (
            "    withName: 'COPY_NUMBER_BINS|COPY_NUMBER_ALLELES|COPY_NUMBER_FIT|COPY_NUMBER_PLOT|COPY_NUMBER_SELECT|COPY_NUMBER_CROSSCHECK' {\n"
            '        publishDir = [ path: { "${params.outdir}/hg38/calls/copy_number/${meta.id}" },\n'
            "                       mode: 'copy', overwrite: true, pattern: '*.cn_*' ]\n"
            '    }\n'
            "    withName: 'COPY_NUMBER_CANDIDATE_BINS|COPY_NUMBER_EXCLUDED_WINDOWS' {\n",
            "    withName: 'COPY_NUMBER_BINS|COPY_NUMBER_ALLELES|COPY_NUMBER_PLOT|COPY_NUMBER_SELECT|COPY_NUMBER_RUN_MATES|COPY_NUMBER_CROSSCHECK' {\n"
            '        publishDir = [ path: { "${params.outdir}/hg38/calls/copy_number/${meta.id}" },\n'
            "                       mode: 'copy', overwrite: true, pattern: '*.cn_*' ]\n"
            '    }\n'
            '    // The stretches and the arms of every hypothesis are completed by\n'
            '    // COPY_NUMBER_RUN_MATES, which publishes them under the same names.\n'
            '    withName: COPY_NUMBER_FIT {\n'
            '        publishDir = [ path: { "${params.outdir}/hg38/calls/copy_number/${meta.id}" },\n'
            "                       mode: 'copy', overwrite: true, pattern: '*.cn_*',\n"
            "                       saveAs: { fn -> (fn.endsWith('.cn_allele_segments.tsv') || fn.endsWith('.arms.tsv')) ? null : fn } ]\n"
            '    }\n'
            "    withName: 'COPY_NUMBER_CANDIDATE_BINS|COPY_NUMBER_EXCLUDED_WINDOWS' {\n",
        ),
    ],
    'subworkflows/local/copy_number.nf': [
        (
            '//                                 the record of which it is and who chose it\n'
            '//   COPY_NUMBER_CROSSCHECK        per sample: the selected hypothesis beside\n',
            '//                                 the record of which it is and who chose it\n'
            '//   COPY_NUMBER_RUN_MATES         per sample, across the samples of the run on\n'
            '//                                 its panel: in how many run-mates each\n'
            '//                                 stretch and each arm is of one parent at\n'
            '//                                 unchanged copies (facts beside the rows;\n'
            '//                                 nothing reads them)\n'
            '//   COPY_NUMBER_CROSSCHECK        per sample: the selected hypothesis beside\n',
        ),
        (
            "include { COPY_NUMBER_SELECT           } from '../../modules/local/copy_number_select.nf'\n"
            "include { COPY_NUMBER_CROSSCHECK       } from '../../modules/local/copy_number_crosscheck.nf'\n",
            "include { COPY_NUMBER_SELECT           } from '../../modules/local/copy_number_select.nf'\n"
            "include { COPY_NUMBER_RUN_MATES        } from '../../modules/local/copy_number_run_mates.nf'\n"
            "include { COPY_NUMBER_CROSSCHECK       } from '../../modules/local/copy_number_crosscheck.nf'\n",
        ),
        (
            '\n'
            '    // The selected hypothesis beside R ichorCNA. Joined by sample id; a\n',
            '\n'
            '    // The run-mates beside the regions of one parent: the stretches and the\n'
            '    // arms of every hypothesis, completed and published by this step. The\n'
            '    // run-mates are handed in sorted by sample, so that the same run gives\n'
            '    // the same input whatever order their tables arrived in.\n'
            '    no_file = file("${projectDir}/assets/NO_FILE", checkIfExists: true)\n'
            '    panel_segments = COPY_NUMBER_SELECT.out.tables\n'
            '        .map { meta, segments, _arms -> tuple(meta.panel, meta.id, segments) }\n'
            '        .groupTuple(by: 0)\n'
            '    COPY_NUMBER_RUN_MATES(\n'
            '        COPY_NUMBER_FIT.out.allele_segments\n'
            '            .join(COPY_NUMBER_FIT.out.hypotheses, by: 0)\n'
            '            .map { meta, stretches, files ->\n'
            "                def arms = (files instanceof List ? files : [files]).findAll { f -> f.name.endsWith('.arms.tsv') }\n"
            '                tuple(meta.panel, meta, [stretches] + arms.sort { f -> f.name }) }\n'
            '            .combine(panel_segments, by: 0)\n'
            '            .map { _panel, meta, tables, ids, segments ->\n'
            '                def mates = [ids, segments].transpose()\n'
            '                    .findAll { pair -> pair[0] != meta.id }\n'
            '                    .sort    { pair -> pair[0] }\n'
            '                    .collect { pair -> pair[1] }\n'
            '                tuple(meta, tables, mates ?: [no_file]) },\n'
            '        rules\n'
            '    )\n'
            '\n'
            '    // The selected hypothesis beside R ichorCNA. Joined by sample id; a\n',
        ),
        (
            "    // placeholder, and its table says 'not assessed'.\n"
            '    no_file = file("${projectDir}/assets/NO_FILE", checkIfExists: true)\n'
            '    COPY_NUMBER_CROSSCHECK(\n',
            "    // placeholder, and its table says 'not assessed'.\n"
            '    COPY_NUMBER_CROSSCHECK(\n',
        ),
        (
            '    allele_segments = COPY_NUMBER_FIT.out.allele_segments        // meta, the stretches of one minor share inside each arm\n',
            '    allele_segments = COPY_NUMBER_RUN_MATES.out.allele_segments  // meta, the stretches of one minor share inside each arm, as published\n'
            '    arms            = COPY_NUMBER_RUN_MATES.out.arms             // meta, the arms of every hypothesis, as published\n',
        ),
    ],
    'tests/test_copy_state.py': [
        (
            'check("in the copy number section the selection is read by the comparison beside the other caller and by no "\n'
            '      "step of the fit",\n'
            '      fit_sub.count("COPY_NUMBER_SELECT.out.") == 6 and\n',
            'check("in the copy number section the selection is read by the comparison beside the other caller, by the step that "\n'
            '      "writes the facts on run-mates, and by no step of the fit",\n'
            '      fit_sub.count("COPY_NUMBER_SELECT.out.") == 7 and\n'
            '      fit_sub.count("panel_segments = COPY_NUMBER_SELECT.out.tables") == 1 and\n'
            '      fit_sub.count("panel_segments") == 2 and\n',
        ),
    ],
    'tools/make_report_example.py': [
        (
            '        cwd=work, env=env)\n'
            '    return len(read_cn(out / f"{CASE}.cn_hypotheses.tsv"))\n',
            '        cwd=work, env=env)\n'
            '    # The columns on the run-mates, by the step of the pipeline. The two\n'
            "    # made-up run-mates are written from the case's own segments: one reads\n"
            '    # as the case does, in the other nothing is of one parent.\n'
            '    mates = work / "reads" / "run_mates"\n'
            '    mates.mkdir(parents=True)\n'
            '    text = (out / f"{CASE}.cn_selected.segments.tsv").read_text()\n'
            '    (mates / "mate_one.segments.tsv").write_text(text)\n'
            '    (mates / "mate_two.segments.tsv").write_text(re.sub(r"\\tone parent[^\\t\\n]*", "\\tbalanced", text))\n'
            '    completed = mates / "completed"\n'
            '    tables = [f"{CASE}.cn_allele_segments.tsv"] + sorted(p.name for p in out.glob(f"{CASE}.cn_h*.arms.tsv"))\n'
            '    run([python, str(REPO / "bin" / "copy_number_run_mates.py"),\n'
            '         "--rules", str(assets / "copy_number_rules.tsv"), "--table"] + [str(rel / t) for t in tables]\n'
            '        + ["--run-mate"] + [str((mates / f"mate_{n}.segments.tsv").relative_to(work)) for n in ("one", "two")]\n'
            '        + ["--out-dir", str(completed.relative_to(work))], cwd=work, env=env)\n'
            '    for table in tables:\n'
            '        shutil.copyfile(completed / table, out / table)\n'
            '    return len(read_cn(out / f"{CASE}.cn_hypotheses.tsv"))\n',
        ),
    ],
    'workflows/al_awgs.nf': [
        (
            "            cn_hypothesis_arms      : cn_files.map { meta, files -> tuple(meta, filesEnding(files, '.arms.tsv')) },\n",
            '            cn_hypothesis_arms      : cn_ran ? COPY_NUMBER.out.arms               : Channel.empty(),\n',
        ),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'copy_number_run_mates_v1', '.copynumberrunmates.bak', EDITS))
