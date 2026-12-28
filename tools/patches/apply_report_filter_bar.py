#!/usr/bin/env python3
"""
Report: one bar of filters for the tabs Genes and Variants, virtual panels in place of the
groups of genes, and the builder's side of the tablets. Applied once, 28 Dec 2026.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {
    "bin/report_builder/build_report.py": [
        ('''import event_table  # noqa: E402
''',
         '''import event_table  # noqa: E402
import filter_bar  # noqa: E402
'''),
        ('''import service_blocks  # noqa: E402
''',
         '''import service_blocks  # noqa: E402
import service_tablets  # noqa: E402
'''),
        ('''           "js/report_panels.js", "js/report_page.js")
''',
         '''           "js/report_bar.js", "js/report_panels.js", "js/report_page.js")
'''),
        ('''    except gene_findings.FindingError as exc:
        raise BuildError(str(exc)) from exc


''',
         '''    except gene_findings.FindingError as exc:
        raise BuildError(str(exc)) from exc


def tablets_of(cfg):
    """The tablets of the outside services (service_tablets.read), or None."""
    try:
        return service_tablets.read(cfg)
    except service_tablets.TabletError as exc:
        raise BuildError(str(exc)) from exc


def tablet_cells(tid, cfg, table, inputs, tablets, wording, run_state):
    """The columns of service_tablets.py for a table: from the answers file of the case
    and the cells of the table, by the two tables of the blocks and of the tablets."""
    kind = cfg.form_of(tid)["tablets"]
    files = inputs.get(kind, [])
    try:
        blocks = service_blocks.read_blocks(cfg.files["service_blocks"])
        values = service_blocks.read_values(cfg.files["service_values"], blocks)
        answers = service_blocks.read_answers(files[0]) if files else None
        missing = (answers or {}).get("words", {}).get("missing", "")
        made = service_tablets.cells_of(tablets, tid, table, answers, service_blocks.Blocks(blocks, values, missing), cfg.words,
                                        "" if files else why_no_file([kind], cfg, wording, run_state))
    except (service_blocks.BlockError, service_tablets.TabletError) as exc:
        raise BuildError(f"table {tid}: {exc}") from exc
    return {name: [column_store.SCHEME.sub("", c) for c in cells] for name, cells in made.items()}


def bar_of(cfg, groups, entries):
    """The filters above the tables of two tabs (filter_bar.read), or None."""
    try:
        bar = filter_bar.read(cfg)
        if bar is not None:
            filter_bar.check(bar, groups, entries)
        return bar
    except (filter_bar.BarError, report_config.ConfigError) as exc:
        raise BuildError(str(exc)) from exc


'''),
        ('''        # cards, marks, links and buttons read; a grid has no cells.
''',
         '''        # lines, marks, links and buttons read; a grid has no cells.
'''),
        ('''            entry["browser"] = dict(form["browser"], columns=report_config.
                                    browser_columns(form["browser"]))
''',
         '''            of_table = held[tid]["names"]
            told = service_tablets.ADDED[0] in of_table
            entry["browser"] = dict(form["browser"], columns=report_config.browser_columns(form["browser"])
                                    + (list(service_tablets.ADDED[:2]) if told else []),
                                    entries=gene_findings.ENTRIES_COLUMN if gene_findings.ENTRIES_COLUMN in of_table else None,
                                    tablets={"column": service_tablets.ADDED[0], "sort": service_tablets.ADDED[1]} if told else None)
'''),
        ('''                rule_files=None, run_state=None, groups=None):
''',
         '''                rule_files=None, run_state=None, groups=None, tablets=None):
'''),
        ('''    if form["groups_by"] and gene_findings.GROUPS_COLUMN not in table.names:
        rule = form["groups_by"]
''',
         '''    if form["entries_by"] and gene_findings.ENTRIES_COLUMN not in table.names:
        rule = form["entries_by"]
'''),
        ('''            raise BuildError(f"table {tid}: no column {', '.join(lacking)} (groups_by of report_forms.tsv)")
        table.add_column(gene_findings.GROUPS_COLUMN, gene_findings.group_cells(
''',
         '''            raise BuildError(f"table {tid}: no column {', '.join(lacking)} (entries_by of report_forms.tsv)")
        table.add_column(gene_findings.ENTRIES_COLUMN, gene_findings.entry_cells(
'''),
        ('''        added.append(gene_findings.GROUPS_COLUMN)
''',
         '''        added.append(gene_findings.ENTRIES_COLUMN)
    if form["tablets"] and tablets and service_tablets.ADDED[0] not in table.names:
        for name, cells in tablet_cells(tid, cfg, table, inputs, tablets, wording, run_state).items():
            table.add_column(name, cells)
            added.append(name)
'''),
        ('''    groups = panel_groups(cfg, rule_files)
''',
         '''    groups = panel_groups(cfg, rule_files)
    tablets = tablets_of(cfg)
'''),
        ('''                    rule_files, run_state, groups)
''',
         '''                    rule_files, run_state, groups, tablets)
'''),
        ('''    gene_finds = findings_of(cfg, groups, rule_files, held, entries)
''',
         '''    gene_finds = findings_of(cfg, groups, rule_files, held, entries)
    bar = bar_of(cfg, groups, entries)
'''),
        ('''        "gene_groups": None if groups is None else gene_groups.manifest_entry(groups, panel_regions(rule_files)),
''',
         '''        "gene_groups": None if groups is None else gene_groups.manifest_entry(groups, panel_regions(rule_files)),
        "filter_bar": bar, "tablets": None if tablets is None else service_tablets.manifest_entry(tablets),
'''),
    ],
    "bin/report_builder/check_report.py": [
        ('''import service_blocks  # noqa: E402
''',
         '''import service_blocks  # noqa: E402
import service_tablets  # noqa: E402
'''),
        (r'''        rule = cfg.form_of(tid)["groups_by"]
        if rule and gene_findings.GROUPS_COLUMN in (entries[tid].get("added") or []) \
                and table["column"](gene_findings.GROUPS_COLUMN) != gene_findings.group_cells(
''',
         r'''        form, added = cfg.form_of(tid), entries[tid].get("added") or []
        rule = form["entries_by"]
        if rule and gene_findings.ENTRIES_COLUMN in added \
                and table["column"](gene_findings.ENTRIES_COLUMN) != gene_findings.entry_cells(
'''),
        ('''            problems.add(tid, "the groups of its rows are not those of report_gene_groups.tsv")
''',
         '''            problems.add(tid, "the entries of its rows are not those of panel_virtual_panels.tsv")


def check_bar(manifest, cfg, held, problems, inputs, rule_files, wording):
    """The filters above the tables are those of report_filter_bar.tsv; what the outside
    services say of every row, worked out again from their answers, is what stands there."""
    entries = {t["id"]: t for t in manifest.get("tables", [])}
    try:
        if manifest.get("filter_bar") != json.loads(json.dumps(build_report.bar_of(cfg, build_report.panel_groups(cfg, rule_files), entries))):
            problems.add("filters of two tabs", "they are not those of report_filter_bar.tsv")
        tablets, run_state = build_report.tablets_of(cfg), build_report.read_run_state(manifest.get("run_state") or None)
        if manifest.get("tablets") != (None if tablets is None else json.loads(json.dumps(service_tablets.manifest_entry(tablets)))):
            problems.add("tablets of the services", "they are not those of report_tablets.tsv and report_tablet_rules.tsv")
        for tid, table in held.items():
            added = entries[tid].get("added") or []
            if tablets is None or not cfg.form_of(tid)["tablets"] or service_tablets.ADDED[0] not in added:
                continue
            names = [n for n in table["names"] if n not in service_tablets.ADDED]
            again = build_report.tablet_cells(tid, cfg, column_store.table_of(names, {n: table["column"](n) for n in names}, table["rows"]),
                                              inputs, tablets, wording, run_state)
            for name, cells in again.items():
                wrong = sum(a != b for a, b in zip(cells, table["column"](name)))
                if wrong:
                    problems.add(tid, f"{wrong} cells of {name} are not what the answers of the services give")
    except build_report.BuildError as exc:
        problems.add("filters of two tabs", f"they cannot be worked out again: {exc}")
'''),
        ('''    check_findings(manifest, cfg, held, rule_files or {}, problems)
''',
         '''    check_findings(manifest, cfg, held, rule_files or {}, problems)
    check_bar(manifest, cfg, held, problems, inputs, rule_files or {}, wording)
'''),
    ],
    "bin/report_builder/final_report.py": [
        ('''            "changed": changed, "not_chosen": not_chosen, "filters": filters,
''',
         '''            "changed": changed, "not_chosen": not_chosen, "filters": filters,
            "bar": [str(x) for x in ((selection.get("choices") or {}).get("filter_bar") or {}).get("said") or []],
'''),
    ],
    "bin/report_builder/final_sheet.py": [
        ('''        told_of = [f"{f['title']}: {', '.join(f['changed'])}" for f in model["filters"] if f["changed"]]
''',
         '''        told_of = [f"{f['title']}: {', '.join(f['changed'])}" for f in model["filters"] if f["changed"]]
        if model.get("bar"):
            told_of.insert(0, f"{word('filters_of_two_tabs')}: {', '.join(model['bar'])}")
'''),
    ],
    "bin/report_builder/gene_findings.py": [
        ('''The table also gives the column gene_groups (rule groups_by of report_forms.tsv): the
groups of the entries of a row, for the filter of a table.
''',
         '''The table also gives the column panel_entries (rule entries_by of report_forms.tsv): the
entries of the panel a row of a table belongs to, for the filters above it.
'''),
        ('''GROUPS_COLUMN, GROUPS_JOIN, NO_GROUP = "gene_groups", ";", "no entry of the panel"
''',
         '''ENTRIES_COLUMN, ENTRIES_JOIN, NO_ENTRY = "panel_entries", ";", "none"
'''),
        ('''def group_cells(groups, regions, rule, table, words):
    """The cells of the column gene_groups: the groups of the entries of each row, in
    the order of the groups."""
''',
         '''def entry_cells(groups, regions, rule, table, words):
    """The cells of the column panel_entries: the entries of the panel each row belongs
    to."""
'''),
        ('''    names = [g["name"] for g in groups["groups"]] if groups else []
''',
         ''''''),
        ('''        held = {g for n in here for g in groups["genes"][n]["groups"]}
        out.append(GROUPS_JOIN.join(names[g] for g in sorted(held)) if held else NO_GROUP)
''',
         '''        out.append(ENTRIES_JOIN.join(here) if here else NO_ENTRY)
'''),
    ],
    "bin/report_builder/gene_groups.py": [
        ('''The purposes of the entries of a panel, and the genes whose change of copy number
the report highlights.
''',
         '''The virtual panels of the entries of a panel and what each is on it for, and the
genes whose change of copy number the report highlights.
'''),
        ('''  report_gene_groups.tsv        one row for each entry of the panel: its groups and
                                which change of its copies is highlighted
  report_gene_group_notes.tsv   the groups: their order and their words
  report_therapy_markers.tsv    what is known of the genes of a group
''',
         '''  panel_virtual_panels.tsv      one row for each entry of the panel: its virtual
                                panels and its uses
  report_gene_groups.tsv        one row for each entry of the panel: which change of
                                its copies is highlighted
  report_gene_group_notes.tsv   the virtual panels and the uses: their order and words
  report_therapy_markers.tsv    what is known of the genes of a virtual panel
'''),
        ('''FILES = {"groups": "report_gene_groups.tsv", "notes": "report_gene_group_notes.tsv", "markers": "report_therapy_markers.tsv"}
COLUMNS = ["gene", "groups", "highlight", "highlight_basis"]
NOTE_COLUMNS = ["group", "order", "dots", "note"]
''',
         '''FILES = {"groups": "report_gene_groups.tsv", "panels": "panel_virtual_panels.tsv", "notes": "report_gene_group_notes.tsv", "markers": "report_therapy_markers.tsv"}
COLUMNS = ["gene", "highlight", "highlight_basis"]
PANEL_COLUMNS = ["gene", "virtual_panels", "used_for"]
NOTE_COLUMNS = ["list", "group", "order", "note"]
LISTS = ("panel", "use")
'''),
        ('''    """{groups: [{name, note, dots}], genes: {gene: {groups, highlight, basis}},
    markers: [...]}, or None where the folder of assets has no such table."""
''',
         '''    """{groups: [{name, note}], uses: [{name, note}], genes: {gene: {groups, uses,
    highlight, basis}}, markers: [...]}, or None where the folder of assets has no such table."""
'''),
        ('''    groups = [{"name": r["group"], "note": r["note"], "dots": r["dots"] == "yes"} for r in notes]
    names = [g["name"] for g in groups]
    if len(set(names)) != len(names):
        raise GroupError(f"{FILES['notes']}: a group is listed twice")
''',
         '''    if [r for r in notes if r["list"] not in LISTS]:
        raise GroupError(f"{FILES['notes']}: list is {' or '.join(LISTS)}")
    groups, uses = ([{"name": r["group"], "note": r["note"]} for r in notes if r["list"] == which] for which in LISTS)
    names, used = [g["name"] for g in groups], [u["name"] for u in uses]
    if len(set(names)) != len(names) or len(set(used)) != len(used):
        raise GroupError(f"{FILES['notes']}: a group is listed twice")
    belongs = {}
    for row in report_config.read_asset(paths["panels"], PANEL_COLUMNS):
        where = f"{FILES['panels']}, {row['gene']}"
        held, use = ([t.strip() for t in row[c].split("|")] for c in PANEL_COLUMNS[1:])
        if row["gene"] in belongs:
            raise GroupError(f"{where}: listed twice")
        if [g for g in held if g not in names] or [u for u in use if u not in used]:
            raise GroupError(f"{where}: the virtual panels and the uses are rows of {FILES['notes']}")
        belongs[row["gene"]] = {"groups": sorted(names.index(g) for g in held), "uses": sorted(used.index(u) for u in use)}
'''),
        ('''        held = [g.strip() for g in row["groups"].split("|")]
''',
         ''''''),
        ('''        if [g for g in held if g not in names] or [m for m in marks if m not in STATES]:
            raise GroupError(f"{where}: the groups are rows of {FILES['notes']}, and highlight is loss, gain, loss|gain or none")
        genes[row["gene"]] = {"groups": [names.index(g) for g in held], "highlight": marks, "basis": row["highlight_basis"]}
''',
         '''        if [m for m in marks if m not in STATES]:
            raise GroupError(f"{where}: highlight is loss, gain, loss|gain or none")
        if row["gene"] not in belongs:
            raise GroupError(f"{where}: no row of {FILES['panels']}")
        genes[row["gene"]] = dict(belongs.pop(row["gene"]), highlight=marks, basis=row["highlight_basis"])
    if belongs:
        raise GroupError(f"{FILES['panels']}, {sorted(belongs)[0]}: no row of {FILES['groups']}")
'''),
        ('''        if row["gene"] not in genes or row["group"] not in names or names.index(row["group"]) not in genes[row["gene"]]["groups"]:
            raise GroupError(f"{FILES['markers']}, {row['gene']}: a gene of {FILES['groups']} that is in the group {row['group']}")
''',
         '''        if row["gene"] not in genes or row["group"] not in names:
            raise GroupError(f"{FILES['markers']}, {row['gene']}: a gene of {FILES['groups']}, and a virtual panel of {FILES['notes']}")
'''),
        ('''    return {"groups": groups, "genes": genes, "markers": markers}
''',
         '''    return {"groups": groups, "uses": uses, "genes": genes, "markers": markers}
'''),
        ('''    region, its groups and its marks, and the markers."""
''',
         '''    region, its virtual panels, its uses and its marks, and the markers."""
'''),
        ('''    return {"groups": held["groups"], "markers": held["markers"], "genes": [
        {"gene": gene, "regions": where.get(gene, []), "groups": row["groups"], "highlight": row["highlight"], "basis": row["basis"]}
''',
         '''    return {"groups": held["groups"], "uses": held["uses"], "markers": held["markers"], "genes": [
        {"gene": gene, "regions": where.get(gene, []), "groups": row["groups"], "uses": row["uses"], "highlight": row["highlight"], "basis": row["basis"]}
'''),
    ],
    "bin/report_builder/report_config.py": [
        ('''  groups_by     COLUMN|COLUMN or COLUMN: the table gets the column gene_groups,
                the groups (report_gene_groups.tsv) of the entries of the
''',
         '''  tablets       KIND: the table gets the columns of service_tablets.py, what the
                outside services say of each row, from the answers file of that
                kind and from its own cells
  entries_by    COLUMN|COLUMN or COLUMN: the table gets the column panel_entries,
                the entries of the panel (panel_virtual_panels.tsv) of the
'''),
        ('''A table shown as a browser (shape browser) has one card per row, a panel
of filters, a menu of sorts and three states per row. Its rules:
''',
         '''A table shown as a browser (shape browser) has one line per row, headings
that sort, a panel of filters and three states per row; a click on a line
opens the whole record. Its rules:
'''),
        ('''  sort:N        one entry of the menu of sorts: `Label; column:asc,
                column:desc`, or `Label; none` for the order of the file.
                The starting sort of the table is one of them
  card_title    the column a card shows first, in bold
  card_subtitle the column beside it; card_badge the column drawn as a
                badge after it (its look from report_value_styles.tsv)
  card_main     COLUMN|COLUMN: the second line of a card shows the first of
                these that states something
''',
         '''  sort:N        the words for a sort where the report states the sort in
                force: `Label; column:asc, column:desc`, or `Label; none` for
                the order of the file. The starting sort of the table is one
                of them
  card_title    the column a line shows first, in bold
  card_subtitle the column after the change (its words from
                report_value_styles.tsv)
  card_main     COLUMN|COLUMN: the change, the first of these that states
                something
'''),
        ('''                change, after it on the same line
  card_line     `Label; COLUMN|COLUMN; words`: the third line, the cells
                that state something after the label, or the words where
                none does
  card_measure:N  wording with {COLUMN}: one entry at the side of a card,
                left out where a column of it states nothing
  card_page     the link column whose page a card opens
  mark:NAME     a badge: `places; label; style; condition`. places are
                head, foot or the name of a cell of an excluded row,
''',
         '''                change, in the opened record
  card_line     `Label; COLUMN|COLUMN; words`: a line of the opened record,
                the cells that state something after the label, or the words
                where none does
  card_measure:N  `Heading; wording` with {COLUMN}, or {COLUMN+COLUMN} for
                the sum of two: one column of the line, sorted by the first
                column it names
  card_page     the link column whose page the opened record links
  mark:NAME     a badge: `places; label; style; condition`. places are line,
                record (each stands there with what it means whatever its
                places are) or the name of a cell of an excluded row,
'''),
        ('''              "file_links", "report_columns", "findings", "excluded_columns", "groups_by")
''',
         '''              "file_links", "report_columns", "findings", "excluded_columns", "entries_by", "tablets")
'''),
        ('''MARK_PLACES = ("head", "foot")
''',
         '''MARK_PLACES = ("line", "record")
'''),
        ('''BROWSER_LABELS = ("without", "filters", "sort_by", "ticks_all", "ticks_none",
''',
         '''BROWSER_LABELS = ("without", "filters", "ticks_all", "ticks_none",
'''),
        ('''        names = placeholders(value)
''',
         '''        heading, wording = parts(rule, value, 2)
        names = [part for name in placeholders(wording) for part in name.split("+")]
'''),
        ('''            raise ConfigError(f"{where}, {rule}: a wording with a {{COLUMN}}, not "
''',
         '''            raise ConfigError(f"{where}, {rule}: `Heading; wording` with a {{COLUMN}}, not "
'''),
        ('''            "wording": value.strip(),
            "columns": [column_name(n, f"{where}, {rule}") for n in names]})
''',
         '''            "heading": heading, "wording": wording,
            "columns": list(dict.fromkeys(column_name(n, f"{where}, {rule}") for n in names))})
'''),
        ('''                "blocks": None, "index_of": None, "changes_of": None, "drivers_of": None, "groups_by": None, "file_links": None, "report_columns": None,
''',
         '''                "blocks": None, "index_of": None, "changes_of": None, "drivers_of": None, "entries_by": None, "tablets": None, "file_links": None, "report_columns": None,
'''),
        ('''            "detail": [], "choice": None, "follows": None, "pictures": None,
            "blocks": None, "index_of": None, "changes_of": None, "drivers_of": None, "groups_by": None, "file_links": None, "report_columns": None,
''',
         '''            "detail": [], "choice": None, "follows": None, "pictures": None,
            "blocks": None, "index_of": None, "changes_of": None, "drivers_of": None, "entries_by": None, "tablets": None, "file_links": None, "report_columns": None,
'''),
        ('''        if "groups_by" in of:
            named, _or, region = of["groups_by"].partition(" or ")
''',
         '''        if "entries_by" in of:
            named, _or, region = of["entries_by"].partition(" or ")
'''),
        ('''                raise ConfigError(f"{where}: groups_by is a rule of a table read from files")
            form["groups_by"] = {"genes": column_names(named, f"{where}, groups_by"),
                                 "region": column_name(region, f"{where}, groups_by") if region else None}
''',
         '''                raise ConfigError(f"{where}: entries_by is a rule of a table read from files")
            form["entries_by"] = {"genes": column_names(named, f"{where}, entries_by"),
                                  "region": column_name(region, f"{where}, entries_by") if region else None}
        if "tablets" in of:
            if made or of["tablets"] not in self.inputs:
                raise ConfigError(f"{where}: tablets is a kind of report_inputs.tsv, and a rule of a table read from files")
            form["tablets"] = of["tablets"]
'''),
        ('''                                  f"{', '.join(stray)}: head, foot or a cell of "
''',
         '''                                  f"{', '.join(stray)}: line, record or a cell of "
'''),
    ],
    "bin/report_builder/tab_parts.py": [
        ('''PANELS = ("genome", "chromosome", "gene", "circle", "event", "cards", "gaps", "genes", "drugs", "record")
''',
         '''PANELS = ("genome", "chromosome", "gene", "circle", "event", "cards", "gaps", "genes", "drugs", "filters", "record")
'''),
    ],
    "bin/report_builder/templates/index.html.j2": [
        ('''<script src="assets/js/report_drawings.js"></script>
''',
         '''<script src="assets/js/report_drawings.js"></script>
<script src="assets/js/report_bar.js"></script>
'''),
    ],
    "workflows/al_awgs.nf": [
        ('''                               'gene_findings', 'drug_groups',
''',
         '''                               'gene_findings', 'drug_groups',
                               'filter_bar', 'tablets', 'tablet_rules',
'''),
        ('''        file("${projectDir}/assets/report_${name}.tsv", checkIfExists: true) }
''',
         '''        file("${projectDir}/assets/report_${name}.tsv", checkIfExists: true) } +
        [file("${projectDir}/assets/panel_virtual_panels.tsv", checkIfExists: true)]
'''),
    ],
    "bin/igv_table_pages.py": [
        ('''def choose(table, spec, words, table_view, max_rows, also=()):
''',
         '''def choose(table, spec, words, table_view, max_rows, also=(), later=()):
'''),
        ('''    condition adds to them, how many rows the table has)."""
    view_columns = set(spec["default_filters"]) | {s["column"] for s in spec["default_sort"]}
''',
         '''    condition adds to them, how many rows the table has). `later` are the
    columns the report adds to the table once the pages are drawn: the rows
    are not sorted by them here."""
    sort = [s for s in spec["default_sort"] if s["column"] not in later]
    view_columns = set(spec["default_filters"]) | {s["column"] for s in sort}
'''),
        ('''                                                  "sort": spec["default_sort"]}, words))
''',
         '''                                                  "sort": sort}, words))
'''),
        (r'''                                                   "sort": spec["default_sort"]}, words)) \
            if spec["default_sort"] else list(range(table.rows))
''',
         r'''                                                   "sort": sort}, words)) \
            if sort else list(range(table.rows))
'''),
        ('''                table, spec, cfg.words, table_view, args.max_rows, also)
''',
         '''                table, spec, cfg.words, table_view, args.max_rows, also,
                build_report.service_tablets.ADDED)
'''),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "the filter bar and the tablets, builder", ".the filter bar and the tablets, builder.bak", EDITS))
