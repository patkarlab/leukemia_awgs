#!/usr/bin/env python3
"""
apply_retire_one_caller_path.py

The path of one caller stops for a panel whose block says case_report
(laboratory, 24 and 27 Dec 2026). VEP_ANNOTATE_CLAIR3 and FILTER_AL_REPORT
do not run for its samples, IGV_SNAPSHOTS draws no page of the variants for
them, and they are not in the bundle and the dashboard that are collected
from the results folder. For every other panel nothing changes.

  subworkflows, workflows    the samples each step gets
  modules, bin               the bundle holds the samples it is told of when
                             the results folder holds others too; the
                             comparison of two runs reads the table of all
                             callers as well
  bin/report_inputs.py,      a kind of file may be expected only of a panel
  bin/report_builder         that does not name a key
  tests                      follow

The rows of the report's asset tables are changed in the same commit.
"""

import sys

import patchlib

EDITS = {
    'bin/build_report_bundle.sh': [
        (
            "      | sed -E 's/(\\.somatic_candidates)?(\\.withAD)?\\.v6_clinical\\.tsv$//' | sort -u\n"
            '  )\n',
            "      | sed -E 's/(\\.somatic_candidates)?(\\.withAD)?\\.v6_clinical\\.tsv$//' | sort -u\n"
            '  )\n'
            'fi\n'
            '# Only the samples of PANEL_TABLE, when the pipeline asks for that: a results\n'
            '# folder may hold samples of a panel that has the report of a case, which are\n'
            '# not part of this bundle. By hand, without the variable, every sample.\n'
            'if [[ -n "${BUNDLE_ONLY_PANEL_TABLE:-}" && -f "${PANEL_TABLE:-}" && ${#SAMPLES[@]} -gt 0 ]]; then\n'
            '  mapfile -t SAMPLES < <(\n'
            '    printf \'%s\\n\' "${SAMPLES[@]}" | grep -Fx -f <(awk -F\'\\t\' \'NR > 1 { print $1 }\' "$PANEL_TABLE") || true\n'
            '  )\n',
        ),
    ],
    'bin/compare_hg38_outputs.sh': [
        (
            '#   variant tables         is listed\n',
            '#   variant tables         is listed; the tables of one caller, which only a\n'
            '#                          panel without the report of a case has\n'
            '#   clinical table of all  the same for the table of all callers (Filter PASS\n'
            '#   callers                and the rows the pipeline adds) of a panel with the\n'
            '#                          report of a case, and the rows under each Filter\n',
        ),
        (
            '\n'
            'CTO="hg38/calls/clairs_to/$SAMPLE"\n',
            '\n'
            'ALL="hg38/calls/small_variants/$SAMPLE/$SAMPLE.small_variants"\n'
            'if [ -e "$OLD/$ALL.pass.tsv" ] || [ -e "$NEW/$ALL.pass.tsv" ]; then\n'
            '    banner "Clinical table of all callers (rows)"\n'
            '    cmp_table "clinical variants, all callers" "$OLD/$ALL.pass.tsv" "$NEW/$ALL.pass.tsv" \\\n'
            '        --key "Chr,Start,End,Ref,Alt" --show "Chr,Start,Ref,Alt,Gene,Consequence,Filter,VAF_pct"\n'
            '    cmp_table "rows under each Filter value" "$OLD/$ALL.filter_counts.tsv" "$NEW/$ALL.filter_counts.tsv" \\\n'
            '        --key "Filter"\n'
            'fi\n'
            '\n'
            'CTO="hg38/calls/clairs_to/$SAMPLE"\n',
        ),
    ],
    'bin/report_builder/build_report.py': [
        (
            'RUN_STATE_TEXTS = ("not_run_because", "condition_off", "condition_on", "condition_panel")\n'
            '\n',
            'RUN_STATE_TEXTS = ("not_run_because", "condition_off", "condition_on", "condition_panel")\n'
            '# Needed only where a step waits for a key the panel block does not name.\n'
            'NOT_PANEL_TEXT = "condition_not_panel"\n'
            '\n',
        ),
        (
            '                if not holds:\n'
            '                    unmet.append(wording["condition_panel"].replace("{name}", name))\n',
            '                if holds != wanted:\n'
            '                    unmet.append(wording["condition_panel" if wanted else NOT_PANEL_TEXT]\n'
            '                                 .replace("{name}", name))\n',
        ),
        (
            '        for name in RUN_STATE_TEXTS + ("not_in_table",):\n',
            '        waits_for_none = any(what == "panel" and not wanted for row in cfg.inputs.values()\n'
            '                             for what, _name, wanted in row.get("conditions") or [])\n'
            '        for name in RUN_STATE_TEXTS + ("not_in_table",) \\\n'
            '                + ((NOT_PANEL_TEXT,) if waits_for_none else ()):\n',
        ),
    ],
    'bin/report_inputs.py': [
        (
            '          parameter (it is on), "not" and a parameter (it is off), or\n'
            '          "panel" and a key of the panel block (the panel names it).\n',
            '          parameter (it is on), "not" and a parameter (it is off),\n'
            '          "panel" and a key of the panel block (the panel names it), or\n'
            '          "not panel" and such a key (the panel does not name it).\n',
        ),
        (
            '__version__ = "0.2.0"\n',
            '__version__ = "0.3.0"\n',
        ),
        (
            '            conditions.append(("panel", words[1], True))\n'
            '        else:\n',
            '            conditions.append(("panel", words[1], True))\n'
            '        elif len(words) == 3 and words[:2] == ["not", "panel"] and _is_name(words[2]):\n'
            '            conditions.append(("panel", words[2], False))\n'
            '        else:\n',
        ),
        (
            '            if not panel.get(name):\n'
            '                words.append("panel %s" % name)\n',
            '            if bool(panel.get(name)) != wanted:\n'
            '                words.append(("panel %s" if wanted else "not panel %s") % name)\n',
        ),
    ],
    'modules/local/report_bundle.nf': [
        (
            '    export PANEL_BED_DIR="\\$PWD/panel_beds"\n'
            '\n',
            '    export PANEL_BED_DIR="\\$PWD/panel_beds"\n'
            '    # The samples of this bundle are the rows of that table: a sample that\n'
            '    # has the report of a case may lie in the same results folder.\n'
            '    export BUNDLE_ONLY_PANEL_TABLE=1\n'
            '\n',
        ),
    ],
    'subworkflows/local/hg38_track.nf': [
        (
            '        CLAIR3_PHASED(with_bed)\n'
            '        if (!params.skip_vep_annotate) {\n'
            '            VEP_ANNOTATE_CLAIR3(CLAIR3_PHASED.out.merge_output)\n',
            '        CLAIR3_PHASED(with_bed)\n'
            '        // The Clair3-only path: the calls of one caller, annotated and\n'
            '        // filtered. It serves the dashboard of the panels without a report\n'
            '        // of the case. A panel whose block says case_report has the table of\n'
            '        // all callers in its place, and these two steps do not run for it.\n'
            '        if (!params.skip_vep_annotate) {\n'
            '            VEP_ANNOTATE_CLAIR3(\n'
            '                CLAIR3_PHASED.out.merge_output\n'
            '                    .filter { meta, _vcf, _tbi -> !params.panels[meta.panel]?.case_report }\n'
            '            )\n',
        ),
    ],
    'tests/test_bundle_panels.py': [
        (
            '                               "CASE_2\\tB\\tB_t2t.bed\\tB_hg38.bed\\n")\n'
            '    p, bundle = run(st, results, tmp, "absent",\n',
            '                               "CASE_2\\tB\\tB_t2t.bed\\tB_hg38.bed\\n")\n'
            '    p, bundle = run(st, results, tmp, "only", {"PANEL_TABLE": str(partial), "PANEL_BED_DIR": str(beds),\n'
            '                                               "BUNDLE_ONLY_PANEL_TABLE": "1"})\n'
            '    named = [line.split("\\t")[0] for line in partial.read_text().splitlines()[1:]]\n'
            '    check("a results folder that also holds a sample of a panel with a report of its own: asked for the samples of "\n'
            '          "the table alone, the bundle holds those and does not stop",\n'
            '          p.returncode == 0 and sorted(d.name for d in bundle.iterdir() if d.is_dir() and d.name in SAMPLES)\n'
            '          == sorted(named) and 0 < len(named) < len(SAMPLES), (p.stdout + p.stderr)[-300:])\n'
            '\n'
            '    p, bundle = run(st, results, tmp, "absent",\n',
        ),
    ],
    'tests/test_report_inputs.py': [
        (
            '    check("8 always has nothing unmet", ri.unmet([], {}, {}) == [])\n'
            '\n',
            '    check("8 always has nothing unmet", ri.unmet([], {}, {}) == [])\n'
            '    without = ri.parse_expected("not panel page_rules and pages")\n'
            '    check("8 a key the panel must not name: read, and unmet where the panel names it",\n'
            '          without == [("panel", "page_rules", False), ("parameter", "pages", True)]\n'
            '          and ri.unmet(without, {"pages": True}, {}) == []\n'
            '          and ri.unmet(without, {"pages": True}, {"page_rules": "rules.tsv"}) == ["not panel page_rules"],\n'
            '          str(without))\n'
            '    ruled = {row["kind"]: row["expected"] for row in ri.load(REPO / "assets" / "report_inputs.tsv")}\n'
            '    old_path = [kind for kind, cell in ruled.items() if "not panel case_report" in cell]\n'
            '    check("8 the kinds of the path of one caller and of its dashboard are expected only of a panel "\n'
            '          "without the report of a case",\n'
            '          sorted(old_path) == ["clair3_only_annotated", "clair3_only_filtered", "dashboard_archive",\n'
            '                               "igv_duplication_single_page", "igv_variant_pages"], str(old_path))\n'
            '\n',
        ),
    ],
    'workflows/al_awgs.nf': [
        (
            "                names.add(words[0] == 'panel' ? ('panel:' + words[1]) : ('parameter:' + words.last()))\n",
            "                names.add((words.contains('panel') ? 'panel:' : 'parameter:') + words.last())\n",
        ),
        (
            '        //   clinical table     nothing ([]); the step says it skips the\n'
            '        //                      small-variant page\n',
            '        //   clinical table     the table of one caller, which only a\n'
            '        //                      sample without the report of a case has;\n'
            '        //                      nothing ([]) for any other: the step says it\n'
            '        //                      skips the small-variant page, and the pages\n'
            '        //                      of the variants are those of IGV_VARIANT_PAGES\n',
        ),
        (
            '    //    succeeded because by then it had.\n'
            '    ch_igv_ready = (params.skip_igv || params.skip_t2t_track || params.skip_hg38_track)\n',
            '    //    succeeded because by then it had.\n'
            '    //\n'
            '    //    The bundle and the dashboard made from it serve the panels without\n'
            '    //    a report of the case. A sample whose panel block says case_report\n'
            '    //    is in neither: its report takes its files through channels (4b). A\n'
            '    //    run of such samples alone does not start these steps.\n'
            '    ch_igv_ready = (params.skip_igv || params.skip_t2t_track || params.skip_hg38_track)\n',
        ),
        (
            '        ch_sample_panels = PREPARE_INPUT.out.minknow_bams\n',
            '        ch_dashboard_samples = PREPARE_INPUT.out.minknow_bams\n'
            '            .filter { meta, _inp -> !params.panels[meta.panel]?.case_report }\n'
            '        ch_sample_panels = ch_dashboard_samples\n',
        ),
        (
            '        ch_panel_beds = PREPARE_INPUT.out.minknow_bams\n',
            '            .filter { rows -> rows }\n'
            '        ch_panel_beds = ch_dashboard_samples\n',
        ),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'retire_one_caller_path_v1', '.retireonecallerpath.bak', EDITS))
