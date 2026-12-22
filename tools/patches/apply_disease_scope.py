#!/usr/bin/env python3
"""
apply_disease_scope.py

Read a panel's disease scope from its block in conf/panels.config instead of
inferring it from the panel's name.

The fault
---------
Four tables carry a 'disease' column (AML, ALL or BOTH): the fusion
dictionary, the anchor table, the lesion targets and the focal duplication
targets. Each was filtered by comparing that column with the panel's name.
That works while a panel is named after one disease. The unified panel,
aWGS_AL_v2, serves both: under any name other than AML or ALL every
disease-scoped row would be dropped, and running it under the name ALL, as
was done until now, silently drops the 77 AML dictionary rows, 8 AML anchors
and the AML duplication target.

Change
------
  conf/panels.config
      Each panel block declares disease_scope: 'AML' and 'ALL' for the two
      legacy panels. A panel that serves both diseases declares 'ANY'.
  subworkflows/local/prepare_input.nf
      meta.disease_scope is set from the block, and a block without a valid
      scope stops the run at launch.
  subworkflows/local/t2t_track.nf, hg38_track.nf
      The focal duplication target filter compares the row's disease with
      meta.disease_scope. 'ANY' keeps every row.
  modules/local/annotate_al_fusions.nf
      Passes --disease-scope.
  bin/annotate_al_fusions.py (0.2.0 -> 0.3.0)
      New --disease-scope (AML, ALL, ANY). The three loaders filter on it
      through one function, in_scope(). --panel becomes a free label that
      is only written to the 'panel' column. Called without
      --disease-scope, a --panel of AML or ALL still sets the scope, so
      existing command lines keep working; any other panel name then needs
      the scope stated.

For the legacy panels the scope equals the name, so their output does not
change. Under 'ANY' a pair listed once per disease resolves to whichever row
comes first in the dictionary.

Usage
-----
    python3 tools/patches/apply_disease_scope.py --check
    python3 tools/patches/apply_disease_scope.py
    python3 tools/patches/apply_disease_scope.py --revert

Backup: <file>.diseasescope.bak beside each patched file.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

ANNOTATOR = [
    # -- module docstring ---------------------------------------------------
    ('''  3. DISEASE SCOPE. The dictionary is shared between the AML and ALL panels;
     rows are filtered to the panel in use so an ALL run does not report AML
     entities and vice versa. Rows marked BOTH always apply.
''',
     '''  3. DISEASE SCOPE. The dictionary, anchor and lesion tables are shared
     between diseases; each row is marked AML, ALL or BOTH. Rows are
     filtered to --disease-scope, which the pipeline reads from the panel's
     block in conf/panels.config: a single-disease panel does not report the
     other disease's entities, and a panel serving both (scope ANY) keeps
     every row. Rows marked BOTH always apply.
'''),
    ('''      --panel AML \\
      --sample SAMPLE_ID \\
''',
     '''      --panel AML \\
      --disease-scope AML \\
      --sample SAMPLE_ID \\
'''),
    ('__version__ = "0.2.0"\n', '__version__ = "0.3.0"\n'),

    # -- dictionary loader --------------------------------------------------
    ('''def load_dictionary(path: Path, panel: str) -> List[DictEntry]:
    """Load named fusion pairs, keeping rows whose disease matches the panel.
''',
     '''DISEASE_SCOPES = ("AML", "ALL", "ANY")


def in_scope(disease: str, scope: str) -> bool:
    """Whether a table row marked `disease` applies under `scope`.

    The scope is a property of the panel, declared in conf/panels.config,
    not of its name. A panel built for one disease has scope AML or ALL and
    keeps that disease's rows plus the BOTH rows. A panel that serves both
    has scope ANY and keeps every row.
    """
    scope = scope.upper()
    return scope == "ANY" or disease in ("BOTH", scope)


def load_dictionary(path: Path, scope: str) -> List[DictEntry]:
    """Load named fusion pairs, keeping rows in the panel's disease scope.
'''),
    ('''            disease = (row.get("disease") or "BOTH").strip().upper()
            if disease not in ("BOTH", panel.upper()):
                continue
            a = (row.get("partner_a") or "").strip()
''',
     '''            disease = (row.get("disease") or "BOTH").strip().upper()
            if not in_scope(disease, scope):
                continue
            a = (row.get("partner_a") or "").strip()
'''),

    # -- anchor loader ------------------------------------------------------
    ('''def load_anchors(path: Path, panel: str) -> Dict[str, dict]:
    """Map gene token -> anchor row, for anchors in scope for this panel."""
''',
     '''def load_anchors(path: Path, scope: str) -> Dict[str, dict]:
    """Map gene token -> anchor row, for anchors in the disease scope."""
'''),
    ('''            disease = (row.get("disease") or "BOTH").strip().upper()
            if disease not in ("BOTH", panel.upper()):
                continue
            for tok in norm_tokens(row.get("anchor") or ""):
''',
     '''            disease = (row.get("disease") or "BOTH").strip().upper()
            if not in_scope(disease, scope):
                continue
            for tok in norm_tokens(row.get("anchor") or ""):
'''),

    # -- lesion target loader -----------------------------------------------
    ('''def load_lesion_targets(path, panel_name):
    """Single-gene deletion targets for this panel, or [] when not supplied.

    Rows scoped to another panel are dropped here rather than at match time,
    so a mixed AML/ALL batch never tests an ALL lesion against an AML sample.
    """
''',
     '''def load_lesion_targets(path, scope):
    """Single-gene deletion targets in the disease scope, or [] when not
    supplied.

    Rows scoped to another disease are dropped here rather than at match
    time, so a mixed batch never tests an ALL lesion against a sample run on
    an AML-only panel.
    """
'''),
    ('''            if f[1] not in (panel_name, "BOTH"):
                continue
''',
     '''            if not in_scope(f[1], scope):
                continue
'''),

    # -- command line -------------------------------------------------------
    ('''    ap.add_argument("--panel", required=True, choices=["AML", "ALL"])
''',
     '''    ap.add_argument("--panel", required=True,
                    help="Panel name, written to the 'panel' column. A "
                         "label only: it does not select any table row.")
    ap.add_argument("--disease-scope", choices=list(DISEASE_SCOPES),
                    help="Which rows of the dictionary, anchor and lesion "
                         "tables apply: AML or ALL keep that disease's rows "
                         "and the BOTH rows; ANY keeps every row. Read by "
                         "the pipeline from the panel's block in "
                         "conf/panels.config. May be omitted only when "
                         "--panel is itself AML or ALL.")
'''),
    ('''    args = ap.parse_args()

    panel = load_panel(args.panel_bed)
''',
     '''    args = ap.parse_args()

    scope = args.disease_scope
    if scope is None:
        if args.panel.upper() in ("AML", "ALL"):
            scope = args.panel.upper()
        else:
            ap.error(f"--disease-scope is required for panel '{args.panel}': "
                     f"its name does not say which disease rows apply")

    panel = load_panel(args.panel_bed)
'''),
    ('''    dictionary = load_dictionary(args.dictionary, args.panel)
    anchors = load_anchors(args.anchors, args.panel)
''',
     '''    dictionary = load_dictionary(args.dictionary, scope)
    anchors = load_anchors(args.anchors, scope)
    sys.stderr.write(f"disease scope {scope}: {len(dictionary)} dictionary "
                     f"row(s), {len(anchors)} anchor token(s)\\n")
'''),
    ('''    lesion_targets = load_lesion_targets(args.lesion_targets, args.panel)
''',
     '''    lesion_targets = load_lesion_targets(args.lesion_targets, scope)
'''),
]

PANELS_CONFIG = [
    ('''        AML {
            t2t_chr  = "${projectDir}/assets/AML_panel_t2t_chr.bed"
''',
     '''        AML {
            // Which rows of the disease-scoped tables apply to samples run
            // on this panel: 'AML' or 'ALL' keep that disease's rows and the
            // BOTH rows; 'ANY' keeps every row.
            disease_scope = 'AML'
            t2t_chr  = "${projectDir}/assets/AML_panel_t2t_chr.bed"
'''),
    ('''        ALL {
            t2t_chr  = "${projectDir}/assets/ALL_panel_t2t_chr.bed"
''',
     '''        ALL {
            disease_scope = 'ALL'
            t2t_chr  = "${projectDir}/assets/ALL_panel_t2t_chr.bed"
'''),
]

PREPARE_INPUT = [
    ('''            def meta = [
                id        : row.sample_id.trim(),
                panel     : panel,
''',
     '''            // The disease scope belongs to the panel, not to its name: it
            // decides which rows of the dictionary, anchor, lesion and
            // focal-duplication tables apply to this sample.
            def scope = (params.panels[panel].disease_scope ?: '').toString().toUpperCase()
            if (!(scope in ['AML', 'ALL', 'ANY'])) {
                error "Panel '${panel}' has disease_scope '${scope}' in " +
                      "conf/panels.config; it must be AML, ALL or ANY."
            }

            def meta = [
                id        : row.sample_id.trim(),
                panel     : panel,
                disease_scope : scope,
'''),
]

T2T_TRACK = [
    ('''                target.disease == 'BOTH' || target.disease == meta.panel
''',
     '''                target.disease == 'BOTH' || meta.disease_scope == 'ANY' ||
                    target.disease == meta.disease_scope
'''),
]

HG38_TRACK = [
    ('''                target.disease == 'BOTH' || target.disease == meta.panel
''',
     '''                target.disease == 'BOTH' || meta.disease_scope == 'ANY' ||
                    target.disease == meta.disease_scope
'''),
]

MODULE = [
    ('''        --panel        ${meta.panel} \\\\
''',
     '''        --panel        ${meta.panel} \\\\
        --disease-scope ${meta.disease_scope} \\\\
'''),
]

EDITS = {
    "bin/annotate_al_fusions.py": ANNOTATOR,
    "conf/panels.config": PANELS_CONFIG,
    "subworkflows/local/prepare_input.nf": PREPARE_INPUT,
    "subworkflows/local/t2t_track.nf": T2T_TRACK,
    "subworkflows/local/hg38_track.nf": HG38_TRACK,
    "modules/local/annotate_al_fusions.nf": MODULE,
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "disease_scope_v1", ".diseasescope.bak",
                          EDITS))
