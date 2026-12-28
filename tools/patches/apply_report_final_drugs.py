#!/usr/bin/env python3
"""
Part F of docs/layout_drawing/v4/WORK.md: four columns, two groups, plain words, and a class of alleles the engine reads is no longer said to be missing
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {
    "bin/pgx_entries.py": [
        ('''  sentence. Two entries that share a row (A+B) take it when both have its phenotype.
''',
         '''  sentence. It never says more than was read: where an allele class of the table of pending
  classes was not read, the sentence holds for the alleles read, and the class is named.
  The engine reads such a class where assets/pgx_entry_rules.tsv names its position
  (class_read_at) and that position had a call; then nothing is missing and nothing is said. Two entries that share a row (A+B) take it when both have its phenotype.
'''),
        ('''  phenotype, the row says that one is held back.
''',
         '''  phenotype, the row says that one is held back.

In short, for the final report
  result_short   the genotype and the phenotype in plain words
  result_finding of these the positions with a finding alone
  meaning_short  one sentence on the drug. An entry of the engine: the column short of the
                 table of meanings, else the sentence itself. An entry read at named
                 positions: the row whose phenotype is the state of the entry; for a finding
                 else the column short of the row "any"; else what the source reports of
                 the alleles found, with the words of assets/pgx_entry_words.tsv. Sources,
                 counts and levels stay in the detail.
'''),
        ('''__version__ = "0.4.0"
SINGLE, NO_CALLER, NOT_READ = "single base", "no caller", "not read"
ANY, EMPTY, NOT_STATED = "any", ".", "not stated"
''',
         r'''__version__ = "0.5.0"
SINGLE, NO_CALLER, NOT_READ, ENGINE = "single base", "no caller", "not read", "engine"
ANY, EMPTY, NOT_STATED, NONE = "any", ".", "not stated", "none"
READ_AT = "class_read_at "     # before the name of an allele class, in the rules
ONE_BASE = re.compile(r"(\S+) (?:reference|variant) \((\w+)\)")
'''),
        ('''           "reason", "meaning", "meaning_general", "meaning_basis", "read_by", "positions_read", "key_variants", "evidence", "gene_mean_depth", "gene_min_depth",
''',
         '''           "reason", "meaning", "meaning_general", "meaning_basis", "result_short", "result_finding", "meaning_short", "read_by", "positions_read", "key_variants", "evidence", "gene_mean_depth", "gene_min_depth",
'''),
        ('''    return out


''',
         r'''    return out


def in_plain_words(text, words):
    """The text with the words of the engine written as the report writes them."""
    for pair in words["plain_words"].split("|"):
        text = text.replace(*pair.split("="))
    return text


def genotype_in_short(diplotype):
    """A diplotype of one position as its two bases; any other as it stands."""
    found = [ONE_BASE.fullmatch(half) for half in diplotype.split("/")]
    if not all(found) or len({m.group(1) for m in found}) > 1:
        return diplotype
    return f"{found[0].group(1)} {'/'.join(m.group(2) for m in found)}"


def for_the_alleles_read(text, unread, words):
    """The sentence, and which classes of alleles were not read."""
    return words["alleles_read"].format(meaning=text.rstrip("."), alleles="; ".join(IN_BRACKETS.sub("", c) for c in unread)) if unread and text else text


def effects_of(entry_drugs, positions, words):
    """What the sources report of the alleles found, each effect once."""
    said = []
    for p in positions:
        drug = "" if p["drug"].lower() == entry_drugs.lower() else " " + words["short_drug"].format(drug=p["drug"])
        said.append(p["effect"] + drug + ("" if p["population"] == NOT_STATED else " " + words["short_population"].format(population=p["population"])))
    return in_plain_words(" and ".join(dict.fromkeys(said)), words)


def short_of_positions(row, words):
    """One sentence on an entry read at its named positions."""
    if row["state"] == words["finding"]:
        return words["short_finding"].format(effects=effects_of(row["drug_class"], row["carried"], words))
    return words[{words["common"]: "short_common", words["other"]: "short_other", words["no_variant"]: "short_no_variant"}[row["state"]]]


def short_of(row, phenotypes, table, held, both, words):
    """The sentence of the final report."""
    if row["state"] == words["not_assessed"]:
        if row["reporting_class"] == PRESCRIPTIVE:
            return words["established_test"]
        return words["short_no_effect_stated" if row.get("only_unstated") else "short_partly_read" if row.get("shown") else "short_not_assessed"]
    if "carried" in row and row["entry"] not in held:
        # a row for the state itself, or a sentence of the laboratory for a finding
        own, general = table.get((row["entry"], row["state"])), table.get((row["entry"], ANY))
        if own:
            return own["implication"] if own["short"] == NONE else own["short"]
        if row["state"] == words["finding"] and general and general["short"] != NONE:
            return general["short"]
        return short_of_positions(row, words)
    if "carried" not in row and row["reporting_class"] != PRESCRIPTIVE and row["state"] == words["no_variant"] and row["entry"] not in held \
            and not any((row["entry"], p.lower()) in table for p in phenotypes):
        return words["short_normal"]
    short = {key: dict(m, implication=m["implication"] if m["short"] == NONE else m["short"]) for key, m in table.items()}
    if both is not None:
        both = dict(both, implication=both["implication"] if both["short"] == NONE else both["short"])
    return meaning_of(row, phenotypes, short, held, both, words)[0]


'''),
        ('''        row.update(state=words["not_assessed"], result=words["not_assessed"], reason=without_columns(table_row["not_assessed_reason"], table_row), detail=" ".join(notes))
''',
         '''        row.update(state=words["not_assessed"], result=words["not_assessed"], reason=without_columns(table_row["not_assessed_reason"], table_row), detail=" ".join(notes),
                   result_short=words["not_assessed"])
'''),
        ('''    diplotypes = list(dict.fromkeys(d.strip() for d in table_row["diplotype"].split(" OR ")))
''',
         '''    diplotypes = list(dict.fromkeys(d.strip() for d in table_row["diplotype"].split(" OR ")))
    genotype = f" {words['short_or']} ".join(genotype_in_short(d) for d in diplotypes)
'''),
        ('''        row.update(state=words["not_assessed"], result=" OR ".join(diplotypes), reason=words["no_phenotype"], detail=" ".join(notes))
''',
         '''        row.update(state=words["not_assessed"], result=" OR ".join(diplotypes), reason=words["no_phenotype"], detail=" ".join(notes), result_short=genotype, shown=True)
'''),
        ('''               detail=" ".join([" OR ".join(phenotypes) + "."] + phase + notes))
''',
         '''               detail=" ".join([" OR ".join(phenotypes) + "."] + phase + notes),
               result_short=", ".join([genotype, in_plain_words(f" {words['short_or']} ".join(phenotypes).lower(), words)]), result_finding=EMPTY if normal else genotype)
'''),
        ('''    said, shown, open_ = [], [], {}      # open_: {(the sentence, its reason): [position]}
''',
         '''    said, shown, open_ = [], [], {}      # open_: {(the sentence, its reason): [position]}
    genotypes, found = [], []            # of every position read; the positions with a finding
'''),
        ('''        shown.append(f"{p['rsid']} {p['genotype']}" + (f" ({words['common_allele']})" if common else ""))
''',
         '''        genotypes.append(f"{p['rsid']} {p['genotype']}")
        shown.append(genotypes[-1] + (f" ({words['common_allele']})" if common else ""))
'''),
        ('''        carried, usual, other, without = carried + bool(n and not common and not another), usual + bool(common), other + bool(another), without + bool(not n)
''',
         '''        carried, usual, other, without = carried + bool(n and not common and not another), usual + bool(common), other + bool(another), without + bool(not n)
        if n and not common and not another:
            found.append(p)
'''),
        ('''    row.update(state=words[state], result="; ".join(shown) or words["not_assessed"],
''',
         '''    row.update(state=words[state], result="; ".join(shown) or words["not_assessed"],
               result_short="; ".join(genotypes) or words["not_assessed"], result_finding="; ".join(f"{p['rsid']} {p['genotype']}" for p in found) or EMPTY,
               carried=found, shown=bool(shown), only_unstated=bool(open_) and all(key == "no_effect_allele" for key, _why in open_),
'''),
        ('''        known[c["entry"]][c["column"]] = c["text"]


''',
         r'''        known[c["entry"]][c["column"]] = c["text"]


def unread_classes(entry, table_row, pending, positions, rules):
    """The pending allele classes of an entry that the engine did not read. A class whose
    position the rules name is read where that position had a call."""
    out = []
    for allele in pending.get(entry, []):
        rsid = rules.get(READ_AT + allele)
        if rsid and not any(p["entry"] == entry and p["rsid"] == rsid and p["reading"] == ENGINE for p in positions):
            raise calls.PrepError(f"rules: {READ_AT}{allele}: {rsid} is no position the engine reads for {entry}")
        if not rsid or rsid in re.findall(r"\w+", table_row["no_call_positions"]):
            out.append(allele)
    return out


'''),
        ('''    """The rows of the table, in the order of the entries of the panel."""
''',
         '''    """The rows of the table, in the order of the entries of the panel."""
    known = {c for classes in pending.values() for c in classes}
    wrong = [key for key in rules if key.startswith(READ_AT) and key.removeprefix(READ_AT) not in known]
    if wrong:
        raise calls.PrepError(f"rules: {', '.join(wrong)}: no such class in the table of pending classes")
'''),
        ('''    rows, found = [], {}
''',
         '''    rows, found, unread = [], {}, {}
'''),
        ('''            phenotypes = engine_row(row, t, pending.get(name, []), words)
''',
         '''            unread[name] = unread_classes(name, t, pending, positions, rules)
            phenotypes = engine_row(row, t, unread[name], words)
'''),
        ('''                       reason=" ".join(listed) or words["no_position"])
''',
         '''                       reason=" ".join(listed) or words["no_position"], result_short=words["not_assessed"])
'''),
        ('''        row["meaning"], row["meaning_general"], row["meaning_basis"] = meaning_of(row, found[row["entry"]], meanings, held, both, words)
''',
         '''        row["meaning"], row["meaning_general"], row["meaning_basis"] = meaning_of(row, found[row["entry"]], meanings, held, both, words)
        row["meaning_short"] = short_of(row, found[row["entry"]], meanings, held, both, words)
        if row["state"] != words["not_assessed"]:
            for column in ("meaning", "meaning_short"):
                row[column] = for_the_alleles_read(row[column], unread.get(row["entry"]), words)
'''),
        ('''        implications = calls.read_tsv(args.implications, ("entry", "phenotype", "implication", "basis", "printed", "why"))
''',
         '''        implications = calls.read_tsv(args.implications, ("entry", "phenotype", "implication", "short", "basis", "printed", "why"))
'''),
        ('''        table_rows = {r["entry"]: r for r in calls.read_tsv(args.table, ("entry", "row_type", "diplotype", "phenotype", "not_assessed_reason")) if r["row_type"] == "entry"}
''',
         '''        table_rows = {r["entry"]: r for r in calls.read_tsv(args.table, ("entry", "row_type", "diplotype", "phenotype", "not_assessed_reason", "no_call_positions")) if r["row_type"] == "entry"}
'''),
    ],
    "bin/report_builder/assets/css/final_report.css": [
        ('''.fr-part[data-part="drugs"] th:nth-child(2) { width: 24mm; }
''',
         '''.fr-part[data-part="drugs"] thead th:nth-child(1) { width: 13%; }
.fr-part[data-part="drugs"] thead th:nth-child(2) { width: 18%; }
.fr-part[data-part="drugs"] thead th:nth-child(3) { width: 25%; }
.fr-table tr.fr-group th { text-align: left; font-weight: 700; padding-top: 7pt; }
'''),
    ],
    "bin/report_builder/assets/js/report_sheet.js": [
        ('''        body.split("/").some(function (name, n, names) {
''',
         '''        body.split("/").some(function (name, n, names) {
          if (name.charAt(0) === '"') { text = name.replace(/"/g, ""); return true; }   /* words of its own, where no column before states anything */
'''),
        ('''    /* ---- the tables of the findings */
''',
         '''    /* ---- the tables of the findings */
    /* The lines of a part in the reader's order, under the heading of their group. */
    function grouped(part, columns, lines, met) {
      var groups = cells[part.tables[0].table].group || [];
      if (!groups.length) { return inOrder(part.id, lines); }
      return groups.reduce(function (out, group, n) {
        var mine = inOrder(part.id, lines.filter(function (l) { return met[l[0]] === n; }));
        return mine.length ? out.concat([["tr", { "class": "fr-group" }, [text("group:" + part.id + ":" + group.heading, "th", { colspan: String(columns), scope: "colgroup", title: group.about }, [group.heading])]]], mine) : out;
      }, []);
    }
'''),
        ('''        var columns = cells[part.tables[0].table].row, rows = [];
        listed.forEach(function (x) {
          take(x.table, x.row);
''',
         '''        var columns = cells[part.tables[0].table].row, rows = [], metGroup = {};
        listed.forEach(function (x) {
          take(x.table, x.row);
          /* the first group whose condition the row meets, else the last */
          var groups = cells[x.table].group || [], met = groups.findIndex(function (g) { return Object.keys(g.filters).every(function (c) { return E.cellPasses(g.filters[c], x.get(c) || ""); }); });
          metGroup[x.table + "|" + x.row.key] = met < 0 ? groups.length - 1 : met;
'''),
        ('''          ["tbody", { "data-rows": part.id }, inOrder(part.id, rows)]]]].concat(follows(part.tables.map(function (t) { return t.table; })));
''',
         '''          ["tbody", { "data-rows": part.id }, grouped(part, columns.length, rows, metGroup)]]]].concat(follows(part.tables.map(function (t) { return t.table; })));
'''),
    ],
    "bin/report_builder/final_sheet.py": [
        ('''PARTS = ("row", "summary", "beside", "under")
''',
         '''PARTS = ("row", "summary", "beside", "under", "group")
'''),
        ('''        out += [n.rstrip("#") for n in re.split(r"[/+]", inside.partition(":")[0])]
''',
         '''        out += [n.rstrip("#") for n in re.split(r"[/+]", inside.partition(":")[0]) if not n.startswith('"')]
'''),
        ('''            raise SheetError(f"{where}: a table of report_tables.tsv, and a part of {', '.join(PARTS)}")
''',
         '''            raise SheetError(f"{where}: a table of report_tables.tsv, and a part of {', '.join(PARTS)}")
        if row["part"] == "group":
            filters = report_config.parse_filter(row["said"], where)
            needed.setdefault(row["table"], []).extend(filters)
            cells.setdefault(row["table"], {}).setdefault("group", []).append({"order": report_config.whole(row["order"], f"{where}, order"), "heading": row["heading"], "about": row["about"], "filters": filters})
            continue
'''),
        ('''            raise SheetError(f"{SECTIONS_FILE}, {section['id']}: its tables have not the same headings in {CELLS_FILE}")
''',
         '''            raise SheetError(f"{SECTIONS_FILE}, {section['id']}: its tables have not the same headings in {CELLS_FILE}")
        if section["kind"] == "table" and len({tuple(g["heading"] for g in cells.get(t["table"], {}).get("group") or []) for t in section["tables"]}) > 1:
            raise SheetError(f"{SECTIONS_FILE}, {section['id']}: its tables have not the same groups in {CELLS_FILE}")
'''),
        ('''            for n, name in enumerate(names):
''',
         '''            for n, name in enumerate(names):
                if name.startswith('"'):      # words of its own, where no column before states anything
                    text = name.strip('"')
                    break
'''),
        ('''        return [line for key in arranged([key for key, _lines in groups], order["rows"].get(name)) for line in held[key]]

''',
         '''        return [line for key in arranged([key for key, _lines in groups], order["rows"].get(name)) for line in held[key]]

    def grouped(part, columns, lines, met):
        """The lines of a part in the reader's order, under the heading of their group."""
        groups = cells[part["tables"][0]["table"]].get("group") or []
        out = [] if groups else in_order(part["id"], lines)
        for n, group in enumerate(groups):
            mine = in_order(part["id"], [(key, line) for key, line in lines if met[key] == n])
            if mine:
                out += [["tr", {"class": "fr-group"}, [text(f"group:{part['id']}:{group['heading']}", "th", {"colspan": str(columns), "scope": "colgroup", "title": group["about"]}, [group["heading"]])]]] + mine
        return out

'''),
        ('''            lines = []
            for table, row, get in listed:
                taken.add((table, row["key"]))
''',
         '''            lines, met_group = [], {}
            for table, row, get in listed:
                taken.add((table, row["key"]))
                # the first group whose condition the row meets, else the last
                groups = cells[table].get("group") or []
                met_group[f"{table}|{row['key']}"] = next((n for n, g in enumerate(groups) if all(table_view.passes(f, get(c) or "") for c, f in g["filters"].items())), len(groups) - 1)
'''),
        ('''                ["tbody", {"data-rows": part["id"]}, in_order(part["id"], lines)]]]] + follows([t["table"] for t in part["tables"]])
''',
         '''                ["tbody", {"data-rows": part["id"]}, grouped(part, len(columns), lines, met_group)]]]] + follows([t["table"] for t in part["tables"]])
'''),
    ],
    "tools/make_report_example.py": [
        ('''    ("MADEUP_PGX_10", "any", "Made-up former sentence that is not printed.", "no"),
)
''',
         '''    ("MADEUP_PGX_10", "any", "Made-up former sentence that is not printed.", "no"),
)
PGX_SHORT = {("MADEUP_PGX_4", "made-up poor function"): "Another made-up drug."}      # the sentence of the final report
'''),
        ('''    names = [e[0] for e in PGX_ENTRIES]
''',
         '''    names = [e[0] for e in PGX_ENTRIES]
    # the rules of the repository without the classes of its own panel
    (scratch / "entry_rules.tsv").write_text("".join(line for line in (assets / "pgx_entry_rules.tsv").read_text().splitlines(True) if not line.startswith("class_read_at ")))
'''),
        ('''    write_table(scratch / "meaning.tsv", "entry phenotype implication basis printed why".split(),
                [dict(entry=e, phenotype=p, implication=s, basis="made-up basis", printed=y, why="none" if y == "yes" else "a made-up decision") for e, p, s, y in PGX_MEANING]
                + [dict(entry=n, phenotype="any", implication=f"Made-up general sentence of {n}.", basis="made-up basis", printed="yes", why="none") for n in names])
''',
         '''    write_table(scratch / "meaning.tsv", "entry phenotype implication short basis printed why".split(),
                [dict(entry=e, phenotype=p, implication=s, short=PGX_SHORT.get((e, p), "none"), basis="made-up basis", printed=y, why="none" if y == "yes" else "a made-up decision") for e, p, s, y in PGX_MEANING]
                + [dict(entry=n, phenotype="any", implication=f"Made-up general sentence of {n}.", short="none", basis="made-up basis", printed="yes", why="none") for n in names])
'''),
        ('''         "--pending-table", str(here / "pgx_pending.tsv"), "--rules-table", str(assets / "pgx_rules.tsv"), "--entry-rules", str(assets / "pgx_entry_rules.tsv"),
''',
         '''         "--pending-table", str(here / "pgx_pending.tsv"), "--rules-table", str(assets / "pgx_rules.tsv"), "--entry-rules", str(here / "entry_rules.tsv"),
'''),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "pharmacogenomics in the final report", ".pharmacogenomics in the final report.bak", EDITS))
