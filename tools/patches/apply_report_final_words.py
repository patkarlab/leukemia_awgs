#!/usr/bin/env python3
"""
What the final report may say.

The final diagnosis, the reviewer and the date are typed by the reader and
saved with the selection. The page prints only the filter values that differ
from the starting view and the versions of the callers and the classifiers;
everything else of that kind stands in the tab Files.
"""

import sys

import patchlib

EDITS = {
    'bin/render_final_report.py': [
        (
            '        "diagnosis": "", "reviewer": "", "date": "", "drawings": drawings["made"], "build": selection.get("build"),\n',
            '        "drawings": drawings["made"], "build": selection.get("build"),\n',
        ),
    ],
    'bin/report_builder/assets/js/report_engine.js': [
        (
            '\n'
            '  /* The place of a sort among the named sorts of a form (form.browser.sorts),\n',
            '\n'
            '  /* The values of the filters that are not those a table starts with, in\n'
            '   * words: of its controls, then of its other filters; `off` words a filter of\n'
            '   * the start that is not in force. */\n'
            '  function describeChanged(form, filters, start, labels, off) {\n'
            '    var now = describeView(form, filters, labels), then = describeView(form, start, labels), n = form.controls.length;\n'
            '    var out = now.slice(0, n).filter(function (text, i) { return text !== then[i]; });\n'
            '    now.slice(n).forEach(function (text) { if (then.indexOf(text, n) < 0) { out.push(text); } });\n'
            '    readControls(form.controls, start || {}).other.forEach(function (name, i) {\n'
            '      if (!((filters || {})[name])) { out.push(String(off).split("{value}").join(then[n + i])); }\n'
            '    });\n'
            '    return out;\n'
            '  }\n'
            '\n'
            '  /* The place of a sort among the named sorts of a form (form.browser.sorts),\n',
        ),
        (
            '    this.caseInterpretation = "";\n'
            '    /* The drawings the reader takes into the final report: {id: caption}. A\n',
            '    this.caseInterpretation = "";\n'
            '    /* The final diagnosis, who reviewed the case and the day, as the reader\n'
            '     * types them. The software fills none of them. */\n'
            '    this.signed = { diagnosis: "", reviewer: "", date: "" };\n'
            '    /* The drawings the reader takes into the final report: {id: caption}. A\n',
        ),
        (
            '\n'
            '  Selection.prototype.interpretation = function (table, key) {\n',
            '\n'
            '  /* What the reader typed that states something: {diagnosis, reviewer, date}. */\n'
            '  Selection.prototype.signedText = function () {\n'
            '    var out = {}, self = this;\n'
            '    ["diagnosis", "reviewer", "date"].forEach(function (name) { out[name] = self.signed[name].trim() === "" ? "" : self.signed[name]; });\n'
            '    return out;\n'
            '  };\n'
            '\n'
            '  Selection.prototype.interpretation = function (table, key) {\n',
        ),
        (
            '      this.caseInterpretation = "";\n'
            '      this.drawings = Object.create(null);\n',
            '      this.caseInterpretation = "";\n'
            '      this.signed = { diagnosis: "", reviewer: "", date: "" };\n'
            '      this.drawings = Object.create(null);\n',
        ),
        (
            '    if (this.caseInterpretation.trim() !== "") { out.case_interpretation = this.caseInterpretation; }\n'
            '    if (this.drawingIds().length) { out.drawings = this.drawingIds().map(function (id) { return { id: id, caption: self.drawings[id] }; }); }\n',
            '    if (this.caseInterpretation.trim() !== "") { out.case_interpretation = this.caseInterpretation; }\n'
            '    var signed = this.signedText();\n'
            '    if (signed.diagnosis || signed.reviewer || signed.date) { out.signed = signed; }\n'
            '    if (this.drawingIds().length) { out.drawings = this.drawingIds().map(function (id) { return { id: id, caption: self.drawings[id] }; }); }\n',
        ),
        (
            '    selection.caseInterpretation = String(data.case_interpretation || "");\n'
            '    (data.drawings || []).forEach(function (d) { selection.setDrawing(String(d.id), true); selection.setCaption(String(d.id), d.caption || ""); });\n',
            '    selection.caseInterpretation = String(data.case_interpretation || "");\n'
            '    Object.keys(selection.signed).forEach(function (name) { selection.signed[name] = String((data.signed || {})[name] || ""); });\n'
            '    (data.drawings || []).forEach(function (d) { selection.setDrawing(String(d.id), true); selection.setCaption(String(d.id), d.caption || ""); });\n',
        ),
        (
            '                     view: describeView(spec.form, at, spec.labels).concat(describeSort(spec.form, order, spec.labels)),\n'
            '                     included: selection.count(id), excluded: selection.excludedKeys(id).length });\n',
            '                     view: describeView(spec.form, at, spec.labels).concat(describeSort(spec.form, order, spec.labels)),\n'
            '                     changed: describeChanged(spec.form, at, spec.default_filters || {}, spec.labels, final.filter_off || "{value}"),\n'
            '                     included: selection.count(id), excluded: selection.excludedKeys(id).length });\n',
        ),
        (
            '             filters: filters, case_interpretation: selection.caseInterpretation.trim() === "" ? "" : selection.caseInterpretation };\n',
            '             filters: filters, case_interpretation: selection.caseInterpretation.trim() === "" ? "" : selection.caseInterpretation, signed: selection.signedText() };\n',
        ),
    ],
    'bin/report_builder/assets/js/report_page.js': [
        (
            '    var said = { diagnosis: "", reviewer: "", date: "", drawings: [], gaps: {}, build: null };\n',
            '    var said = { drawings: [], gaps: {}, build: selection.build || null };\n',
        ),
        (
            '    }\n'
            '    var whole = page.querySelector("#case-interpretation");\n',
            '    }\n'
            '    /* The final diagnosis, the reviewer and the day: typed here, saved with the selection. */\n'
            '    ["diagnosis", "reviewer", "date"].forEach(function (name) {\n'
            '      var words = page.querySelector("#final-" + name), empty = name === "diagnosis" ? labels.final_diagnosis_open : "";\n'
            '      words.parentNode.insertBefore(writeInto(labels["final_write_" + name], selection.signed[name], { "data-writes": name }, function (text) {\n'
            '        selection.signed[name] = text;\n'
            '        words.textContent = text.trim() === "" ? empty : text;\n'
            '        if (name === "diagnosis") { words.classList.toggle("fr-open", text.trim() === ""); } else { words.className = text.trim() === "" ? "fr-line" : ""; }\n'
            '      }), words.nextSibling);\n'
            '    });\n'
            '    var whole = page.querySelector("#case-interpretation");\n',
        ),
        (
            '    var data = selection.toJSON(about());\n'
            '    function write() {\n',
            '    var data = selection.toJSON(about());\n'
            '    selection.build = manifest.build;\n'
            '    function write() {\n',
        ),
    ],
    'bin/report_builder/assets/js/report_sheet.js': [
        (
            '    var final = manifest.final || {}, labels = manifest.labels || {}, words = manifest.words || {}, specs = Object.create(null), of = Object.create(null), choice = Object.create(null);\n',
            '    var final = manifest.final || {}, signed = model.signed, labels = manifest.labels || {}, words = manifest.words || {}, specs = Object.create(null), of = Object.create(null), choice = Object.create(null);\n',
        ),
        (
            '          ["div", { id: "final-diagnosis", "class": said.diagnosis ? "fr-said" : "fr-said fr-open" }, [said.diagnosis || word("final_diagnosis_open")]]]]])],\n',
            '          ["div", { id: "final-diagnosis", "class": signed.diagnosis ? "fr-said" : "fr-said fr-open" }, [signed.diagnosis || word("final_diagnosis_open")]]]]])],\n',
        ),
        (
            '    function signed(name) {\n'
            '      var text = said[name] || "";\n',
            '    function lineFor(name) {\n'
            '      var text = signed[name];\n',
        ),
        (
            '    page.push(["footer", { "class": "fr-foot" }, [["div", {}, [signed("reviewer"), signed("date")]], ["b", {}, [word("final_no_diagnosis")]]]]);\n',
            '    page.push(["footer", { "class": "fr-foot" }, [["div", {}, [lineFor("reviewer"), lineFor("date")]], ["b", {}, [word("final_no_diagnosis")]]]]);\n',
        ),
        (
            '    if ((final.versions || []).length) {\n'
            '      fine.push(["p", { "data-part": "versions" }, [["b", {}, [word("final_versions") + ": "]], final.versions.map(function (v) {\n'
            '        return v.label + " " + v.text + (v.under ? " (" + v.under + ")" : "");\n'
            '      }).join("; ")]]);\n',
            '    if (model.filters.length) {\n'
            '      var toldOf = model.filters.filter(function (f) { return f.changed.length; }).map(function (f) { return f.title + ": " + f.changed.join(", "); });\n'
            '      fine.push(["p", { "data-part": "filters" }, [["b", {}, [word("final_filters_changed") + ": "]], toldOf.join("; ") || word("final_filters_none")]]);\n'
            '    }\n'
            '    var printed = (final.versions || []).filter(function (v) { return (final.printed || []).indexOf(v.id) >= 0; });\n'
            '    if (printed.length) {\n'
            '      fine.push(["p", { "data-part": "versions" }, [["b", {}, [word("final_versions") + ": "]], printed.map(function (v) {\n'
            '        return v.label + ": " + v.text + (v.under ? " (" + v.under + ")" : "");\n'
            '      }).join(". ") + ". " + word("final_whole_list")]]);\n',
        ),
    ],
    'bin/report_builder/build_report.py': [
        (
            '            final_copies(cfg, inputs, rule_files)) if final is not None else None\n',
            '            final_copies(cfg, inputs, rule_files), manifest["labels"].get("final_filter_off", "")) if final is not None else None\n',
        ),
    ],
    'bin/report_builder/check_report.py': [
        (
            '            build_report.report_values(manifest), cfg.sheet, build_report.final_copies(cfg, inputs, rule_files))))\n',
            '            build_report.report_values(manifest), cfg.sheet, build_report.final_copies(cfg, inputs, rule_files),\n'
            '            (manifest.get("labels") or {}).get("final_filter_off", ""))))\n',
        ),
    ],
    'bin/report_builder/final_report.py': [
        (
            '                        + table_view.describe_sort(spec["form"], sort, spec.get("labels") or {}),\n'
            '                        "included": len(taken), "excluded": len(left - taken)})\n',
            '                        + table_view.describe_sort(spec["form"], sort, spec.get("labels") or {}),\n'
            '                        "changed": table_view.describe_changed(\n'
            '                            spec["form"], at, spec.get("default_filters") or {}, spec.get("labels") or {},\n'
            '                            manifest["final"].get("filter_off") or "{value}"),\n'
            '                        "included": len(taken), "excluded": len(left - taken)})\n',
        ),
        (
            '            if str(selection.get("case_interpretation") or "").strip() else ""}\n',
            '            if str(selection.get("case_interpretation") or "").strip() else "",\n'
            '            "signed": {name: text if text.strip() else "" for name, text in (\n'
            '                (name, str((selection.get("signed") or {}).get(name) or "")) for name in ("diagnosis", "reviewer", "date"))}}\n',
        ),
    ],
    'bin/report_builder/final_sheet.py': [
        (
            '    what the reader wrote and drew: {diagnosis, reviewer, date, drawings: [{id,\n'
            '    title, said, caption, svg}], gaps: {table: {key: text}}, build: the build of\n',
            '    what the reader drew: {drawings: [{id, title, said, caption, svg}], gaps: {table: {key: text}}, build: the build of\n',
        ),
        (
            '    choice = {c["table"]: c for c in model["choices"]}\n'
            '    taken = set()\n',
            '    choice = {c["table"]: c for c in model["choices"]}\n'
            '    signed = model["signed"]\n'
            '    taken = set()\n',
        ),
        (
            '                ["div", {"id": "final-diagnosis", "class": "fr-said" if said.get("diagnosis") else "fr-said fr-open"},\n'
            '                 [said.get("diagnosis") or word("final_diagnosis_open")]]]]]],\n',
            '                ["div", {"id": "final-diagnosis", "class": "fr-said" if signed["diagnosis"] else "fr-said fr-open"},\n'
            '                 [signed["diagnosis"] or word("final_diagnosis_open")]]]]]],\n',
        ),
        (
            '    def signed(name):\n'
            '        text = said.get(name) or ""\n',
            '    def line_of(name):\n'
            '        text = signed[name]\n',
        ),
        (
            '    page.append(["footer", {"class": "fr-foot"}, [["div", {}, [signed("reviewer"), signed("date")]], ["b", {}, [word("final_no_diagnosis")]]]])\n',
            '    page.append(["footer", {"class": "fr-foot"}, [["div", {}, [line_of("reviewer"), line_of("date")]], ["b", {}, [word("final_no_diagnosis")]]]])\n',
        ),
        (
            '    if final.get("versions"):\n'
            '        fine.append(["p", {"data-part": "versions"}, [["b", {}, [word("final_versions") + ": "]], "; ".join(\n'
            '            f"{v[\'label\']} {v[\'text\']}" + (f" ({v[\'under\']})" if v["under"] else "") for v in final["versions"])]])\n',
            '    if model["filters"]:\n'
            '        told_of = [f"{f[\'title\']}: {\', \'.join(f[\'changed\'])}" for f in model["filters"] if f["changed"]]\n'
            '        fine.append(["p", {"data-part": "filters"}, [["b", {}, [word("final_filters_changed") + ": "]], "; ".join(told_of) or word("final_filters_none")]])\n'
            '    printed = [v for v in final.get("versions") or [] if v["id"] in (final.get("printed") or [])]\n'
            '    if printed:\n'
            '        fine.append(["p", {"data-part": "versions"}, [["b", {}, [word("final_versions") + ": "]], ". ".join(\n'
            '            f"{v[\'label\']}: {v[\'text\']}" + (f" ({v[\'under\']})" if v["under"] else "") for v in printed) + ". " + word("final_whole_list")]])\n',
        ),
    ],
    'bin/report_builder/overview.py': [
        (
            'FINAL_PARTS = ("field", "quality", "always", "under", "circle", "filters", "versions")\n'
            'LISTS = {"filters": "tables", "circle": "columns"}   # one item, whose value names several\n',
            'FINAL_PARTS = ("field", "quality", "always", "under", "circle", "filters", "versions", "printed")\n'
            'LISTS = {"filters": "tables", "circle": "columns", "printed": "versions"}   # one item, whose value names several\n',
        ),
        (
            '        out[part] = out[part][0] if out[part] else []\n'
            '    return out\n',
            '        out[part] = out[part][0] if out[part] else []\n'
            '    wrong = [n for n in out["printed"] if n not in {v["id"] for v in out["versions"]}]\n'
            '    if wrong:\n'
            '        raise OverviewError(f"{FINAL_FILE}, printed: no version {\', \'.join(wrong)}")\n'
            '    return out\n',
        ),
        (
            'def build_final(final, held, entries, stated, about, sheet=None, copies=None) -> dict:\n',
            'def build_final(final, held, entries, stated, about, sheet=None, copies=None, filter_off="") -> dict:\n',
        ),
        (
            '           "circle_cards": final["circle"], "under": {}}\n',
            '           "circle_cards": final["circle"], "printed": final["printed"], "filter_off": filter_off, "under": {}}\n',
        ),
        (
            '                made["under"] = under\n',
            '                # The digest of a container by its first twelve signs; the whole stands in the table of the versions.\n'
            '                made.update(under=under, text=re.sub(r"(sha256:[0-9a-f]{12})[0-9a-f]+", r"\\1", made["text"]))\n',
        ),
    ],
    'bin/report_builder/table_view.py': [
        (
            '\n'
            'def describe_sort(form, sort, labels=None) -> list:\n',
            '\n'
            'def describe_changed(form, filters, start, labels=None, off="{value}") -> list:\n'
            '    """The values of the filters that are not those a table starts with, in\n'
            '    words (describeChanged of report_engine.js)."""\n'
            '    filters, start, n = filters or {}, start or {}, len(form["controls"])\n'
            '    now, then = describe_view(form, filters, labels), describe_view(form, start, labels)\n'
            '    out = [text for text, was in zip(now[:n], then[:n]) if text != was]\n'
            '    out += [text for text in now[n:] if text not in then[n:]]\n'
            '    out += [off.replace("{value}", then[n + i]) for i, name in enumerate(read_controls(form["controls"], start)["other"])\n'
            '            if not filters.get(name)]\n'
            '    return out\n'
            '\n'
            '\n'
            'def describe_sort(form, sort, labels=None) -> list:\n',
        ),
    ],
    'tests/test_report_builder.py': [
        (
            '                                  "case_interpretation": ""})\n',
            '                                  "case_interpretation": "",\n'
            '                                  "signed": {"diagnosis": "", "reviewer": "", "date": ""}})\n',
        ),
    ],
    'tests/test_report_sheet.py': [
        (
            '  10. what the reader wrote                  is text, never marks\n'
            '\n',
            '  10. what the reader wrote                  is text, never marks\n'
            '  11. the small print                        the filters that differ from the\n'
            '                                             starting view, by table; of the\n'
            '                                             versions those the asset table\n'
            '                                             names\n'
            '  12. a selection of an earlier report       loads; the diagnosis stays open\n'
            '\n',
        ),
        (
            'import report_config  # noqa: E402\n'
            '\n',
            'import report_config  # noqa: E402\n'
            'import table_view  # noqa: E402\n'
            '\n',
        ),
        (
            '    first = {i: entries(report, t, [0]) for i, t in built.items() if t["rows"]}\n'
            '    many = {i: entries(report, t, range(6)) for i, t in built.items() if t["rows"] and (t["form"] or {}).get("findings")}\n',
            '    first = {i: entries(report, t, [0]) for i, t in built.items() if t["rows"]}\n'
            '    signed = {"diagnosis": "made up <i>words</i>", "reviewer": "A reader", "date": "a day"}\n'
            '    many = {i: entries(report, t, range(6)) for i, t in built.items() if t["rows"] and (t["form"] or {}).get("findings")}\n',
        ),
        (
            '           "six rows of every table of findings": dict(bare, tables=many, interpretations=made_of, case_interpretation="made up words\\non two lines <i>")}\n',
            '           "six rows of every table of findings": dict(bare, tables=many, interpretations=made_of, signed=signed, case_interpretation="made up words\\non two lines <i>")}\n',
        ),
        (
            '        blank = {"diagnosis": "", "reviewer": "", "date": "", "drawings": [], "gaps": {}, "build": None}\n'
            '        wrote = dict(blank, diagnosis="made up <i>words</i>", reviewer="A reader", date="a day", drawings=[drawing, other],\n',
            '        blank = {"drawings": [], "gaps": {}, "build": None}\n'
            '        wrote = dict(blank, drawings=[drawing, other],\n',
        ),
        (
            '\n'
            '        # ---- 8 ----------------------------------------------------------------------\n',
            '\n'
            '        # ---- 11, 12 -----------------------------------------------------------------\n'
            '        fine = {k: text_of(one(tree, data_part=k)) for k in ("filters", "versions")}\n'
            '        check("11 a report at its starting view says that no filter differs", fine["filters"] == f"{labels[\'final_filters_changed\']}: {labels[\'final_filters_none\']}", fine)\n'
            '        versions = {v["id"]: v for v in final["versions"]}\n'
            '        check("11 of the versions, only those the asset table names, and where the others are",\n'
            '              [v for v in versions if f"{versions[v][\'label\']}: " in fine["versions"]] == ["callers", "classifiers"] == final["printed"]\n'
            '              and fine["versions"].endswith(labels["final_whole_list"]), fine["versions"])\n'
            '        for spec in [t for t in manifest["tables"] if t["id"] in final["filters"]]:\n'
            '            start, control = spec["default_filters"], next((c for c in spec["form"]["controls"] if c["kind"] == "lowest"), None)\n'
            '            if control is None:\n'
            '                continue\n'
            '            seen_view = {"filters": dict({k: v for k, v in start.items() if k != control["column"]}, **{control["column"]: {"kind": "range", "min": 7, "max": None}}), "sort": spec["default_sort"]}\n'
            '            model = final_report.final_model(manifest, report, dict(chosen["nothing"], choices={"views": {spec["id"]: seen_view}}))\n'
            '            line = text_of(one(final_sheet.sheet(manifest, model, blank), data_part="filters"))\n'
            '            now = [f for f in model["filters"] if f["table"] == spec["id"]][0]\n'
            '            check(f"11 {spec[\'id\']}: one value that differs is said, with the name of the table, and no other",\n'
            '                  len(now["changed"]) == 1 and now["changed"][0].endswith(" 7") and line == f"{labels[\'final_filters_changed\']}: {spec[\'title\']}: {now[\'changed\'][0]}", line)\n'
            '        off = [t for t in manifest["tables"] if t["id"] in final["filters"] and table_view.read_controls(t["form"]["controls"], t["default_filters"])["other"]]\n'
            '        for spec in off:\n'
            '            model = final_report.final_model(manifest, report, dict(chosen["nothing"], choices={"views": {spec["id"]: {"filters": {}, "sort": []}}}))\n'
            '            said = [f["changed"] for f in model["filters"] if f["table"] == spec["id"]][0]\n'
            '            want = [labels["final_filter_off"].replace("{value}", w) for w in table_view.describe_view(spec["form"], spec["default_filters"], spec["labels"])[len(spec["form"]["controls"]):]]\n'
            '            check(f"11 {spec[\'id\']}: a filter of the start that is taken away is said", set(want) <= set(said), (said, want))\n'
            '        old = {k: v for k, v in chosen["six rows of every table of findings"].items() if k not in ("signed", "interpretations", "case_interpretation")}\n'
            '        old["build"], old["tables"] = "0123456789ab", {t: [dict(e, cells=dict(list(e["cells"].items())[:2])) for e in rows] for t, rows in old["tables"].items()}\n'
            '        model = final_report.final_model(manifest, report, old)\n'
            '        page = final_sheet.sheet(manifest, model, dict(blank, build=old["build"]))\n'
            '        check("12 a selection an earlier report saved, with fewer cells and without what is new: every row found, none said to have changed, "\n'
            '              "and the diagnosis open", not model["missing"] and not model["changed"] and sum(len(s["rows"]) for s in model["sections"]) == final_report.included(old)\n'
            '              and text_of(one(page, id="final-diagnosis")) == labels["final_diagnosis_open"], (model["missing"][:2], model["changed"][:2]))\n'
            '\n'
            '        # ---- 8 ----------------------------------------------------------------------\n',
        ),
    ],
    'tests/test_report_triage.py': [
        (
            'germline_candidates germline_gene_sv pharmacogenomics pgx_entries methylation_classifiers sparsh_class methylation_class""".split()\n'
            'PASSES, FAILURES = 0, []\n',
            'germline_candidates germline_gene_sv pharmacogenomics pgx_entries methylation_classifiers sparsh_class methylation_class""".split()\n'
            'SIGNED = {"diagnosis": "Made-up final diagnosis <i>", "reviewer": "A made-up reader", "date": "a made-up day"}\n'
            'PASSES, FAILURES = 0, []\n',
        ),
        (
            '        seen["before"] = final()\n'
            '        page.fill(\'[data-writes="case-interpretation"]\', "Made-up words on the case <i>\\nin two lines.")\n',
            '        seen["before"] = final()\n'
            '        seen["signs"] = [page.input_value(f\'[data-writes="{name}"]\') for name in SIGNED]\n'
            '        for name, text in SIGNED.items():\n'
            '            page.fill(f\'[data-writes="{name}"]\', text)\n'
            '        page.fill(\'[data-writes="case-interpretation"]\', "Made-up words on the case <i>\\nin two lines.")\n',
        ),
        (
            '              and paper["texts"]["case"] == "Made-up words on the case <i> in two lines.", (said[:3], texts[:3]))\n'
            '        check("6 and no field, box or switch", paper["shown"] == 0, paper["shown"])\n',
            '              and paper["texts"]["case"] == "Made-up words on the case <i> in two lines.", (said[:3], texts[:3]))\n'
            '        check("6 the final diagnosis, the reviewer and the day stand as they were typed; before, the fields are empty and the diagnosis is to be entered",\n'
            '              {k: paper["texts"][k] for k in SIGNED} == SIGNED and seen["signs"] == ["", "", ""]\n'
            '              and before["texts"]["diagnosis"] == seen["empty"]["texts"]["diagnosis"] == manifest["labels"]["final_diagnosis_open"], paper["texts"])\n'
            '        check("6 and no field, box or switch", paper["shown"] == 0, paper["shown"])\n',
        ),
        (
            '              and sum(len(v) for v in saved["interpretations"].values()) == len(texts))\n'
            '        check("7 with the storage cleared nothing is left",\n',
            '              and sum(len(v) for v in saved["interpretations"].values()) == len(texts))\n'
            '        check("7 and what was signed; the page opened again and the file loaded give it back",\n'
            '              saved.get("signed") == SIGNED and {k: seen["loaded"]["texts"][k] for k in SIGNED} == SIGNED)\n'
            '        check("7 with the storage cleared nothing is left",\n',
        ),
        (
            '        blank = json.loads(json.dumps(saved))\n'
            '        blank["case_interpretation"], blank["interpretations"] = "  ", {t: {k: " " for k in v} for t, v in saved["interpretations"].items()}\n',
            '        blank = json.loads(json.dumps(saved))\n'
            '        blank["signed"] = dict.fromkeys(SIGNED, " ")\n'
            '        blank["case_interpretation"], blank["interpretations"] = "  ", {t: {k: " " for k in v} for t, v in saved["interpretations"].items()}\n',
        ),
        (
            '        check("8 fields that hold spaces only print nothing", told["notes"] == [] and told["texts"]["case"] == seen["empty"]["texts"]["case"], told["notes"])\n',
            '        check("8 fields that hold spaces only print nothing", told["notes"] == [] and told["texts"] == seen["empty"]["texts"], told)\n',
        ),
    ],
    'tools/report_pictures.py': [
        (
            'REASON = "a reason the reader wrote (made up for this picture)"\n'
            '\n',
            'REASON = "a reason the reader wrote (made up for this picture)"\n'
            'WRITTEN = (("diagnosis", "A made-up final diagnosis"), ("reviewer", "a made-up reader"),\n'
            '           ("date", "a made-up date"))\n'
            '\n',
        ),
        (
            '        page.wait_for_timeout(800)\n'
            '        page.pdf(path=str(out_dir / "final.pdf"), format="A4", prefer_css_page_size=True, print_background=True)\n',
            '        page.wait_for_timeout(800)\n'
            '        # what the reader ticks and types on the page itself, made up here\n'
            '        if page.locator(".fr-tools input[data-final-of]").count():\n'
            '            page.check(".fr-tools input[data-final-of]")\n'
            '            page.wait_for_timeout(900)\n'
            '        for name, text in WRITTEN:\n'
            '            page.fill(f\'[data-writes="{name}"]\', text)\n'
            '        page.wait_for_timeout(300)\n'
            '        page.pdf(path=str(out_dir / "final.pdf"), format="A4", prefer_css_page_size=True, print_background=True)\n',
        ),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'report_final_words_v1', '.reportfinalwords.bak', EDITS))
