"""
rearrangements.py - dashboard parser for the Rearrangements tab.

Ported from mm-awgs-nextflow and rebuilt for the acute-leukaemia tables.
Reads, for one sample of a panel that has evidence rules (aWGS_AL_v2):

    <sample>.leukemia_annotated.tsv   every on-panel structural variant, with
                                      the pipeline's columns reportable,
                                      evidence and default_view
    <sample>.evidence_rules.tsv       the rules the pipeline used; their
                                      support values are where the tab opens
    <sample>.excluded_junctions.tsv   the junctions the exclusion list
                                      dropped, shown behind a switch

and organises the rows as junctions: rows whose two breakends lie within the
junction tolerance of each other are one junction, which is the row a reader
sees; the caller records are listed under it.

Nothing is decided here. Whether a junction is reportable, and whether it is
in the default view, are read from the table. The tab's filters are browsing
aids: every junction is in the page whatever the filters say, and the
filters are written as data (FILTER SPEC below) so that
bin/check_report_interactive.py can evaluate exactly what the page
evaluates.

No gene, coordinate or threshold is written in this file. Anchors, names and
tiers come from the table; the default thresholds come from the rules file.

A table without the column default_view (a legacy panel) gives found=False
and the tab is not built.

Standard library only.
"""

import csv
import json
import os
from collections import defaultdict

CALLER_ORDER = ["Sniffles", "CuteSV", "Severus", "SAVANA"]
BAND_WORDS = "matched by band"
JUNCTION_TOLERANCE_DEFAULT = 200

READING_KEY = [
    ("What is listed",
     "Every structural variant the callers reported on the panel, one row per "
     "junction. Nothing is removed by a filter: a junction that is not shown "
     "is still in the page and in the file, and appears when the filter is "
     "lowered."),
    ("Reportable",
     "Set by the pipeline from the name, the anchor, the tier and the "
     "exclusion list only: the dictionary names the junction, or a breakend "
     "touches a fusion anchor (its gene body, or its window for an "
     "enhancer-class anchor), or it is a deletion of the lesion table. "
     "Support does not enter."),
    ("Default view",
     "The tab opens on the reportable junctions with at least the number of "
     "molecules, and more than the number of counted callers, that the "
     "panel's rules file gives. These values are a default only. Any filter "
     "can be set to any value, including all."),
    ("Reads, molecules, callers",
     "Reads: the largest supporting-read count any caller reported. "
     "Molecules: distinct reads at the junction, counted by the pipeline "
     "from the alignments; counted for reportable junctions only. Callers: "
     "every caller that reported the junction, SAVANA included. The default "
     "view counts only the callers the rules file names."),
    ("nanomonsv and SAVANA class",
     "nanomonsv is run against a panel of normal genomes and is shown as a "
     "confirmation, not as a caller: confirmed means it found the same "
     "junction; its silence at low support means nothing. SAVANA's class "
     "(PASS or PREDICTED_NOISE) is SAVANA's own verdict and is shown for "
     "reading; it removes nothing."),
    ("Anchor rule",
     "gene body: the breakend lies in the anchor gene. window: it lies in "
     "the anchor's window, outside the gene, with the distance given."),
    ("Name by band; type differs",
     "A name given because the partner breakend lies in the band the "
     "dictionary lists, not in a gene, is marked 'by band'. When the "
     "orientation of the call contradicts the type the name states, the "
     "tier reads 'review' and the row is marked 'type differs'."),
    ("Excluded junctions",
     "Junctions found at the same coordinates in unrelated patients are "
     "dropped by the pipeline as mapping artefacts. They are hidden here; "
     "the switch shows them with the number of patients that share them."),
]

DETAIL_KEY = [
    ("sv_id", "identifier of the caller record with the most supporting reads in this junction"),
    ("sv_type", "type the merged record carries"),
    ("strands", "orientation of the two breakends, from which the type of the call is read"),
    ("evidence", "the pipeline's description of the support: molecules, callers, and how many of the callers the default view counts"),
    ("default_view", "yes when the pipeline's rules place this junction in the default view"),
    ("support_molecules", "distinct molecules at the junction, counted from the alignments"),
    ("junction_callers", "callers of every record of this junction"),
    ("support_sniffles", "supporting reads Sniffles reported (INFO/SUPPORT)"),
    ("support_cutesv", "supporting reads cuteSV reported (INFO/RE)"),
    ("support_severus", "supporting reads Severus reported (FORMAT/DV)"),
    ("support_savana", "supporting reads SAVANA reported (INFO/TUMOUR_READ_SUPPORT)"),
    ("filter_sniffles", "Sniffles' FILTER for its record"),
    ("filter_cutesv", "cuteSV's FILTER for its record"),
    ("filter_severus", "Severus' FILTER for its record"),
    ("filter_savana", "SAVANA's class: PASS or PREDICTED_NOISE; an annotation only"),
    ("filter_worst", "least favourable FILTER among Sniffles, cuteSV and Severus"),
    ("support_nanomonsv", "supporting reads nanomonsv found for the same junction"),
    ("filter_nanomonsv", "nanomonsv's own filter for the junction"),
    ("supp_vec", "SURVIVOR's presence vector at merge time: Sniffles, cuteSV, Severus, SAVANA"),
    ("known_pair", "the name the dictionary gives this junction"),
    ("match_flag", "how the name was given when not by both genes: by band, or the type of the call differs from the name"),
    ("match_quality", "how the junction matched the dictionary row"),
    ("entity", "the entity the named junction belongs to"),
    ("tier", "tier of the dictionary row; 'review' when the laboratory holds the row or the type differs"),
    ("known_freq", "published frequency of the named junction"),
    ("lesion", "the single-gene lesion of the lesion table, with the fraction of the gene deleted"),
    ("anchor", "the fusion anchor a breakend touches"),
    ("anchor_class", "class of the anchor in the anchor table"),
    ("anchor_rule", "gene body or window, per anchor"),
    ("anchor_dist", "distance in bp from the breakend to the anchor gene; 0 inside it"),
    ("gene_a_dist", "distance in bp from breakend A to the gene it is labelled with"),
    ("gene_b_dist", "as gene_a_dist, for breakend B"),
    ("dict_notes", "note of the dictionary row"),
    ("excluded_reason", "why the exclusion list dropped this junction"),
    ("excluded_patients", "how many patients share the junction at these coordinates"),
]
DETAIL_KEY_MAP = dict(DETAIL_KEY)


def _find(effective_dir, name):
    direct = os.path.join(effective_dir, "translocations", name)
    if os.path.isfile(direct):
        return direct
    for root, _d, files in os.walk(effective_dir):
        if name in files:
            return os.path.join(root, name)
    return None


def _load_igv_manifest(effective_dir, sample):
    """event_id -> {"a": relpath, "b": relpath} from igv_snapshots.py."""
    path = _find(effective_dir, "%s.translocations.manifest.json" % sample)
    if not path:
        return {}
    try:
        with open(path) as fh:
            manifest = json.load(fh)
    except (OSError, ValueError):
        return {}
    base = os.path.dirname(path)
    lookup = {}
    for event in manifest.get("events", []):
        eid = event.get("event_id")
        if not eid:
            continue
        entry = {}
        for side in ("a", "b"):
            html = (event.get(side) or {}).get("html")
            if not html:
                continue
            absolute = html if os.path.isabs(html) else os.path.join(base, html)
            if os.path.isfile(absolute):
                entry[side] = os.path.relpath(absolute, effective_dir)
        if entry:
            lookup[eid] = entry
    return lookup


def load_rules(path):
    """{rule: value} from a copy of the panel's evidence rules, or {}.
    Whole numbers become int; callers_counted becomes a list of names as
    written."""
    rules = {}
    if not path or not os.path.isfile(path):
        return rules
    with open(path) as fh:
        for row in csv.DictReader((l for l in fh if not l.startswith("#")),
                                  delimiter="\t"):
            name = (row.get("rule") or "").strip()
            value = (row.get("value") or "").strip()
            if not name:
                continue
            if name == "callers_counted":
                rules[name] = [v.strip() for v in value.split(",") if v.strip()]
            else:
                try:
                    rules[name] = int(value)
                except ValueError:
                    rules[name] = value
    return rules


def _int(value):
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def _names(value):
    return [c.strip() for c in (value or "").split(",")
            if c.strip() and c.strip().lower() != "unknown"]


def _ordered(callers):
    return sorted(set(callers), key=lambda c: (CALLER_ORDER.index(c)
                                               if c in CALLER_ORDER else 9, c))


def _read_rows(path):
    with open(path, newline="") as fh:
        reader = csv.DictReader(fh, delimiter="\t")
        return list(reader.fieldnames or []), [
            {k: (v or "").strip() for k, v in r.items() if k} for r in reader]


def _cluster(rows, tol):
    """Rows whose two breakends lie within tol of each other, on the same
    pair of chromosomes and of the same type, are one junction."""
    groups = defaultdict(list)
    for r in rows:
        pa, pb = _int(r.get("pos_a")), _int(r.get("pos_b"))
        if pa is None or pb is None or not r.get("chrom_a"):
            continue
        groups[(r.get("chrom_a"), r.get("chrom_b"),
                (r.get("sv_type") or "").upper())].append((pa, pb, r))
    out = []
    for key in sorted(groups):
        clusters = []
        for pa, pb, r in sorted(groups[key], key=lambda x: (x[0], x[1])):
            for c in reversed(clusters):
                if pa - c["max_a"] > tol:
                    continue
                if any(abs(pa - xa) <= tol and abs(pb - xb) <= tol
                       for xa, xb, _ in c["members"]):
                    c["members"].append((pa, pb, r))
                    c["max_a"] = max(c["max_a"], pa)
                    break
            else:
                clusters.append({"max_a": pa, "members": [(pa, pb, r)]})
        out.extend([m[2] for m in c["members"]] for c in clusters)
    return out


def _mode(values):
    counts = defaultdict(int)
    for v in values:
        if v:
            counts[v] += 1
    if not counts:
        return ""
    return max(sorted(counts.items()), key=lambda kv: kv[1])[0]


def _junction(members, counted_names, igv, excluded):
    best = max(members, key=lambda r: (bool(r.get("known_pair")),
                                       bool(r.get("tier")),
                                       _int(r.get("support_reads")) or 0))
    named = [r for r in members if r.get("known_pair")] or [best]
    lead = named[0]
    callers = _ordered(c for r in members
                       for c in _names(r.get("junction_callers")
                                       or r.get("callers")))
    counted = [c for c in callers if c.lower() in counted_names]
    reads = max([_int(r.get("support_reads")) or 0 for r in members])
    mols = [_int(r.get("support_molecules")) for r in members]
    mols = [m for m in mols if m is not None]
    nano_vals = [r.get("nanomonsv_confirmed") or "" for r in members]
    nano = "yes" if "yes" in nano_vals else ("no" if "no" in nano_vals else "")
    rules_seen = [x for r in members
                  for x in (r.get("anchor_rule") or "").split(",") if x]
    rule = ("gene body" if "gene body" in rules_seen
            else "window" if "window" in rules_seen else "none")
    flag = lead.get("match_flag") or ""
    band = 1 if BAND_WORDS in flag else 0
    tier = lead.get("tier") or ""
    pages = {}
    for r in sorted(members, key=lambda r: -(_int(r.get("support_reads")) or 0)):
        if r.get("sv_id") in igv:
            pages = igv[r.get("sv_id")]
            break
    detail = [(k, best.get(k)) for k, _ in DETAIL_KEY if best.get(k)]
    data = {
        "rep": 1 if any((r.get("reportable") or "").lower() == "yes"
                        for r in members) else 0,
        "dv": 1 if any(r.get("default_view") == "yes" for r in members) else 0,
        "defining": 1 if tier.startswith("defining") else 0,
        "conf": 1 if nano == "yes" else 0,
        "callers": len(callers),
        "counted": len(counted),
        "reads": reads,
        "mol": max(mols) if mols else None,
        "rule": rule,
        "named": 1 if lead.get("known_pair") else 0,
        "band": band,
        "tier": tier or "none",
        "typediff": 1 if (flag and not band) else 0,
        "excl": 1 if excluded else 0,
    }
    return {
        "data": data,
        "data_json": json.dumps(data, sort_keys=True),
        "sv_id": best.get("sv_id"),
        "sv_type": (best.get("sv_type") or "").upper(),
        "strands": best.get("strands") or "",
        "gene_a": best.get("gene_a") or "", "band_a": best.get("band_a") or "",
        "chrom_a": best.get("chrom_a"), "pos_a": _int(best.get("pos_a")),
        "gene_b": best.get("gene_b") or "", "band_b": best.get("band_b") or "",
        "chrom_b": best.get("chrom_b"), "pos_b": _int(best.get("pos_b")),
        "known_pair": lead.get("known_pair") or "",
        "lesion": lead.get("lesion") or best.get("lesion") or "",
        "tier": tier, "entity": lead.get("entity") or "",
        "known_freq": lead.get("known_freq") or "",
        "match_flag": flag,
        "anchor": _mode([r.get("anchor") for r in members]),
        "anchor_rule": _mode([r.get("anchor_rule") for r in members]),
        "anchor_dist": _mode([r.get("anchor_dist") for r in members]),
        "reads": reads,
        "molecules": max(mols) if mols else None,
        "callers": callers, "n_callers": len(callers),
        "n_counted": len(counted),
        "nano": nano,
        "nano_reads": max([_int(r.get("support_nanomonsv")) or 0
                           for r in members]) or None,
        "nano_filter": _mode([r.get("filter_nanomonsv") for r in members
                              if r.get("nanomonsv_confirmed") == "no"]),
        "savana_class": _mode([r.get("filter_savana") for r in members]),
        "worst_filter": best.get("filter_worst") or best.get("filter") or "",
        "evidence": best.get("evidence") or "",
        "reportable": bool(data["rep"]),
        "default_view": bool(data["dv"]),
        "excluded": bool(excluded),
        "excluded_patients": _mode([r.get("excluded_patients")
                                    for r in members]),
        "excluded_reason": _mode([r.get("excluded_reason") for r in members]),
        "n_records": len(members),
        "members": [{"sv_id": r.get("sv_id"), "callers": r.get("callers"),
                     "reads": r.get("support_reads"),
                     "point_a": "%s:%s" % (r.get("chrom_a"), r.get("pos_a")),
                     "point_b": "%s:%s" % (r.get("chrom_b"), r.get("pos_b"))}
                    for r in members],
        "detail": detail,
        "igv": {
            "html_a": pages.get("a"), "html_b": pages.get("b"),
            "point_a": "%s:%s" % (best.get("chrom_a"), best.get("pos_a")),
            "point_b": "%s:%s" % (best.get("chrom_b"), best.get("pos_b")),
            "label_a": best.get("gene_a") or best.get("chrom_a"),
            "label_b": best.get("gene_b") or best.get("chrom_b"),
            "event_id": best.get("sv_id"),
        },
    }


def filter_spec(rules, tiers):
    """The tab's filters, as data. The page applies them with a small
    interpreter and bin/check_report_interactive.py applies them with
    another; neither holds a filter of its own.

    A row passes a filter when every condition of the chosen option holds.
    A condition is [field, op, value] on the row's data; op is one of
    eq, ne, ge, gt. A threshold filter passes when the field is at least the
    chosen number; rows matching `exempt` are not tested by it."""
    counted = rules.get("callers_counted") or []
    min_mol = rules.get("min_molecules")
    min_cal = rules.get("min_callers")
    has_default = bool(counted) and min_mol is not None and min_cal is not None
    caller_options = []
    if has_default:
        caller_options.append({
            "value": "default",
            "label": "default: more than %d of %s"
                     % (min_cal - 1, ", ".join(counted)),
            "all": [["counted", "ge", min_cal]]})
    caller_options += [
        {"value": "all", "label": "all", "all": []},
        {"value": "1", "label": "1", "all": [["callers", "eq", 1]]},
        {"value": "gt1", "label": "more than 1", "all": [["callers", "gt", 1]]},
        {"value": "gt2", "label": "more than 2", "all": [["callers", "gt", 2]]},
        {"value": "gt3", "label": "more than 3", "all": [["callers", "gt", 3]]},
    ]
    tier_options = [{"value": "all", "label": "all", "all": []}]
    for t in sorted(set(tiers) | {"review"}):
        if t and t != "none":
            tier_options.append({"value": t, "label": t,
                                 "all": [["tier", "eq", t]]})
    tier_options.append({"value": "none", "label": "no tier",
                         "all": [["tier", "eq", "none"]]})
    return {"filters": [
        {"id": "view", "kind": "choice", "label": "Show",
         "default": "reportable", "all_value": "all", "options": [
             {"value": "reportable", "label": "Reportable",
              "all": [["rep", "eq", 1]]},
             {"value": "defining", "label": "Defining only",
              "all": [["defining", "eq", 1]]},
             {"value": "confirmed", "label": "nanomonsv confirmed",
              "all": [["conf", "eq", 1]]},
             {"value": "all", "label": "All loci", "all": []}]},
        {"id": "callers", "kind": "choice", "label": "Callers",
         "default": "default" if has_default else "all", "all_value": "all",
         "options": caller_options},
        {"id": "reads", "kind": "threshold", "label": "Minimum reads",
         "field": "reads", "default": 0, "presets": [0, 2, 5, 10],
         "exempt": []},
        {"id": "molecules", "kind": "threshold", "label": "Minimum molecules",
         "field": "mol", "default": min_mol if has_default else 0,
         "presets": sorted({0, min_mol if has_default else 0}),
         "exempt": [["excl", "eq", 1]]},
        {"id": "rule", "kind": "choice", "label": "Anchor rule",
         "default": "all", "all_value": "all", "options": [
             {"value": "all", "label": "all", "all": []},
             {"value": "gene body", "label": "gene body",
              "all": [["rule", "eq", "gene body"]]},
             {"value": "window", "label": "window",
              "all": [["rule", "eq", "window"]]},
             {"value": "none", "label": "no anchor",
              "all": [["rule", "eq", "none"]]}]},
        {"id": "band", "kind": "choice", "label": "Partner by band",
         "default": "all", "all_value": "all", "options": [
             {"value": "all", "label": "all", "all": []},
             {"value": "band", "label": "by band",
              "all": [["band", "eq", 1]]},
             {"value": "gene", "label": "named, not by band",
              "all": [["named", "eq", 1], ["band", "eq", 0]]}]},
        {"id": "tier", "kind": "choice", "label": "Tier",
         "default": "all", "all_value": "all", "options": tier_options},
        {"id": "typediff", "kind": "choice", "label": "Type and name",
         "default": "all", "all_value": "all", "options": [
             {"value": "all", "label": "all", "all": []},
             {"value": "differs", "label": "type differs from name",
              "all": [["typediff", "eq", 1]]},
             {"value": "agrees", "label": "named, type agrees",
              "all": [["named", "eq", 1], ["typediff", "eq", 0]]}]},
        {"id": "excluded", "kind": "switch",
         "label": "Show excluded junctions", "default": 0,
         "hide_when_off": [["excl", "eq", 1]]},
    ]}


def parse(effective_dir, sample):
    def not_found(reason):
        return {"found": False, "reason": reason,
                "searched": str(effective_dir), "junctions": [],
                "summary": {}, "spec": {"filters": []}}

    path = _find(effective_dir, "%s.leukemia_annotated.tsv" % sample)
    if not path:
        return not_found("no %s.leukemia_annotated.tsv under this directory"
                         % sample)
    columns, rows = _read_rows(path)
    if "default_view" not in columns:
        return not_found("the table has no default_view column: the panel "
                         "has no evidence rules, and this tab is not built "
                         "for it")

    rules_path = _find(effective_dir, "%s.evidence_rules.tsv" % sample)
    rules = load_rules(rules_path)
    counted_names = {c.lower() for c in rules.get("callers_counted") or []}
    tol = rules.get("junction_tolerance_bp")
    if not isinstance(tol, int):
        tol = JUNCTION_TOLERANCE_DEFAULT

    excluded_rows = []
    excl_path = _find(effective_dir, "%s.excluded_junctions.tsv" % sample)
    if excl_path:
        _c, excluded_rows = _read_rows(excl_path)

    igv = _load_igv_manifest(effective_dir, sample)

    junctions = [_junction(m, counted_names, igv, False)
                 for m in _cluster(rows, tol)]
    junctions += [_junction(m, counted_names, igv, True)
                  for m in _cluster(excluded_rows, tol)]
    junctions.sort(key=lambda j: (
        1 if j["excluded"] else 0, 0 if j["default_view"] else 1,
        0 if j["reportable"] else 1, 0 if j["known_pair"] or j["lesion"] else 1,
        -(j["molecules"] or 0), -(j["reads"] or 0),
        j["chrom_a"] or "", j["pos_a"] or 0))
    details = {}
    for i, j in enumerate(junctions, 1):
        j["id"] = "rx%d" % i
        details[j["id"]] = {"detail": j["detail"], "members": j["members"],
                            "evidence": j["evidence"],
                            "excluded_reason": j["excluded_reason"]}

    kept = [j for j in junctions if not j["excluded"]]
    spec = filter_spec(rules, [j["data"]["tier"] for j in junctions])
    summary = {
        "n_rows": len(rows),
        "n_junctions": len(kept),
        "n_reportable": sum(1 for j in kept if j["reportable"]),
        "n_default": sum(1 for j in kept if j["default_view"]),
        "n_named": sum(1 for j in kept if j["known_pair"] or j["lesion"]),
        "n_confirmed": sum(1 for j in kept if j["nano"] == "yes"),
        "n_excluded": len(junctions) - len(kept),
        "default_names": [j["known_pair"] or j["lesion"]
                          or "%s with %s" % (j["gene_a"], j["gene_b"])
                          for j in kept if j["default_view"]],
        "has_nanomonsv": any(j["nano"] for j in kept),
        "has_rules": bool(rules_path),
        "min_molecules": rules.get("min_molecules"),
        "min_callers": rules.get("min_callers"),
        "callers_counted": rules.get("callers_counted") or [],
    }
    return {
        "found": True,
        "path": path, "filename": os.path.basename(path),
        "rules_filename": os.path.basename(rules_path) if rules_path else "",
        "excluded_filename": os.path.basename(excl_path) if excl_path else "",
        "junctions": junctions,
        "summary": summary,
        "spec": spec,
        "spec_json": json.dumps(spec, sort_keys=True),
        "details_json": json.dumps(details),
        "reading_key": READING_KEY,
        "detail_key": DETAIL_KEY, "detail_key_map": DETAIL_KEY_MAP,
        "has_igv": bool(igv),
    }
