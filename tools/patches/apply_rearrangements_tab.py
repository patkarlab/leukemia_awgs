#!/usr/bin/env python3
"""
apply_rearrangements_tab.py

The Rearrangements tab of the sample report (B6), ported from
mm-awgs-nextflow and rebuilt for the acute-leukaemia tables.

New files of the same commit
----------------------------
  bin/dashboard_builder/parsers/rearrangements.py
  bin/dashboard_builder/templates/rearrangements_tab.html.j2

What this patch wires
---------------------
  * build.py: ctx["rearrangements"] from the new parser.
  * sample_report.html.j2: the tab and its nav item, only when the
    sample's table has the pipeline's evidence columns (aWGS_AL_v2). A
    legacy panel's report is unchanged.
  * JUNCTION_EVIDENCE writes <id>.evidence_rules.tsv, a copy of the rules
    the table was described with; the bundle carries it and
    <id>.excluded_junctions.tsv into <sample>/translocations/. The tab
    opens at the values of that file.
  * Translocations tab: kept, with its supporting-read control. On a table
    that has default_view it shows the rows of the default view only and
    says that the full list is in the Rearrangements tab. On any other
    table it is as before.

Filters of the new tab (all are browsing aids; none removes a row)
------------------------------------------------------------------
  view            reportable, defining only, nanomonsv confirmed, all loci
  callers         default (more than 1 of the callers the rules count),
                  all, 1, more than 1, more than 2, more than 3; the last
                  four count every caller, SAVANA included
  minimum reads   all, 2, 5, 10, or any number
  minimum molecules  all, the rules' value, or any number
  anchor rule     gene body, window, no anchor
  partner by band; tier (with "review"); type differs from name
  excluded junctions  hidden; a switch shows them with their patient count
The filters are data written into the page; the page's interpreter and
bin/check_report_interactive.py both evaluate that data.

Usage
-----
    python3 tools/patches/apply_rearrangements_tab.py --check
    python3 tools/patches/apply_rearrangements_tab.py
    python3 tools/patches/apply_rearrangements_tab.py --revert

Backup: <file>.rxtab.bak beside each patched file.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {'bin/build_report_bundle.sh': [('  copy_first "$d/translocations" "${s}.translocations.tsv" "$s" -name \'*.translocations.tsv\'\n\n', '  copy_first "$d/translocations" "${s}.translocations.tsv" "$s" -name \'*.translocations.tsv\'\n  # For the Rearrangements tab, where the pipeline wrote them (a panel with\n  # evidence rules): the rules the table was described with, and the\n  # junctions the exclusion list dropped. Their absence is not an error.\n  copy_first "$d/translocations" "${s}.evidence_rules.tsv" "$s" -name \'*.evidence_rules.tsv\' 2>/dev/null\n  copy_first "$d/translocations" "${s}.excluded_junctions.tsv" "$s" -name \'*.excluded_junctions.tsv\' 2>/dev/null\n\n')], 'bin/dashboard_builder/build.py': [('from parsers import translocations as p_translocations\nfrom parsers import ichor as p_ichor\n', 'from parsers import translocations as p_translocations\nfrom parsers import rearrangements as p_rearrangements\nfrom parsers import ichor as p_ichor\n'), ('    ctx["translocations"] = p_translocations.parse(effective_dir, sample)\n    ctx["ichor"] = p_ichor.parse(effective_dir, sample)\n', '    ctx["translocations"] = p_translocations.parse(effective_dir, sample)\n    # Built only for a table with the pipeline\'s evidence columns; on a\n    # legacy panel it reports found=False and the tab is left out.\n    ctx["rearrangements"] = p_rearrangements.parse(effective_dir, sample)\n    ctx["ichor"] = p_ichor.parse(effective_dir, sample)\n')], 'bin/dashboard_builder/parsers/translocations.py': [('            "support_index": None,\n        }\n', '            "support_index": None,\n            "default_view_only": False,\n            "n_not_default": 0,\n        }\n'), ('    index = {key: i for i, key in enumerate(header)}\n    igv_lookup = _load_igv_manifest(effective_dir, sample)\n', '    index = {key: i for i, key in enumerate(header)}\n\n    # A table with the pipeline\'s default_view column (a panel with evidence\n    # rules) is shown here by that column alone: the rows of the default\n    # view. Every row is in the Rearrangements tab, where the reader sets\n    # the filters. Nothing is decided here. (Laboratory, 22 Dec 2026.)\n    default_view_only = "default_view" in index\n    n_not_default = 0\n    if default_view_only:\n        dv = index["default_view"]\n        kept = [row for row in raw_rows\n                if dv < len(row) and (row[dv] or "").strip() == "yes"]\n        n_not_default = len(raw_rows) - len(kept)\n        raw_rows = kept\n    igv_lookup = _load_igv_manifest(effective_dir, sample)\n'), ('        "igv_flank": igv_flank,\n    }\n', '        "igv_flank": igv_flank,\n        "default_view_only": default_view_only,\n        "n_not_default": n_not_default,\n    }\n')], 'bin/dashboard_builder/templates/sample_report.html.j2': [('      <li class="nav-item"><button class="nav-link"        data-bs-toggle="pill" data-bs-target="#tab-translocations" type="button" role="tab">Translocations</button></li>\n      <li class="nav-item"><button class="nav-link"        data-bs-toggle="pill" data-bs-target="#tab-flt3"      type="button" role="tab">Focal duplications</button></li>\n', '      <li class="nav-item"><button class="nav-link"        data-bs-toggle="pill" data-bs-target="#tab-translocations" type="button" role="tab">Translocations</button></li>\n      {% if ctx.rearrangements and ctx.rearrangements.found %}\n      <li class="nav-item"><button class="nav-link"        data-bs-toggle="pill" data-bs-target="#tab-rearrangements" type="button" role="tab">Rearrangements</button></li>\n      {% endif %}\n      <li class="nav-item"><button class="nav-link"        data-bs-toggle="pill" data-bs-target="#tab-flt3"      type="button" role="tab">Focal duplications</button></li>\n'), ("      {% include 'translocations_tab.html.j2' %}\n      {% include 'ichor_tab.html.j2' %}\n", "      {% include 'translocations_tab.html.j2' %}\n      {% if ctx.rearrangements and ctx.rearrangements.found %}\n      {% include 'rearrangements_tab.html.j2' %}\n      {% endif %}\n      {% include 'ichor_tab.html.j2' %}\n")], 'bin/dashboard_builder/templates/translocations_tab.html.j2': [('    </div>\n  {% elif not translocations.found or translocations.n_events == 0 %}\n', '    </div>\n  {% elif translocations.found and translocations.n_events == 0 and translocations.default_view_only %}\n    <div class="alert alert-secondary mt-3">\n      <strong>No structural variant in the default view.</strong>\n      This tab shows the rows the pipeline marks <code>default_view</code>.\n      The full list, {{ translocations.n_not_default }} rows with every filter,\n      is in the <strong>Rearrangements</strong> tab.\n    </div>\n  {% elif not translocations.found or translocations.n_events == 0 %}\n'), ('\n    {% if translocations.n_translocations == 0 %}\n', '\n    {% if translocations.default_view_only %}\n      <div class="alert alert-info py-2 small" id="tx-default-view-note">\n        This tab shows the default view only: the {{ translocations.n_events }}\n        row{{ \'\' if translocations.n_events == 1 else \'s\' }} the pipeline marks\n        <code>default_view</code>. The full list, with\n        {{ translocations.n_not_default }} more rows and every filter, is in\n        the <strong>Rearrangements</strong> tab.\n      </div>\n    {% endif %}\n    {% if translocations.n_translocations == 0 %}\n')], 'modules/local/junction_evidence.nf': [('    tuple val(meta), path("${meta.id}.leukemia_annotated.tsv"), emit: annotated\n    path "versions.yml",                                        emit: versions\n', '    tuple val(meta), path("${meta.id}.leukemia_annotated.tsv"), emit: annotated\n    // The rules this table was described with, for the dashboard, which\n    // opens the Rearrangements tab at their values. Not written for a\n    // panel without rules.\n    tuple val(meta), path("${meta.id}.evidence_rules.tsv"), emit: rules, optional: true\n    path "versions.yml",                                        emit: versions\n'), ('            --output ${meta.id}.leukemia_annotated.tsv\n\n        cat <<-END_VERSIONS > versions.yml\n        "${task.process}":\n', '            --output ${meta.id}.leukemia_annotated.tsv\n\n        cp ${rules} ${meta.id}.evidence_rules.tsv\n\n        cat <<-END_VERSIONS > versions.yml\n        "${task.process}":\n')]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "rearrangements_tab_v1", ".rxtab.bak", EDITS))
