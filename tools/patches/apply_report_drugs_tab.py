#!/usr/bin/env python3
"""
The tab Pharmacogenomics: every entry of the panel, by the groups of its drugs.

A small table with the result of each entry and a larger one with what it means. The
tables of positions, phase and depth facts, and those with every column, are the other
parts of the tab.
"""

import sys

import patchlib

EDITS = {
    'bin/pgx_entries.py': [
        (
            'POSITION_COLUMNS = ["sample", "entry", "rsid", "name", "chrom", "pos", "ref", "reading", "read_from", "state", "reason", "depth", "min_depth",\n',
            'POSITION_COLUMNS = ["sample", "entry", "rsid", "name", "chrom", "pos", "ref", "alts", "reading", "read_from", "state", "reason", "depth", "min_depth",\n',
        ),
    ],
    'bin/report_builder/assets/css/report.css': [
        (
            '.cr-change .cr-kind { display: none; margin-bottom: 2px; }\n'
            '@media (max-width: 1400px) {\n',
            '.cr-change .cr-kind { display: none; margin-bottom: 2px; }\n'
            '/* the tab of the pharmacogenomic entries */\n'
            '.cr-panel[data-panel="drugs"] { background: transparent; border: 0; padding: 0; }\n'
            '.cr-origin { margin: 10px 0 0; }\n'
            '.cr-drugs-two { grid-template-columns: minmax(330px, 25%) minmax(0, 1fr); }\n'
            '.cr-pgx-small { table-layout: fixed; }\n'
            '.cr-pgx-small th:nth-child(2) { width: 30%; }\n'
            '.cr-pgx-small td, .cr-pgx-small th { overflow-wrap: break-word; }\n'
            '.cr-drugs-two h3 { margin-bottom: 8px; }\n'
            '.cr-pgx-result { color: var(--cr-soft); font-weight: 400; }\n'
            'strong.cr-pgx-result { font-weight: 700; }\n'
            '[data-pgx-state="finding"] .cr-pgx-result { color: #b42318; font-weight: 700; }\n'
            '[data-pgx-state="not assessed"] .cr-pgx-result, [data-pgx-state="not assessed"] .cr-pgx-state { color: #8a5a00; }\n'
            '.cr-class { display: inline-block; padding: 1px 7px; border-radius: 4px; background: #e9edf0; color: #4a5560; font-size: 12px; font-weight: 600; }\n'
            '.cr-class[data-look="cool"] { background: #dce8f5; color: #1b5a9e; }\n'
            '.cr-class[data-look="text"] { background: #fff1cc; color: #765100; }\n'
            '.cr-pgx-what { min-width: 150px; max-width: 300px; overflow-wrap: break-word; }\n'
            '.cr-pgx-meaning { min-width: 170px; }\n'
            '.cr-pgx td.cr-evidence { min-width: 120px; max-width: 200px; }\n'
            '.cr-pgx tbody th { overflow-wrap: break-word; }\n'
            '.cr-evidence-below { display: none; margin-top: 4px; }\n'
            '@media (max-width: 1340px) {\n'
            '  .cr-pgx .cr-evidence, .cr-pgx .cr-evidence-head { display: none; }\n'
            '  .cr-evidence-below { display: block; }\n'
            '}\n'
            '@media (max-width: 1180px) {\n'
            '  .cr-drugs-two { grid-template-columns: 290px minmax(0, 1fr); }\n'
            '  .cr-pgx td, .cr-pgx th { padding-left: 5px !important; padding-right: 5px !important; }\n'
            '  .cr-pgx td:nth-child(3) { overflow-wrap: anywhere; min-width: 70px; }\n'
            '  .cr-pgx .cr-pgx-what, .cr-pgx .cr-pgx-meaning { min-width: 130px; }\n'
            '}\n'
            '.cr-short { display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 5; overflow: hidden; }\n'
            '@media (max-width: 1400px) {\n',
        ),
    ],
    'bin/report_builder/assets/js/report_panels.js': [
        (
            '\n'
            '    /* ------------------------------------------------------ the cards of the case */\n',
            '\n'
            '    /* ------------------------------------------- the pharmacogenomic entries */\n'
            '\n'
            '    /* Every entry of the panel, by the groups of its drugs: a small table with the\n'
            '     * result, a larger one with what it means. The rows, their ticks and exclusions\n'
            '     * are those of the table of the entries. */\n'
            '    var PGX = "pgx_entries", FINDING = "finding", drugsView = { group: -1, pick: null, state: null };\n'
            '    function drawDrugs() {\n'
            '      panel("drugs").forEach(function (node) {\n'
            '        if (!visible(node)) { return; }\n'
            '        if (!built(PGX)) { nothing(node, whyNot(PGX)); return; }\n'
            '        columnsOf(PGX, [], function (problem) {\n'
            '          if (problem) { nothing(node, "data/" + problem); return; }\n'
            '          var v = drugsView, groups = manifest.drug_groups || [], styles = (P.specs[PGX].form || {}).styles || {}, states = Object.keys(styles.state || {});\n'
            '          states.sort(function (a, b) { return styles.state[a].rank - styles.state[b].rank; });\n'
            '          function rank(name, value) { var s = P.styleOf(styles, name, value); return s ? s.rank : 99; }\n'
            '          var rows = [];\n'
            '          for (var r = 0; r < P.tables[PGX].rows; r++) {\n'
            '            var one = { row: r };\n'
            '            P.specs[PGX].columns.forEach(function (c) { one[c] = column(PGX, c).cell(r); });\n'
            '            one.groups = one.drug_groups.split("|"); rows.push(one);\n'
            '          }\n'
            '          rows.sort(function (a, b) { return rank("reporting_class", a.reporting_class) - rank("reporting_class", b.reporting_class) || Number(b.state === FINDING) - Number(a.state === FINDING) || P.E.naturalCompare(a.entry, b.entry); });\n'
            '          function inGroup(e, i) { return i < 0 || e.groups.indexOf(groups[i]) >= 0; }\n'
            '          function ofState(list, s) { return s === null ? list : list.filter(function (e) { return e.state === s; }); }\n'
            '          function again(more) { Object.keys(more).forEach(function (k) { v[k] = more[k]; }); drawDrugs(); }\n'
            '          function shownState(s) { return P.shownAs(styles, "state", s); }\n'
            '          function label(name) { return name.replace(/_/g, " "); }\n'
            '          function stated(text) { return !P.isWord(text) && text !== "none"; }\n'
            '          function broken(n) { P.breakLong(n); return n; }\n'
            '          clear(node);\n'
            '\n'
            '          function button(i, name) {\n'
            '            var here = rows.filter(function (e) { return inGroup(e, i); }), n = ofState(here, FINDING).length;\n'
            '            return el("button", { type: "button", "data-drug-group": name, "aria-pressed": v.group === i ? "true" : "false", onclick: function () { again({ group: i, pick: null }); } },\n'
            '              [el("strong", { text: name }), el("span", { text: countOf(here.length, words.gene_one, words.gene_many) + ", " + n + " " + words.with_finding.toLowerCase() })]);\n'
            '          }\n'
            '          function each(name) { return rows.map(function (e) { return e[name]; }).filter(function (t, i, l) { return stated(t) && l.indexOf(t) === i; }); }\n'
            '          node.appendChild(el("div", { class: "cr-card-box" }, [\n'
            '            el("div", { class: "cr-purposes", role: "group", "aria-label": words.drug_groups }, [button(-1, words.all_drugs)].concat(groups.map(function (g, i) { return button(i, g); }))),\n'
            '            el("p", { class: "cr-small cr-origin", text: each("status").map(function (t) { return t.charAt(0).toUpperCase() + t.slice(1); }).concat(each("origin_note"), [words.only_prescriptive]).map(function (t) { return /[.!?]$/.test(t) ? t : t + "."; }).join(" ") })]));\n'
            '\n'
            '          var name = v.group < 0 ? words.all_drugs_name : groups[v.group], here = rows.filter(function (e) { return inGroup(e, v.group); });\n'
            '          function toggle(e) { again({ pick: v.pick === e.entry ? null : e.entry }); }\n'
            '          var body = el("tbody", {}, here.map(function (e) {\n'
            '            return el("tr", { "data-pgx-entry": e.entry, "data-pgx-state": e.state, tabindex: "0", "aria-selected": v.pick === e.entry ? "true" : "false", onclick: function () { toggle(e); },\n'
            '              onkeydown: function (ev) { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); toggle(e); } } },\n'
            '              [el("th", { scope: "row" }, [el("em", { text: label(e.entry) })]), el("td", { class: "cr-small", text: P.shownAs(styles, "reporting_class", e.reporting_class) }), broken(el("td", { class: "cr-pgx-result", text: e.state === FINDING ? e.result : shownState(e.state) }))]);\n'
            '          }));\n'
            '          var left = el("section", { class: "cr-card-box" }, [el("h3", { text: words.genes_heading + ": " + name }),\n'
            '            el("div", { class: "cr-box" }, [el("table", { class: "cr-genetable cr-pgx-small" }, [el("thead", {}, [el("tr", {}, [words.gene, words.class, words.result].map(function (h) { return el("th", { text: h }); }))]), body])])]);\n'
            '\n'
            '          var list = v.pick ? rows.filter(function (e) { return e.entry === v.pick; }) : ofState(here, v.state);\n'
            '          function small(text) { return el("div", { class: "cr-small", text: text }); }\n'
            '          /* A long text in five lines, and all of it one click away. */\n'
            '          function folded(text) {\n'
            '            var line = small(text);\n'
            '            if (text.length < 190) { return line; }\n'
            '            line.classList.add("cr-short");\n'
            '            var more = el("button", { type: "button", class: "cr-link cr-small", "data-act": "whole-text", "aria-expanded": "false", text: words.whole_text });\n'
            '            more.addEventListener("click", function () { var open = !line.classList.toggle("cr-short"); more.setAttribute("aria-expanded", open ? "true" : "false"); more.textContent = open ? words.less_text : words.whole_text; });\n'
            '            return el("div", {}, [line, more]);\n'
            '          }\n'
            '          function result(e) {\n'
            '            var read = e.result !== e.state, out = [broken(el("strong", { class: "cr-pgx-result", text: read ? e.result : shownState(e.state) }))];\n'
            '            if (read && e.state !== FINDING) { out.push(el("div", { class: "cr-small cr-pgx-state", text: shownState(e.state) })); }\n'
            '            if (stated(e.reason) && !e.reason.split("; ").some(function (t) { return e.detail.indexOf(t) >= 0; })) { out.push(folded(e.reason)); }\n'
            '            if (stated(e.detail)) { out.push(folded(e.detail)); }\n'
            '            return out;\n'
            '          }\n'
            '          function evidence(e) {\n'
            '            var read = [fill(words.read_by_line, { by: e.read_by })].concat(stated(e.gene_mean_depth) ? [fill(words.depth_line, { depth: e.gene_mean_depth })] : []).join(", ");\n'
            '            return [e.key_variants, e.evidence, stated(e.meaning_basis) ? fill(words.basis_of, { basis: e.meaning_basis }) : "", read].filter(function (t, i, l) { return t && stated(t) && l.indexOf(t) === i; }).map(small);\n'
            '          }\n'
            '          var heads = [words.include, words.gene, words.drug, words.class, words.result, words.what_it_means, words.positions_and_evidence];\n'
            '          var right = el("section", { class: "cr-card-box", "data-results": v.pick || name }, [el("div", { class: "cr-line" }, [\n'
            '            el("h3", {}, v.pick ? [words.result_in + " ", el("em", { text: label(v.pick) })] : [words.results_and_meaning + ": " + name]),\n'
            '            v.pick ? el("button", { type: "button", class: "cr-link", "data-act": "all-entries", text: words.drug_whole_group, onclick: function () { again({ pick: null }); } })\n'
            '              : el("span", { class: "cr-segment cr-right cr-kinds" }, [null].concat(states).map(function (s) {\n'
            '                return el("button", { type: "button", "data-pgx-show": s === null ? "all" : s, "aria-pressed": v.state === s ? "true" : "false",\n'
            '                  text: (s === null ? words.all_drugs : s === FINDING ? words.with_finding : shownState(s)) + " " + ofState(here, s).length, onclick: function () { again({ state: s }); } }); }))]),\n'
            '            list.length ? el("div", { class: "cr-box" }, [el("table", { class: "cr-variations cr-pgx" }, [el("thead", {}, [el("tr", {}, heads.map(function (h, i) { return el("th", { class: i === heads.length - 1 ? "cr-evidence-head" : null, text: h }); }))]),\n'
            '              el("tbody", {}, list.map(function (e) {\n'
            '                var look = P.styleOf(styles, "reporting_class", e.reporting_class);\n'
            '                return el("tr", { "data-pgx-row": e.entry, "data-pgx-state": e.state }, [el("td", {}, [stateOfRow(PGX, e.row)]), el("th", { scope: "row" }, [el("em", { text: label(e.entry) })]), el("td", { text: e.drug_class }),\n'
            '                  el("td", {}, [el("span", { class: "cr-class", "data-look": look ? look.style : "plain", text: P.shownAs(styles, "reporting_class", e.reporting_class) }), stated(e.class_reason) ? small(e.class_reason) : null].filter(Boolean)),\n'
            '                  el("td", { class: "cr-pgx-what" }, result(e)), el("td", { class: "cr-pgx-meaning" }, [el(e.state === FINDING ? "strong" : "span", { text: e.meaning }), stated(e.meaning_general) ? small(e.meaning_general) : null, el("div", { class: "cr-evidence-below" }, evidence(e))].filter(Boolean)), el("td", { class: "cr-evidence" }, evidence(e))]);\n'
            '              }))])]) : el("p", { class: "cr-nothing", text: words.no_entry_of_state }),\n'
            '            el("p", { class: "cr-small", text: words.drug_tables })]);\n'
            '          node.appendChild(el("div", { class: "cr-genes-two cr-drugs-two" }, [left, right]));\n'
            '          var on = body.querySelector(\'[aria-selected="true"]\');\n'
            '          if (on) { on.scrollIntoView({ block: "nearest" }); }\n'
            '        });\n'
            '      });\n'
            '    }\n'
            '\n'
            '    /* ------------------------------------------------------ the cards of the case */\n',
        ),
        (
            '      if (node.querySelector(\'[data-panel="genes"]\')) { drawGenes(); }\n'
            '      if (node.querySelector(\'[data-panel="chromosome"]\')) { load(ready ? [fileOf("base")] : [], function () { drawChromosome(); drawGene(); }); }\n',
            '      if (node.querySelector(\'[data-panel="genes"]\')) { drawGenes(); }\n'
            '      if (node.querySelector(\'[data-panel="drugs"]\')) { drawDrugs(); }\n'
            '      if (node.querySelector(\'[data-panel="chromosome"]\')) { load(ready ? [fileOf("base")] : [], function () { drawChromosome(); drawGene(); }); }\n',
        ),
    ],
    'bin/report_builder/build_report.py': [
        (
            'import follow_columns  # noqa: E402\n'
            'import gene_findings  # noqa: E402\n',
            'import follow_columns  # noqa: E402\n'
            'import drug_groups  # noqa: E402\n'
            'import gene_findings  # noqa: E402\n',
        ),
        (
            '    except gene_findings.FindingError as exc:\n'
            '        raise BuildError(str(exc)) from exc\n',
            '    except gene_findings.FindingError as exc:\n'
            '        raise BuildError(str(exc)) from exc\n'
            '\n'
            '\n'
            'def drug_groups_of(cfg, held):\n'
            '    """The groups of drugs of the tab of the pharmacogenomic entries, or None."""\n'
            '    try:\n'
            '        return drug_groups.make(cfg, held)\n'
            '    except drug_groups.DrugGroupError as exc:\n'
            '        raise BuildError(str(exc)) from exc\n',
        ),
        (
            '        "gene_findings": gene_finds,\n',
            '        "gene_findings": gene_finds, "drug_groups": drug_groups_of(cfg, held),\n',
        ),
    ],
    'bin/report_builder/check_report.py': [
        (
            '            problems.add(tid, "the groups of its rows are not those of report_gene_groups.tsv")\n'
            '\n',
            '            problems.add(tid, "the groups of its rows are not those of report_gene_groups.tsv")\n'
            '\n'
            '\n'
            'def check_drugs(manifest, cfg, held, problems):\n'
            '    """The groups of drugs are those of the asset table, and every entry has one of them."""\n'
            '    try:\n'
            '        want = build_report.drug_groups_of(cfg, held)\n'
            '    except build_report.BuildError as exc:\n'
            '        problems.add("groups of drugs", str(exc))\n'
            '        return\n'
            '    if manifest.get("drug_groups") != want:\n'
            '        problems.add("groups of drugs", "they are not those of report_drug_groups.tsv")\n'
            '\n',
        ),
        (
            '    check_findings(manifest, cfg, held, rule_files or {}, problems)\n'
            '    check_charts(manifest, cfg, held, problems)\n',
            '    check_findings(manifest, cfg, held, rule_files or {}, problems)\n'
            '    check_drugs(manifest, cfg, held, problems)\n'
            '    check_charts(manifest, cfg, held, problems)\n',
        ),
    ],
    'bin/report_builder/tab_parts.py': [
        (
            'PANELS = ("genome", "chromosome", "gene", "circle", "event", "cards", "gaps", "genes")\n',
            'PANELS = ("genome", "chromosome", "gene", "circle", "event", "cards", "gaps", "genes", "drugs")\n',
        ),
    ],
    'tests/test_report_triage.py': [
        (
            'germline_candidates germline_gene_sv pharmacogenomics methylation_classifiers sparsh_class methylation_class""".split()\n',
            'germline_candidates germline_gene_sv pharmacogenomics pgx_entries methylation_classifiers sparsh_class methylation_class""".split()\n',
        ),
    ],
    'tools/make_report_example.py': [
        (
            '     "made-up normal function", "MADEUP*1: made-up normal function", ".", (0, 2, 0)),\n',
            '     "normal made-up function", "MADEUP*1: made-up normal function", ".", (0, 2, 0)),\n',
        ),
        (
            '     "made-up poor function", "MADEUP*3: made-up no function", ".", (1, 1, 0)),\n'
            ')\n',
            '     "made-up poor function", "MADEUP*3: made-up no function", ".", (1, 1, 0)),\n'
            '    ("MADEUP_PGX_5", "prescriptive", "made-up drug A", "GENE4", 58.1, "MADEUP*1/MADEUP*4 OR MADEUP*2/MADEUP*5",\n'
            '     "made-up intermediate function OR made-up poor function", "MADEUP*4: made-up low function; MADEUP*5: made-up no function", ".", (2, 0, 0)),\n'
            '    ("MADEUP_PGX_6", "prescriptive", "made-up drug A", "GENE5", 57.3, "MADEUP*1/MADEUP*6",\n'
            '     "possible made-up intermediate function", "MADEUP*6: made-up uncertain function", ".", (1, 0, 0)),\n'
            '    ("MADEUP_PGX_7", "informational", "made-up drug F", "GENE6", 49.9, "MADEUP*1/MADEUP*7",\n'
            '     "indeterminate", "MADEUP*7: made-up unknown function", ".", (1, 0, 0)),\n'
            ') + tuple((f"MADEUP_PGX_{n}", cls, drugs, gene, 55.0, None, None, ".", ".", (0, 0, 0)) for n, cls, drugs, gene in (\n'
            '    # read at named positions, or by nothing: no word of the engine\n'
            '    (8, "informational", "made-up drug G", "GENE1"), (9, "informational", "made-up drug G", "GENE2"),\n'
            '    (10, "informational", "made-up drug H", "GENE3"), (11, "informational", "made-up drug H", "GENE4"),\n'
            '    (12, "informational", "made-up drug I", "GENE5"), (13, "informational", "made-up drug J", "GENE6"),\n'
            '    (14, "research tier", "made-up drug K", "GENE7")))\n'
            "# what the engine's row of an entry says beside the columns above\n"
            'PGX_BESIDE = {"MADEUP_PGX_4": {"reporting_class_design": "prescriptive", "class_reason": "informational until its copy number is validated (made-up entry)"},\n'
            '              "MADEUP_PGX_5": {"phase_statement": "the two positions are not in one phase set: the diplotype stays open (made-up statement)"}}\n'
            '# entry, groups of drugs (of assets/report_drug_groups.tsv, by their order)\n'
            'PGX_GROUPS = {1: (0,), 2: (1, 4), 3: (2,), 4: (6,), 5: (0,), 6: (0,), 7: (6,), 8: (1,), 9: (3,), 10: (4,), 11: (2, 3), 12: (5,), 13: (2,), 14: (5,)}\n'
            '# entry, variant, bases, how it is read, effect allele, its frequency; what the file holds there: a record (genotype,\n'
            '# depth, verdict) or the counted reads (of the reference, of the other base)\n'
            'PGX_NAMED = (\n'
            '    (8, "madeup_rs21", "A", "G", "single base", "G", "0.120", ("0/1", 47, "PASS"), (24, 23)),\n'
            '    (8, "madeup_rs22", "C", "T", "single base", "T", "0.310", None, (52, 1)),\n'
            '    (9, "madeup_rs23", "T", "C", "single base", "T", "0.730", None, (55, 0)),\n'
            '    (10, "madeup_rs24", "G", "A", "single base", "A", "0.080", None, (49, 2)),\n'
            '    (11, "madeup_rs25", "C", "G", "single base", None, None, ("1/1", 51, "PASS"), (0, 51)),\n'
            '    (12, "madeup_rs26", "A", "C", "single base", "C", "0.200", None, (40, 9)),\n'
            '    (12, "madeup_rs27", "T", "G", "single base", "G", "0.150", None, (9, 0)),\n'
            '    (13, "madeup_repeat", "not applicable", "not applicable", "no caller", None, None, None, None),\n'
            ')\n'
            'PGX_MEANING = (\n'
            '    ("MADEUP_PGX_1", "made-up intermediate function", "Made-up sentence: start made-up drug A at a lower made-up dose.", "yes"),\n'
            '    ("MADEUP_PGX_3", "normal made-up function", "Made-up sentence: no change of made-up drug D because of this entry.", "yes"),\n'
            '    ("MADEUP_PGX_4", "made-up poor function", "Made-up sentence: another made-up drug than E is advised.", "yes"),\n'
            '    ("MADEUP_PGX_5", "made-up intermediate function", "Made-up sentence: a lower made-up dose.", "yes"),\n'
            '    ("MADEUP_PGX_5", "made-up poor function", "Made-up sentence: a tenth of the made-up dose.", "yes"),\n'
            '    ("MADEUP_PGX_6", "made-up intermediate function", "Made-up sentence: start made-up drug A lower.", "yes"),\n'
            '    ("MADEUP_PGX_1+MADEUP_PGX_6", "made-up intermediate function in both genes", "Made-up sentence for both entries: the lowest made-up dose.", "yes"),\n'
            '    ("MADEUP_PGX_10", "any", "Made-up former sentence that is not printed.", "no"),\n'
            ')\n',
        ),
        (
            '    ("MADEUP_PGX_4", "madeup_rs10", "C", "A", "reference", "reference block of the gVCF", 57, 50, "0/0", None, "."),\n'
            ')\n',
            '    ("MADEUP_PGX_4", "madeup_rs10", "C", "A", "reference", "reference block of the gVCF", 57, 50, "0/0", None, "."),\n'
            '    ("MADEUP_PGX_5", "madeup_rs11", "G", "A", "variant", "record of the phased call file", 57, 40, "0/1", "0.49", "."),\n'
            '    ("MADEUP_PGX_5", "madeup_rs12", "T", "C", "variant", "record of the phased call file", 59, 41, "0/1", "0.52", "."),\n'
            '    ("MADEUP_PGX_6", "madeup_rs13", "A", "G", "variant", "record of the phased call file", 56, 39, "0/1", "0.50", "."),\n'
            '    ("MADEUP_PGX_7", "madeup_rs14", "C", "T", "variant", "record of the phased call file", 48, 37, "0/1", "0.46", "."),\n'
            ')\n',
        ),
        (
            '    return {cells[0]: cells[1] for cells in lines[1:]}\n'
            '\n',
            '    return {cells[0]: cells[1] for cells in lines[1:]}\n'
            '\n'
            '\n'
            'def make_pgx_entries(work, python, scratch, out, env):\n'
            '    """The row for every entry and the table of the named positions: written by the\n'
            "    pipeline's own step (pgx_entries.py) from the table of the engine, a made-up call\n"
            '    file and a made-up alignment, with the words and the values of the repository."""\n'
            '    import pysam\n'
            '    assets, order = REPO / "assets", list(read_pairs(REPO / "assets" / "report_drug_groups.tsv"))\n'
            '    names = [e[0] for e in PGX_ENTRIES]\n'
            '    write_table(scratch / "entries.tsv", "symbol drug_class reporting_class key_variants evidence hg38_chrom hg38_start hg38_end".split(),\n'
            '                [dict(symbol=e[0], drug_class=e[2], reporting_class=e[1], key_variants=f"made-up key variants of {e[0]}", evidence="made-up evidence",\n'
            '                      hg38_chrom=REGION_INTERVALS[e[3]][0], hg38_start=REGION_INTERVALS[e[3]][1], hg38_end=REGION_INTERVALS[e[3]][1] + 200_000) for e in PGX_ENTRIES])\n'
            '    write_table(scratch / "groups.tsv", ["entry", "drug_groups"], [dict(entry=f"MADEUP_PGX_{n}", drug_groups="|".join(order[i] for i in of)) for n, of in PGX_GROUPS.items()])\n'
            '    write_table(scratch / "meaning.tsv", "entry phenotype implication basis printed why".split(),\n'
            '                [dict(entry=e, phenotype=p, implication=s, basis="made-up basis", printed=y, why="none" if y == "yes" else "a made-up decision") for e, p, s, y in PGX_MEANING]\n'
            '                + [dict(entry=n, phenotype="any", implication=f"Made-up general sentence of {n}.", basis="made-up basis", printed="yes", why="none") for n in names])\n'
            '    gene_of, contigs = {e[0]: e[3] for e in PGX_ENTRIES}, sorted({c for c, _s in REGION_INTERVALS.values()})\n'
            '    named, records, reads, at = [], [], [], {}\n'
            '    for n, rsid, ref, alt, reading, effect, frequency, record, counted in PGX_NAMED:\n'
            '        entry = f"MADEUP_PGX_{n}"\n'
            '        chrom, start = REGION_INTERVALS[gene_of[entry]]\n'
            '        at[entry] = at.get(entry, 0) + 1\n'
            '        pos = start + 50_000 + 1000 * at[entry]\n'
            '        absent = "not stated" if reading == "single base" else "not applicable"\n'
            '        named.append(dict(entry=entry, rsid=rsid, name=rsid, chrom=chrom, pos=pos, ref=ref, alts=alt, reading=reading, effect_allele=effect or absent,\n'
            '                          effect_frequency=frequency or "not applicable", frequency_population="made-up population" if effect else "not applicable", frequency_alleles="1000" if effect else "not applicable",\n'
            '                          stated_for="|".join(sorted({effect * 2, "".join(sorted(ref + alt))})) if effect else absent, effect="increased risk of a made-up effect" if effect else absent,\n'
            '                          drug="a made-up drug" if effect else absent, population="made-up patients" if effect else absent, source="a made-up source" if effect else "not applicable",\n'
            '                          annotation="not applicable", level="not applicable", note="none" if effect else "the made-up source names none" if reading == "single base" else "made-up repeat: nothing in the pipeline reads it"))\n'
            '        if record:\n'
            '            genotype, depth, verdict = record\n'
            '            records.append(f"{chrom}\\t{pos}\\t.\\t{ref}\\t{alt}\\t30\\t{verdict}\\t.\\tGT:GQ:DP:AF\\t{genotype}:40:{depth}:{counted[1] / sum(counted):.2f}\\n")\n'
            '        for base, many in zip((ref, alt), counted or ()):\n'
            '            reads += [(contigs.index(chrom), pos, base)] * many\n'
            '    write_table(scratch / "named.tsv", list(named[0]), named)\n'
            '    write_table(scratch / "pgx_pending.tsv", ["entry", "allele_class"], [dict(entry=p[0], allele_class=p[1]) for p in PGX_PENDING])\n'
            '    write_table(scratch / "sex.tsv", "sample sex sex_source x_copies y_copies x_chromosome y_chromosome x_two_copy_regions_hg38 y_masked_regions_hg38 statement".split(),\n'
            '                [dict(sample=CASE, sex="female", sex_source="sample sheet", x_copies=2, y_copies=0, x_chromosome="chrX", y_chromosome="chrY", x_two_copy_regions_hg38="chrX:1-150", y_masked_regions_hg38="chrY:1-100", statement="made-up")])\n'
            '    plain = scratch / "calls.vcf"\n'
            '    plain.write_text("##fileformat=VCFv4.2\\n" + "".join(f"##contig=<ID={c},length=250000000>\\n" for c in contigs) + "".join(\n'
            '        f\'##FORMAT=<ID={i},Number={k},Type={t},Description="made-up">\\n\' for i, k, t in (("GT", 1, "String"), ("GQ", 1, "Integer"), ("DP", 1, "Integer"), ("AF", "A", "Float")))\n'
            '        + f"#CHROM\\tPOS\\tID\\tREF\\tALT\\tQUAL\\tFILTER\\tINFO\\tFORMAT\\t{CASE}\\n" + "".join(sorted(records)))\n'
            '    pysam.tabix_index(str(plain), preset="vcf", force=True)\n'
            '    with pysam.AlignmentFile(str(scratch / "reads.bam"), "wb", header={"HD": {"VN": "1.6", "SO": "coordinate"}, "SQ": [{"SN": c, "LN": 250_000_000} for c in contigs]}) as bam:\n'
            '        for i, (contig, pos, base) in enumerate(sorted(reads)):\n'
            '            read = pysam.AlignedSegment()\n'
            '            read.query_name, read.reference_id, read.reference_start, read.mapping_quality, read.flag = f"madeup_{i}", contig, pos - 4, 60, 0\n'
            '            read.query_sequence, read.cigartuples = f"TTT{base}TTT", [(0, 7)]\n'
            '            read.query_qualities = pysam.qualitystring_to_array("I" * 7)\n'
            '            bam.write(read)\n'
            '    pysam.index(str(scratch / "reads.bam"))\n'
            '    here = scratch.relative_to(work)\n'
            '    run([python, str(REPO / "bin" / "pgx_entries.py"), "--sample", CASE, "--table", str((out / f"{CASE}.pharmacogenomics.tsv").relative_to(work)),\n'
            '         "--entries-table", str(here / "entries.tsv"), "--named-positions", str(here / "named.tsv"), "--drug-groups", str(here / "groups.tsv"), "--implications", str(here / "meaning.tsv"),\n'
            '         "--pending-table", str(here / "pgx_pending.tsv"), "--rules-table", str(assets / "pgx_rules.tsv"), "--entry-rules", str(assets / "pgx_entry_rules.tsv"),\n'
            '         "--words", str(assets / "pgx_entry_words.tsv"), "--sex-table", str(here / "sex.tsv"), "--phased-vcf", str(here / "calls.vcf.gz"), "--bam", str(here / "reads.bam"),\n'
            '         "--out", str((out / f"{CASE}.pgx_entries.tsv").relative_to(work)), "--out-positions", str((out / f"{CASE}.pgx_named_positions.tsv").relative_to(work))], cwd=work, env=env)\n'
            '\n',
        ),
        (
            '        mine = [p for p in PGX_POSITIONS if p[0] == entry]\n'
            '        base = dict.fromkeys(pgx_table.COLUMNS, pgx_table.EMPTY)\n',
            '        mine = [p for p in PGX_POSITIONS if p[0] == entry]\n'
            '        engine = diplotype is not None\n'
            '        diplotype, phenotype = (diplotype, phenotype) if engine else (rules["no_caller"], rules["no_caller"])\n'
            '        base = dict.fromkeys(pgx_table.COLUMNS, pgx_table.EMPTY)\n',
        ),
        (
            '            evidence="made-up evidence")\n'
            '        rows.append(base)\n',
            '            evidence="made-up evidence")\n'
            '        base.update(PGX_BESIDE.get(entry, {}))\n'
            '        if not engine:\n'
            '            base.update(dict.fromkeys(("engine", "engine_version", "engine_data_version", "allele_definition_date"), pgx_table.EMPTY))\n'
            '        rows.append(base)\n',
        ),
        (
            '         "--out-facts", str((out / f"{CASE}.pgx_depth_facts.tsv").relative_to(work))], cwd=work, env=env)\n'
            '    shutil.rmtree(scratch)\n',
            '         "--out-facts", str((out / f"{CASE}.pgx_depth_facts.tsv").relative_to(work))], cwd=work, env=env)\n'
            '    make_pgx_entries(work, python, scratch, out, env)\n'
            '    shutil.rmtree(scratch)\n',
        ),
    ],
    'workflows/al_awgs.nf': [
        (
            '            pharmacogenomics        : pgx_published,\n'
            '            pgx_positions           : pgx_ran ? PGX.out.positions   : Channel.empty(),\n',
            '            pharmacogenomics        : pgx_published,\n'
            '            pgx_entries             : pgx_ran ? PGX.out.entries     : Channel.empty(),\n'
            '            pgx_named_positions     : pgx_ran ? PGX.out.named       : Channel.empty(),\n'
            '            pgx_positions           : pgx_ran ? PGX.out.positions   : Channel.empty(),\n',
        ),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'report_drugs_tab_v1', '.reportdrugstab.bak', EDITS))
