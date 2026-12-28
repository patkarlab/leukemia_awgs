#!/usr/bin/env python3
"""
SPARSH multiome on the reads outside the targets of the panel.

A step between the shared alignment and the multiome add-on leaves out the reads
near a target (modules/local/off_target_reads.nf), for a panel the parameter
sparsh_multiome_off_target_panels names, while sparsh_multiome_off_target is on; it
is off by default. A second step completes the status row of the add-on with what
the tool was given. The script of the add-on's own step and the panel blocks it
reads are untouched, so that a resumed run does not repeat it. From a run with the
switch on the report takes no mutation check of the tool, and says beside its page
and its results what it was given.
"""

import sys

import patchlib

EDITS = {
    "modules/local/sparsh_multiome.nf": [
        (
            "// The stated values of the sample: the tool takes the blast percentage and\n",
            "// The reads outside the targets: for a panel that\n"
            "// params.sparsh_multiome_off_target_panels names, while\n"
            "// params.sparsh_multiome_off_target is on, the\n"
            "// folder of that alignment comes from OFF_TARGET_READS, which left out the\n"
            "// reads near a target. This step does not know it; OFF_TARGET_STATUS\n"
            "// completes the status row and publishes it. The predictions of the\n"
            "// classifier are still those of all reads. A finding that needs reads on\n"
            "// a target (a mutation, a fusion, a structural variant, a copy number)\n"
            "// cannot be read from such a run, and the report takes none from it.\n"
            "//\n"
            "// A resumed run repeats this step when a word between its script marks,\n"
            "// a parameter it names or anything in params.panels changes, for it\n"
            "// reads the whole map of the panels.\n"
            "//\n"
            "// The stated values of the sample: the tool takes the blast percentage and\n",
        ),
    ],
    "workflows/al_awgs.nf": [
        (
            "include { SPARSH_PILEUP; SPARSH } from '../modules/local/sparsh.nf'\n",
            "include { SPARSH_PILEUP; SPARSH } from '../modules/local/sparsh.nf'\n"
            "include { OFF_TARGET_READS; OFF_TARGET_STATUS } from '../modules/local/off_target_reads.nf'\n",
        ),
        (
            "// The files of one ending among the files a step gives out as one list.\n",
            "// Whether the multiome add-on is given only the reads outside the targets\n"
            "// of a sample's panel: the switch of the run is on, and the parameter names\n"
            "// the panel. It is no key of the panel block: the step of the add-on reads\n"
            "// the map of the blocks, and a new key would repeat it in a resumed run.\n"
            "def readsOutsideTargets(meta) {\n"
            "    return params.sparsh_multiome_off_target && meta.panel in params.sparsh_multiome_off_target_panels.toString().tokenize(',')\n"
            "}\n"
            "\n"
            "// The files of one ending among the files a step gives out as one list.\n",
        ),
        (
            "            : HG38_TRACK.out.hg38_bam_bai.map { meta, bam, bai -> [meta, no_classifier] }\n"
            "        ch_classifier_results = ",
            "            : HG38_TRACK.out.hg38_bam_bai.map { meta, bam, bai -> [meta, no_classifier] }\n"
            "        // For a panel that asks for it, and while the switch is on, that\n"
            "        // folder is replaced by one with only the reads outside the targets\n"
            "        // of the panel. The classifier has read all reads.\n"
            "        if (params.sparsh_multiome_off_target) {\n"
            "            if (!params.sparsh || !params.methylation_shared_alignment) {\n"
            "                error \"--sparsh_multiome_off_target chooses among the reads the classifier's step aligned: it needs --sparsh and --methylation_shared_alignment.\"\n"
            "            }\n"
            "            OFF_TARGET_READS(\n"
            "                HG38_TRACK.out.hg38_bam_bai.join(SPARSH_PILEUP.out.input)\n"
            "                    .filter { meta, _bam, _bai, _gate, _shared -> readsOutsideTargets(meta) }\n"
            "                    .map { meta, bam, bai, gate, shared ->\n"
            "                        [meta, bam, bai, gate, shared, file(params.panels[meta.panel].hg38, checkIfExists: true)] },\n"
            "                file(params.multiome_input_rules, checkIfExists: true)\n"
            "            )\n"
            "            ch_shared_alignment = ch_shared_alignment\n"
            "                .filter { meta, _shared -> !readsOutsideTargets(meta) }\n"
            "                .mix(OFF_TARGET_READS.out.input)\n"
            "        }\n"
            "        ch_classifier_results = ",
        ),
        (
            "            file(params.sparsh_multiome_outside_table, checkIfExists: true)\n        )\n",
            "            file(params.sparsh_multiome_outside_table, checkIfExists: true)\n        )\n"
            "        // The status row of a sample whose tool was given only those reads is\n"
            "        // completed with what it was given, and published in its place.\n"
            "        ch_multiome_status = SPARSH_MULTIOME.out.status\n"
            "        if (params.sparsh_multiome_off_target) {\n"
            "            OFF_TARGET_STATUS(SPARSH_MULTIOME.out.status.join(OFF_TARGET_READS.out.input))\n"
            "            ch_multiome_status = SPARSH_MULTIOME.out.status\n"
            "                .join(OFF_TARGET_STATUS.out.status, remainder: true)\n"
            "                .map { row -> [row[0], row[2] ?: row[1]] }\n"
            "        }\n",
        ),
        (
            "methylation_status      : params.sparsh_multiome ? SPARSH_MULTIOME.out.status : Channel.empty(),\n",
            "methylation_status      : params.sparsh_multiome ? ch_multiome_status : Channel.empty(),\n",
        ),
        (
            "    //     single-read check of its hotspot sites, the marrow populations).\n",
            "    //     single-read check of its hotspot sites, the marrow populations).\n"
            "    //     Where the add-on was given only the reads outside the targets, the\n"
            "    //     table of what was left out comes with them, and the check of the\n"
            "    //     hotspot sites does not: their reads were not given to the tool.\n",
        ),
        (
            "            methylation_hotspot_reads : multiome_files.map { meta, files -> tuple(meta, filesEnding(files, '.hotspot_reads.tsv')) },\n",
            "            methylation_hotspot_reads : multiome_files.filter { meta, _files -> !readsOutsideTargets(meta) }\n"
            "                                          .map { meta, files -> tuple(meta, filesEnding(files, '.hotspot_reads.tsv')) },\n"
            "            multiome_reads          : (params.sparsh_multiome && params.sparsh_multiome_off_target)\n"
            "                                          ? OFF_TARGET_READS.out.table : Channel.empty(),\n",
        ),
        (
            "                               'classifier_gaps',",
            "                               'classifier_gaps', 'input_notes',",
        ),
    ],
    "nextflow.config": [
        (
            "    methylation_shared_alignment = true\n",
            "    methylation_shared_alignment = true\n"
            "    // sparsh_multiome_off_target: the multiome tool is given only the reads\n"
            "    // outside the targets of the panel, at full depth, for the panels named\n"
            "    // here (joined by commas). A step chooses them by the hg38\n"
            "    // alignment (OFF_TARGET_READS); how near a target a read may lie stands\n"
            "    // in the rules table. It needs --sparsh and the shared alignment. The\n"
            "    // classifier keeps all reads. Off until the pin of the tool moves.\n"
            "    sparsh_multiome_off_target = false\n"
            "    sparsh_multiome_off_target_panels = 'AL_v2'\n"
            "    multiome_input_rules      = \"${projectDir}/assets/multiome_input_rules.tsv\"\n",
        ),
    ],
    "conf/modules.config": [
        (
            "    withName: SPARSH_MULTIOME {\n",
            "    withName: OFF_TARGET_READS {\n"
            "        publishDir = [ path: { \"${params.outdir}/addons/sparsh_multiome/${meta.id}\" },\n"
            "                       mode: 'copy', overwrite: true, pattern: '*.multiome_reads.tsv' ]\n"
            "    }\n"
            "    withName: OFF_TARGET_STATUS {\n"
            "        publishDir = [ path: { \"${params.outdir}/addons/sparsh_multiome/${meta.id}\" },\n"
            "                       mode: 'copy', overwrite: true, pattern: '*.sparsh_multiome.status.tsv' ]\n"
            "    }\n"
            "    withName: SPARSH_MULTIOME {\n",
        ),
        (
            "pattern: '*.{sparsh_multiome.status.tsv,outside_classifiers.tsv,sparsh_multiome}' ]\n",
            "pattern: '*.{sparsh_multiome.status.tsv,outside_classifiers.tsv,sparsh_multiome}',\n"
            "                       // Where the tool was given only the reads outside the\n"
            "                       // targets, OFF_TARGET_STATUS completes the status row and\n"
            "                       // publishes it under the same name.\n"
            "                       saveAs: { fn -> (fn.endsWith('.sparsh_multiome.status.tsv') && params.sparsh_multiome_off_target\n"
            "                                        && meta.panel in params.sparsh_multiome_off_target_panels.toString().tokenize(','))\n"
            "                                           ? null : fn } ]\n",
        ),
    ],
    "main.nf": [
        (
            "                                  reference (no marrow population view)\n",
            "                                  reference (no marrow population view)\n"
            "        --sparsh_multiome_off_target  With --sparsh, for the panels of\n"
            "                                  sparsh_multiome_off_target_panels: that\n"
            "                                  add-on is given only the reads outside\n"
            "                                  the targets of the panel (off by default)\n",
        ),
    ],
    "tools/make_report_example.py": [
        (
            '    example is of a run in which every step ran, so each condition holds\n    as the table asks for it."""\n    stated = {}\n',
            '    example is of a run in which every step ran, so each condition holds\n    as the table asks for it; where one kind of file asks for a parameter that\n'
            '    is on and another for one that is off, as the kinds it has a file of ask."""\n    stated, asked = {}, []\n'
            '    there = {line.split("\\t")[0] for line in (work / "inputs.tsv").read_text().splitlines()}\n',
        ),
        (
            '    at = lines[0].index("expected")\n    for cells in lines[1:]:\n'
            '        for what, name, wanted in report_inputs.parse_expected(cells[at]):\n'
            '            value = "yes" if what == "panel" else ("on" if wanted else "off")\n'
            '            if stated.setdefault(f"{what}:{name}", value) != value:\n'
            '                raise SystemExit(f"make_report_example: {what} {name} is asked for both on and "\n'
            '                                 f"off in report_inputs.tsv: no one run meets every condition")\n',
            '    at = lines[0].index("expected")\n'
            '    for with_file in (True, False):\n'
            '        asked += [(with_file, *one) for cells in lines[1:] if (cells[0] in there) == with_file for one in report_inputs.parse_expected(cells[at])]\n'
            '    for with_file, what, name, wanted in asked:\n'
            '        value = "yes" if what == "panel" else ("on" if wanted else "off")\n'
            '        if stated.setdefault(f"{what}:{name}", value) != value and with_file:\n'
            '            raise SystemExit(f"make_report_example: {what} {name} is asked for both on and "\n'
            '                             f"off in report_inputs.tsv: no one run meets every condition")\n',
        ),
    ],
    "bin/report_builder/build_report.py": [
        ("import classifier_gaps  # noqa: E402\n", "import classifier_gaps  # noqa: E402\nimport input_notes  # noqa: E402\n"),
        (
            "        classifier_gaps.check(gaps, entries)\n",
            "        classifier_gaps.check(gaps, entries)\n"
            "        notes = input_notes.given(cfg, inputs)\n"
            "        input_notes.beside(notes, tables, views)\n",
        ),
        (
            "stated, report_values(manifest), cfg.sheet,\n",
            "stated, report_values(manifest), input_notes.on_sheet(cfg.sheet, notes),\n",
        ),
        (
            "    published = (getattr(args, \"published\", None) or \"\").strip()\n",
            "    for place, items in sorted(notes.items()):\n"
            "        for item, said in sorted(items.items()):\n"
            "            digest.update(f\"note {place}\\t{item}\\t{'; '.join(said)}\\n\".encode())\n"
            "    published = (getattr(args, \"published\", None) or \"\").strip()\n",
        ),
    ],
    "bin/report_builder/check_report.py": [
        ("import igv_pages  # noqa: E402\n", "import igv_pages  # noqa: E402\nimport input_notes  # noqa: E402\n"),
        (
            "        final = overview.read_final(Path(assets), cfg)\n",
            "        final = overview.read_final(Path(assets), cfg)\n"
            "        notes = input_notes.given(cfg, inputs)\n",
        ),
        (
            "build_report.report_values(manifest), cfg.sheet, build_report.final_copies(",
            "build_report.report_values(manifest), input_notes.on_sheet(cfg.sheet, notes), build_report.final_copies(",
        ),
        (
            "    if manifest.get(\"case_cards\") != json.loads(json.dumps(cards)):\n",
            "    if [t.get(\"input_notes\") or [] for t in manifest.get(\"tables\", [])] \\\n"
            "            != [notes[\"table\"].get(t[\"id\"], []) if t[\"status\"] == \"built\" else [] for t in manifest.get(\"tables\", [])] \\\n"
            "            or [p.get(\"input_notes\") or [] for v in manifest.get(\"page_views\", []) for p in v[\"pages\"]] \\\n"
            "            != [notes[\"page\"].get(p[\"id\"], []) if p[\"status\"] == \"built\" else [] for v in manifest.get(\"page_views\", []) for p in v[\"pages\"]]:\n"
            "        problems.add(\"what a tool was given\", \"it does not stand beside every result as the asset table says\")\n"
            "    if manifest.get(\"case_cards\") != json.loads(json.dumps(cards)):\n",
        ),
    ],
    "bin/report_builder/final_sheet.py": [
        (
            '    def nodes(table, which, n, get):\n',
            '    def input_note(part):\n'
            '        """What a line says of what its tool was given (input_notes.py)."""\n'
            '        return [["div", {"class": "fr-small", "data-input-note": part["id"]}, [words_]] for words_ in part.get("notes") or []]\n'
            '\n'
            '    def nodes(table, which, n, get):\n',
        ),
        ('joined(listed, "; ") if listed else [none_of(part)]]]])\n', 'joined(listed, "; ") + input_note(part) if listed else [none_of(part)]]]])\n'),
    ],
    "bin/report_builder/assets/js/report_sheet.js": [
        (
            '    function beside(table) {\n',
            '    /* What a line says of what its tool was given (input_notes.py). */\n'
            '    function inputNote(part) {\n'
            '      return (part.notes || []).map(function (t) { return ["div", { "class": "fr-small", "data-input-note": part.id }, [t]]; });\n'
            '    }\n'
            '    function beside(table) {\n',
        ),
        ('listed.length ? joined(listed, "; ") : [noneOf(part)]', 'listed.length ? joined(listed, "; ").concat(inputNote(part)) : [noneOf(part)]'),
    ],
    "bin/report_builder/templates/index.html.j2": [
        (
            '{%- if item.status == "built" %}\n'
            '        <div class="rt" data-table="{{ item.id }}">',
            '{%- for said in item.get("input_notes") or [] %}\n'
            '        <p class="cr-small" data-input-note="{{ item.id }}">{{ said }}</p>\n'
            '{%- endfor %}\n'
            '{%- if item.status == "built" %}\n'
            '        <div class="rt" data-table="{{ item.id }}">',
        ),
        (
            '          <div class="cr-how" id="how-{{ item.id }}" hidden>\n',
            '{%- for page in shown %}\n'
            '{%- for said in page.get("input_notes") or [] %}\n'
            '          <p class="cr-small" data-input-note="{{ page.id }}">{{ page.label }}: {{ said }}</p>\n'
            '{%- endfor %}\n'
            '{%- endfor %}\n'
            '          <div class="cr-how" id="how-{{ item.id }}" hidden>\n',
        ),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "multiome_off_target_v1", ".multiomeofftarget.bak", EDITS))
