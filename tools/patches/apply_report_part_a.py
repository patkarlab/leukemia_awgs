#!/usr/bin/env python3
"""
Corrections of the report after its second drawing.

A change inside a gene is highlighted only where a junction ends at both of its
edges and it covers an exon of that gene (rule highlight_exon_needed). A line of
the diagnostic summary whose included rows do not meet its condition says so. A
table can carry words that are printed beside its rows, and a card words under
its title: the statement of use of what another tool made.
"""

import sys

import patchlib

EDITS = {
    'bin/report_builder/change_table.py': [
        (
            'oncogene that is gained.\n',
            'oncogene that is gained. gene_exons are the exons of that gene alone, in the\n'
            'transcript the report draws; a region can hold more genes than one.\n',
        ),
        ('"reading", "exons", "iscn_karyotype",', '"reading", "exons", "gene_exons", "iscn_karyotype",'),
        ('                exons="not applicable", iscn_karyotype=', '                exons="not applicable", gene_exons="not applicable", iscn_karyotype='),
        (
            'def gene_rows(held, groups=None) -> list:\n',
            'def exons_of(gene, genes, exons) -> str:\n'
            '    """The exons a segment covers of one gene: `exons` holds one part for each\n'
            '    transcript of the region, in the order of `genes`."""\n'
            '    held = dict(zip(genes.split(";"), exons.split(";")))\n'
            '    return held.get(gene, NONE)\n'
            '\n'
            '\n'
            'def gene_rows(held, groups=None) -> list:\n',
        ),
        (
            'gene=gene, reading=reading, exons=exons, iscn_karyotype=',
            'gene=gene, reading=reading, exons=exons,\n'
            '            gene_exons=exons_of(gene, cells["transcript_gene"][r], exons), iscn_karyotype=',
        ),
    ],
    'bin/report_builder/drawings.py': [
        (
            '            elif name not in ("orientation_columns", "hg38_part", "junction_both", "x_chromosome"):\n',
            '            elif name == "highlight_exon_needed":\n'
            '                if value not in ("yes", "no"):\n'
            '                    raise DrawingError(f"{RULES_FILE}, {name}: yes or no, not {value!r}")\n'
            '            elif name not in ("orientation_columns", "hg38_part", "junction_both", "x_chromosome"):\n',
        ),
        ('"junction_both", "x_chromosome") if n not in out]', '"junction_both", "highlight_exon_needed", "x_chromosome") if n not in out]'),
    ],
    'bin/report_builder/assets/js/report_panels.js': [
        (
            'states = Object.keys(styles.state || {});',
            'states = Object.keys(styles.state || {}).sort(function (a, b) { return styles.state[a].rank - styles.state[b].rank; });',
        ),
        ('"gene", "reading", "exons", "start", "end"];', '"gene", "reading", "gene_exons", "start", "end"];'),
        (
            '     * junction at both edges first. One without is quiet: it is not highlighted,\n'
            '     * and stands in the lines only when the reader opens them. */\n',
            '     * junction at both edges and an exon of the gene first. One without is quiet:\n'
            '     * it is not highlighted, and stands in the lines only when the reader opens them. */\n',
        ),
        (
            'exons = column(CHANGES, "exons").cell(r), copies = column(CHANGES, "copies").cell(r), both = column(CHANGES, "junction").cell(r) === rules.junction_both;\n'
            '          (both ? out : late).push(',
            'exons = column(CHANGES, "gene_exons").cell(r), copies = column(CHANGES, "copies").cell(r), both = column(CHANGES, "junction").cell(r) === rules.junction_both;\n'
            '          var loud = both && (rules.highlight_exon_needed !== "yes" || !(P.isWord(exons) || exons === "none"));\n'
            '          (loud ? out : late).push(',
        ),
        ('more: both ? words.with_junction : "", quiet: !both });\n', 'more: both ? words.with_junction : "", quiet: !loud });\n'),
        (
            'if (stated(e.reason) && !e.reason.split("; ").some(function (t) { return e.detail.indexOf(t) >= 0; })) { out.push(folded(e.reason)); }\n',
            'if (stated(e.reason)) { out.push(folded(e.reason)); }\n',
        ),
        (
            '        if (!rows.length) { box.appendChild(el("p", { class: "text-muted", text: card.none })); }\n',
            '        if (card.note) { box.appendChild(el("p", { class: "cr-small cr-use", text: card.note })); }\n'
            '        if (!rows.length) { box.appendChild(el("p", { class: "text-muted", text: card.none })); }\n',
        ),
    ],
    'bin/report_builder/tab_parts.py': [
        ('"most", "none", "also", "also_where"]\n', '"most", "none", "also", "also_where", "note"]\n'),
        ('                    "also": "" if row["also"]', '                    "note": "" if row["note"].strip() == report_config.NONE else row["note"],\n                    "also": "" if row["also"]'),
    ],
    'bin/report_builder/final_sheet.py': [
        ('SECTION_COLUMNS = ["section", "order", "kind", "title", "tables", "empty", "about"]\n',
         'SECTION_COLUMNS = ["section", "order", "kind", "title", "tables", "empty", "below", "none_met", "about"]\n'),
        ('PARTS = ("row", "summary")\n', 'PARTS = ("row", "summary", "beside")\n'),
        (
            '                         "kind": row["kind"], "title": row["title"], "tables": held, "empty": row["empty"] == "yes"})\n',
            '                         "kind": row["kind"], "title": row["title"], "tables": held, "empty": row["empty"] == "yes",\n'
            '                         "below": "" if row["below"] == report_config.NONE else row["below"],\n'
            '                         "none_met": "" if row["none_met"] == report_config.NONE else row["none_met"]})\n',
        ),
        (
            '        raise SheetError(f"{SECTIONS_FILE}: a part is named twice")\n',
            '        raise SheetError(f"{SECTIONS_FILE}: a part is named twice")\n'
            '    for s in sections:\n'
            '        if bool(s["below"]) != bool(s["none_met"]) or s["below"] and s["below"] not in {o["id"] for o in sections if o["kind"] == "table"}:\n'
            '            raise SheetError(f"{SECTIONS_FILE}, {s[\'id\']}: below names a part of the kind table, and none_met what is said")\n',
        ),
        (
            '["td", {}, joined(listed, "; ") if listed else [word("final_none")]]]])\n',
            '["td", {}, joined(listed, "; ") if listed else [none_of(part)]]]])\n',
        ),
        (
            '    def nodes(table, which, n, get):\n',
            '    def none_of(part):\n'
            '        """What a line without a row says: rows are included below, or none is."""\n'
            '        below = [p for p in parts if part["below"] and p["id"] == part["below"]]\n'
            '        return part["none_met"] if below and rows_of(below[0]) else word("final_none")\n'
            '\n'
            '    def beside(table):\n'
            '        return [["p", {"class": "fr-small", "data-beside": table}, cell_nodes(c["pieces"], lambda _n: None, {}, words)]\n'
            '                for c in (cells.get(table) or {}).get("beside") or []]\n'
            '\n'
            '    def nodes(table, which, n, get):\n',
        ),
        (
            '        rest += [["h3", {}, [section["title"]]], ["table", {"class": "fr-table fr-wide"}, [\n',
            '        rest += [["h3", {}, [section["title"]]]] + beside(section["table"]) + [["table", {"class": "fr-table fr-wide"}, [\n',
        ),
    ],
    'bin/report_builder/assets/js/report_sheet.js': [
        ('listed.length ? joined(listed, "; ") : [word("final_none")]]]]);\n', 'listed.length ? joined(listed, "; ") : [noneOf(part)]]]]);\n'),
        (
            '    var lines = [];\n    parts.forEach(function (part) {\n      if (part.kind !== "summary") { return; }\n',
            '    /* What a line without a row says: rows are included below, or none is. */\n'
            '    function noneOf(part) {\n'
            '      var below = parts.filter(function (p) { return part.below && p.id === part.below; });\n'
            '      return below.length && rowsOf(below[0]).length ? part.none_met : word("final_none");\n'
            '    }\n'
            '    function beside(table) {\n'
            '      return ((cells[table] || {}).beside || []).map(function (c) {\n'
            '        return ["p", { "class": "fr-small", "data-beside": table }, cellNodes(c.pieces, function () { return null; }, {}, isWord)];\n'
            '      });\n'
            '    }\n'
            '    var lines = [];\n    parts.forEach(function (part) {\n      if (part.kind !== "summary") { return; }\n',
        ),
        (
            '      rest = rest.concat([["h3", {}, [section.title]], ["table", { "class": "fr-table fr-wide" }, [\n',
            '      rest = rest.concat([["h3", {}, [section.title]]], beside(section.table), [["table", { "class": "fr-table fr-wide" }, [\n',
        ),
    ],
    'assets/report_case_cards.tsv': [
        (
            '#          meet also_where; left out where none does. none: no such line.\n',
            '#          meet also_where; left out where none does. none: no such line.\n'
            '# note     words under the title, whatever the card holds. none: no such words.\n',
        ),
        (
            'card\torder\tside\ttitle\ttable\twhere\tcolumns\tmost\tnone\talso\talso_where\n'
            'events\t1\tleft\tRearrangements\trearrangement_events\tnone\tevent_name=Event|sv_type=Type|support_molecules=Molecules|support_reads=Reads|callers_n=Callers|nanomonsv_state=nanomonsv\t6\tNo event is in the starting view.\tnone\tnone\n'
            'variants\t2\tleft\tSmall variants\tvariants_pass\tnone\tGene=Gene|VV_HGVSp=Protein change|VAF_pct=Allele fraction, %|ALT_COUNT=Reads|OncoVI_Classification=OncoVI|ClinVar=ClinVar\t6\tNo variant is in the starting view.\tnone\tnone\n'
            'methylation\t1\tright\tMethylation class\tmethylation_classifiers\tnone\tclass_call=Class|addon=Classifier|call_score=Score|tool_quality_check=Quality gate\t6\tNo methylation classifier ran.\tnone\tnone\n'
            'germline\t2\tright\tGermline candidates\tgermline_candidates\tnone\tGene=Gene|VV_HGVSp=Protein change|zygosity=Zygosity|VAF_pct=Allele fraction, %|ClinVar=ClinVar\t6\tNo candidate is in the starting view.\tnone\tnone\n'
            'pharmacogenomics\t3\tright\tPharmacogenomics\tpgx_entries\tstate = finding\tentry=Gene|result=Result|drug_class=Drugs|reporting_class=Class\t6\tNo entry of the panel has a finding.\tNot assessed in this sample: {n}\tstate = not assessed\n',
            'card\torder\tside\ttitle\ttable\twhere\tcolumns\tmost\tnone\talso\talso_where\tnote\n'
            'events\t1\tleft\tRearrangements\trearrangement_events\tnone\tevent_name=Event|sv_type=Type|support_molecules=Molecules|support_reads=Reads|callers_n=Callers|nanomonsv_state=nanomonsv\t6\tNo event is in the starting view.\tnone\tnone\tnone\n'
            'variants\t2\tleft\tSmall variants\tvariants_pass\tnone\tGene=Gene|VV_HGVSp=Protein change|VAF_pct=Allele fraction, %|ALT_COUNT=Reads|OncoVI_Classification=OncoVI|ClinVar=ClinVar\t6\tNo variant is in the starting view.\tnone\tnone\tnone\n'
            'methylation\t1\tright\tMethylation class\tmethylation_classifiers\tnone\tclass_call=Class|addon=Classifier|call_score=Score|tool_quality_check=Quality gate\t6\tNo methylation classifier ran.\tnone\tnone\tResearch use only: this result does not feed the classification.\n'
            'germline\t2\tright\tGermline candidates\tgermline_candidates\tnone\tGene=Gene|VV_HGVSp=Protein change|zygosity=Zygosity|VAF_pct=Allele fraction, %|ClinVar=ClinVar\t6\tNo candidate is in the starting view.\tnone\tnone\tnone\n'
            'pharmacogenomics\t3\tright\tPharmacogenomics\tpgx_entries\tstate = finding\tentry=Gene|result=Result|drug_class=Drugs|reporting_class=Class\t6\tNo entry of the panel has a finding.\tNot assessed in this sample: {n}\tstate = not assessed\tnone\n',
        ),
    ],
    'assets/report_final_sections.tsv': [
        (
            '#          included. no: it is left out where it has no row.\n',
            '#          included. no: it is left out where it has no row.\n'
            '# below    the part of the kind table that keeps every included row of this line,\n'
            '#          for a line that shows only those that meet a condition; or none.\n'
            '# none_met what the line says where rows stand there and none meets its condition.\n',
        ),
        (
            'section\torder\tkind\ttitle\ttables\tempty\tabout\n'
            'summary_rearrangements\t1\tsummary\tRearrangement\trearrangement_events; duplication_rows; junctions; junctions_excluded; duplications\tyes\tThe events, duplications and junctions the reader included.\n'
            'summary_variants\t2\tsummary\tSmall variants\tvariants_pass; variants_all\tyes\tThe small variants the reader included.\n'
            'summary_copies\t3\tsummary\tCopy number\tcn_hypotheses; cn_changes; cn_segments; cn_arms; cn_stretches; gene_regions; gene_segments\tyes\tHow many chromosomes and changes the chosen hypothesis reads, where it is included, and the changes the reader included.\n'
            'summary_germline\t4\tsummary\tGermline candidates\tgermline_candidates; germline_gene_sv\tyes\tThe candidates the reader included.\n'
            'summary_sparsh\t5\tsummary\tMethylation (SPARSH)\tmethylation_classifiers where addon = sparsh; sparsh_class\tyes\tThe class of SPARSH, where the reader included it.\n'
            'summary_multiome\t6\tsummary\tMethylation (multiome)\tmethylation_classifiers where addon = sparsh_multiome; methylation_class\tyes\tThe class of SPARSH multiome, where the reader included it.\n'
            'summary_outside\t7\tsummary\tOutside classifiers\toutside_classifiers\tno\tThe results of the classifiers outside this pipeline the reader included.\n'
            'summary_drugs\t8\tsummary\tDrug response\tpgx_entries; pharmacogenomics\tyes\tThe pharmacogenomic entries the reader included.\n'
            'karyotype\t1\tkaryotype\tKaryotype\tcn_hypotheses\tyes\tThe chosen hypothesis: its changes in words and its lines of the karyotype.\n'
            'drivers\t1\tdrivers\tGenes a loss or a gain is highlighted for\tcn_drivers\tno\tThe included genes, by what the change means for them.\n'
            'changes\t1\ttable\tChanges of copy number\tcn_changes; cn_segments; cn_arms; cn_stretches; gene_regions; gene_segments\tno\tThe changes, segments and arms the reader included beside the karyotype.\n'
            'rearrangements\t2\ttable\tRearrangements\trearrangement_events; duplication_rows; junctions; junctions_excluded; duplications\tyes\tThe events, duplications and junctions the reader included.\n'
            'variants\t3\ttable\tSmall variants\tvariants_pass; variants_all\tyes\tThe small variants the reader included.\n'
            'germline\t4\ttable\tGermline candidates\tgermline_candidates; germline_gene_sv\tyes\tThe candidates the reader included.\n'
            'drugs\t5\ttable\tPharmacogenomics\tpgx_entries; pharmacogenomics\tyes\tThe pharmacogenomic entries the reader included.\n',
            'section\torder\tkind\ttitle\ttables\tempty\tbelow\tnone_met\tabout\n'
            'summary_rearrangements\t1\tsummary\tRearrangement\trearrangement_events; duplication_rows; junctions; junctions_excluded; duplications\tyes\tnone\tnone\tThe events, duplications and junctions the reader included.\n'
            'summary_variants\t2\tsummary\tSmall variants\tvariants_pass; variants_all\tyes\tnone\tnone\tThe small variants the reader included.\n'
            'summary_copies\t3\tsummary\tCopy number\tcn_hypotheses; cn_changes; cn_segments; cn_arms; cn_stretches; gene_regions; gene_segments\tyes\tnone\tnone\tHow many chromosomes and changes the chosen hypothesis reads, where it is included, and the changes the reader included.\n'
            'summary_germline\t4\tsummary\tGermline candidates\tgermline_candidates; germline_gene_sv\tyes\tnone\tnone\tThe candidates the reader included.\n'
            'summary_sparsh\t5\tsummary\tMethylation (SPARSH)\tmethylation_classifiers where addon = sparsh; sparsh_class\tyes\tnone\tnone\tThe class of SPARSH, where the reader included it.\n'
            'summary_multiome\t6\tsummary\tMethylation (multiome)\tmethylation_classifiers where addon = sparsh_multiome; methylation_class\tyes\tnone\tnone\tThe class of SPARSH multiome, where the reader included it.\n'
            'summary_outside\t7\tsummary\tOutside classifiers\toutside_classifiers\tno\tnone\tnone\tThe results of the classifiers outside this pipeline the reader included.\n'
            'summary_drugs\t8\tsummary\tDrug response\tpgx_entries where state = finding\tyes\tdrugs\tnone of the included entries has a finding; the table below keeps them all\tThe included pharmacogenomic entries with a finding.\n'
            'karyotype\t1\tkaryotype\tKaryotype\tcn_hypotheses\tyes\tnone\tnone\tThe chosen hypothesis: its changes in words and its lines of the karyotype.\n'
            'drivers\t1\tdrivers\tGenes a loss or a gain is highlighted for\tcn_drivers\tno\tnone\tnone\tThe included genes, by what the change means for them.\n'
            'changes\t1\ttable\tChanges of copy number\tcn_changes; cn_segments; cn_arms; cn_stretches; gene_regions; gene_segments\tno\tnone\tnone\tThe changes, segments and arms the reader included beside the karyotype.\n'
            'rearrangements\t2\ttable\tRearrangements\trearrangement_events; duplication_rows; junctions; junctions_excluded; duplications\tyes\tnone\tnone\tThe events, duplications and junctions the reader included.\n'
            'variants\t3\ttable\tSmall variants\tvariants_pass; variants_all\tyes\tnone\tnone\tThe small variants the reader included.\n'
            'germline\t4\ttable\tGermline candidates\tgermline_candidates; germline_gene_sv\tyes\tnone\tnone\tThe candidates the reader included.\n'
            'drugs\t5\ttable\tPharmacogenomics\tpgx_entries; pharmacogenomics\tyes\tnone\tnone\tThe pharmacogenomic entries the reader included.\n',
        ),
    ],
    'tools/make_report_example.py': [
        (
            '    "GENE6": [(1, 2, 0.33, "not shown by the sample\'s own depth", "none", None)],\n}',
            '    "GENE6": [(1, 2, 0.33, "not shown by the sample\'s own depth", "none", None)],\n'
            '    # a junction at both edges and no exon between them: in every table, and not highlighted\n'
            '    "GENE7": [(3, 1, -0.95, "shown by the sample\'s own depth", "none", ("ID_146_1", "DEL", "both edges", "90;70", 9, 9, "Sniffles,CuteSV"))],\n}',
        ),
        (
            '                reasons = [w for w, on in (("covers no exon", not covers),',
            '                joined = bool(junction) and junction[2] == "both edges"\n'
            '                reasons = [w for w, on in (("covers no exon", not covers and not joined),',
        ),
        (
            '    (13, "madeup_repeat", "not applicable", "not applicable", "no caller", None, None, None, None),\n',
            '    (13, "madeup_repeat", "not applicable", "not applicable", "no caller", None, None, None, None),\n'
            '    (13, "madeup_repeat_2", "not applicable", "not applicable", "no caller", None, None, None, None),\n',
        ),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'report_part_a_v1', '.reportparta.bak', EDITS))
