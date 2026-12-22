#!/usr/bin/env python3
"""
apply_show_enrichment_record.py

The report shows which MinKNOW target BED each sample was enriched with and
what is not assessed because of it.

The fault
---------
ENRICHMENT_STATUS writes two tables per sample beside the on-target QC:
<sample>.enrichment_status.tsv and <sample>.not_assessed.tsv. Neither
reached the report. The bundle script copies a fixed list of QC files and
these were not on it, and the dashboard's QC parser did not read them. A
sample enriched with the rev 5.1 BED therefore still looked, in the report,
like any other: nothing said that the pharmacogenomic targets and the
intervals added at rev 5.2 had not been looked at.

Change
------
  bin/build_report_bundle.sh
      Copies the two tables, the depth cross-check tables and the run-report
      table into <bundle>/<sample>/qc/, each by its exact name.
  bin/dashboard_builder/parsers/qc.py
      New 'enrichment' entry in the QC context: the status row as written,
      column by column, and the not-assessed rows grouped by their own
      'category' column. A status table alone now counts as QC output.
  bin/dashboard_builder/templates/qc_tab.html.j2
      An "Enrichment target" section at the top of the QC tab: the status
      table, and what is not assessed, with the reason.
  bin/dashboard_builder/templates/overview_tab.html.j2
      A warning under the sample name when anything is not assessed, so
      that it is seen without opening the QC tab.

Nothing is decided in the report. Whether a warning shows depends on one
thing, that the not-assessed table has rows; the wording of categories and
reasons is the table's own. A column added to the status table upstream
appears in the report without a change here.

Usage
-----
    python3 tools/patches/apply_show_enrichment_record.py --check
    python3 tools/patches/apply_show_enrichment_record.py
    python3 tools/patches/apply_show_enrichment_record.py --revert

Backup: <file>.showenrich.bak beside each patched file.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

# ---------------------------------------------------------------------------
BUNDLE_SCRIPT = [
    ('''  copy_first "$d/qc" "${s}.readlen_qscore.tsv"  "$s" -name '*.readlen_qscore.tsv'
''',
     '''  copy_first "$d/qc" "${s}.readlen_qscore.tsv"  "$s" -name '*.readlen_qscore.tsv'

  # Enrichment: which MinKNOW target BED the sample was enriched with, what
  # must be reported as not assessed because of it, and the checks behind
  # that. Matched on the exact file name, so that a sample whose name begins
  # with another's cannot be given the other's record.
  copy_first "$d/qc" "${s}.enrichment_status.tsv" "$s" -name "${s}.enrichment_status.tsv"
  copy_first "$d/qc" "${s}.not_assessed.tsv"      "$s" -name "${s}.not_assessed.tsv"
  copy_all   "$d/qc" "$s" -name "${s}.enrichment_depth*.tsv"
  copy_all   "$d/qc" "$s" -name "${s}.minknow_report_bed.tsv"
'''),
]

# ---------------------------------------------------------------------------
QC_PARSER = [
    ('''    <effective_dir>/qc/<sample>.readlen_qscore.tsv

''',
     '''    <effective_dir>/qc/<sample>.readlen_qscore.tsv

and what ENRICHMENT_STATUS writes beside them:

    <effective_dir>/qc/<sample>.enrichment_status.tsv
    <effective_dir>/qc/<sample>.not_assessed.tsv

'''),
    ('''def parse(effective_dir, sample):
    """Collect QC plots, the coverage table and per-read summary statistics."""
''',
     '''def _enrichment(qc_dir, sample):
    """The sample's enrichment record, or None when the run wrote none.

    <sample>.enrichment_status.tsv is a single row saying which MinKNOW
    target BED the sample was enriched with. It is passed on as written,
    column by column, so a column added upstream shows in the report without
    a change here.

    <sample>.not_assessed.tsv lists what must be reported as not assessed
    for this sample. Its rows are grouped by their own 'category' column;
    the categories, names and reasons are the table's. Nothing is decided
    here: whether the report warns depends only on the table having rows.
    """
    status_path = os.path.join(qc_dir, "%s.enrichment_status.tsv" % sample)
    if not os.path.isfile(status_path):
        return None
    with open(status_path, newline="") as handle:
        rows = list(csv.DictReader(handle, delimiter="\\t"))
    if not rows:
        return None
    status = {k: (v or "").strip() for k, v in rows[0].items() if k}
    pairs = [
        {"key": key, "label": key.replace("_", " "), "value": value}
        for key, value in status.items()
    ]

    groups = []
    order = []
    by_category = {}
    listed_path = os.path.join(qc_dir, "%s.not_assessed.tsv" % sample)
    listed_found = os.path.isfile(listed_path)
    if listed_found:
        with open(listed_path, newline="") as handle:
            for row in csv.DictReader(handle, delimiter="\\t"):
                category = (row.get("category") or "").strip() or "not assessed"
                if category not in by_category:
                    by_category[category] = []
                    order.append(category)
                by_category[category].append(row)
    for category in order:
        members = by_category[category]
        reasons = []
        for row in members:
            reason = (row.get("reason") or "").strip()
            if reason and reason not in reasons:
                reasons.append(reason)
        groups.append(
            {
                "category": category,
                "n": len(members),
                "names": [(row.get("name") or "").strip() for row in members],
                "reasons": reasons,
            }
        )

    return {
        "status": status,
        "pairs": pairs,
        "not_assessed": groups,
        "n_not_assessed": sum(group["n"] for group in groups),
        # False when the status table is there and its companion is not: the
        # report then says so instead of implying that nothing is listed.
        "not_assessed_table_found": listed_found,
        "filename": os.path.basename(status_path),
        "not_assessed_filename": os.path.basename(listed_path),
    }


def parse(effective_dir, sample):
    """Collect QC plots, the coverage table and per-read summary statistics."""
'''),
    ('''            "reads": None,
            "files": [],
        }
''',
     '''            "reads": None,
            "enrichment": None,
            "files": [],
        }
'''),
    ('''    if not plots and not coverage and not reads:
''',
     '''    enrichment = _enrichment(qc_dir, sample)

    if not plots and not coverage and not reads and not enrichment:
'''),
    ('''        "reads": reads,
        "files": files,
    }
''',
     '''        "reads": reads,
        "enrichment": enrichment,
        "files": files,
    }
'''),
]

# ---------------------------------------------------------------------------
QC_TAB = [
    ('''  {% else %}

    <h5 class="mt-3 mb-2">Run QC</h5>
''',
     '''  {% else %}

    {#
      Enrichment target. Which MinKNOW target BED the sample was enriched
      with decides what it has reads for, so it comes before every other
      figure on this tab. The table is the status row as written; the
      categories and reasons are those of the not-assessed table. This
      builder does not autoescape .j2 templates, hence the explicit |e.
    #}
    {% if qc.enrichment %}
      <h5 class="mt-3 mb-2">Enrichment target</h5>

      {% if qc.enrichment.n_not_assessed %}
        <div class="alert alert-warning py-2 small" id="enrichment-not-assessed">
          <strong>Not assessed in this sample</strong> &mdash;
          {% for group in qc.enrichment.not_assessed %}
            {{ group.category | e }}: {{ group.n }}{{ ";" if not loop.last else "." }}
          {% endfor %}
          No finding there is not a negative result.
        </div>
      {% elif not qc.enrichment.not_assessed_table_found %}
        <div class="alert alert-danger py-2 small">
          <code>{{ qc.enrichment.not_assessed_filename | e }}</code> is missing
          from the bundle, so this report cannot say whether every target was
          assessed.
        </div>
      {% endif %}

      <div class="table-responsive mb-2" style="max-width: 780px;">
        <table class="table table-sm table-bordered mb-0" id="enrichment-status-table">
          <tbody>
            {% for pair in qc.enrichment.pairs %}
              {% if pair.value %}
                <tr>
                  <th class="table-light w-50 fw-normal small">{{ pair.label | e }}</th>
                  <td class="small">{{ pair.value | e }}</td>
                </tr>
              {% endif %}
            {% endfor %}
          </tbody>
        </table>
      </div>
      <div class="text-muted small mb-3">
        From <code>{{ qc.enrichment.filename | e }}</code>.
      </div>

      {% for group in qc.enrichment.not_assessed %}
        <details class="small mb-2">
          <summary>{{ group.category | e }}: {{ group.n }} not assessed</summary>
          {% for reason in group.reasons %}
            <div class="text-muted mt-1">{{ reason | e }}</div>
          {% endfor %}
          <div class="mt-1">{{ group.names | join(', ') | e }}</div>
        </details>
      {% endfor %}
    {% endif %}

    <h5 class="mt-3 mb-2">Run QC</h5>
'''),
]

# ---------------------------------------------------------------------------
OVERVIEW_TAB = [
    ('''    <span class="badge bg-secondary">Technical review</span>
  </div>
''',
     '''    <span class="badge bg-secondary">Technical review</span>
  </div>

  {# Shown only when the sample's not-assessed table has rows. #}
  {% if qc and qc.found and qc.enrichment and qc.enrichment.n_not_assessed %}
    <div class="alert alert-warning py-2 small" id="overview-not-assessed">
      <strong>Not assessed in this sample</strong> &mdash;
      {% for group in qc.enrichment.not_assessed %}
        {{ group.category | e }}: {{ group.n }}{{ ";" if not loop.last else "." }}
      {% endfor %}
      No finding there is not a negative result. Details on the QC tab.
    </div>
  {% endif %}
'''),
]

EDITS = {
    "bin/build_report_bundle.sh": BUNDLE_SCRIPT,
    "bin/dashboard_builder/parsers/qc.py": QC_PARSER,
    "bin/dashboard_builder/templates/qc_tab.html.j2": QC_TAB,
    "bin/dashboard_builder/templates/overview_tab.html.j2": OVERVIEW_TAB,
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "show_enrichment_record_v1",
                          ".showenrich.bak", EDITS))
