#!/usr/bin/env python3
"""
tool_pictures.py

The pictures of the methylation tool, drawn by the report: which there are, what
each is made of, and why one is not shown. The values are those the tool wrote;
nothing is worked out here but the order of the reference cases by their score and
the distance of the sample from their middle, both as the tool's own page has them. A gene
of the predicted expression is marked where the tool marks it, and nowhere else.

  assets/report_tool_pictures.tsv   the pictures, their order, their words and
                                    what each needs
  assets/report_drawing_rules.tsv   how many genes, colours, limits and words
  tool_tables.py                    the names that are not shown, the lines of the
                                    marrow panel, its maps, what stands first

The values of the tool come through one reader, `read_figures`, from the file of its
figures (<sample>.figures.json) and from no other file: the page of the tool is no
fallback. The file says what it is: `format` and `formatVersion` are looked at before
anything else, and a file of another format or version stops the builder. A part that
is missing leaves out the pictures that need it, and the report says which.

A picture is shown only where the tool's own quality check passed, and a signature
only where the tool shows it and says that it applies to the lineage. The share of
blasts the sample sheet states decides whether a map of the marrow panel is drawn; the
reader applies that rule and hands on what follows from it. Neither the share nor a
level the tool chose by it leaves the reader, but for one: the level of the cases the
predicted expression was compared with is part of the name of that reference, and is said
with it. Nothing the tool says on mutations, fusions or copy number is read.

`check` holds what was written against the file of the tool, value by value and by
another way than the one that made it.
"""

from __future__ import annotations

import base64
import json
import math
import re
import struct
import sys
from array import array
from pathlib import Path

import drawings
import report_config
import signature_rows
import tool_tables

FILE = "report_tool_pictures.tsv"
COLUMNS = ["picture", "order", "kind", "title", "needs", "about"]
KINDS = ("expression", "signatures", "phenotype", "flow", "map", "populations", "marrow_map")
NAMES = ("sample", "signature_rows", "sig_detail", "vipt", "ellipses", "gates", "vip_ref_map", "vip_placement", "marrowPanel", "expression_reference")
SOURCE = "methylation_figures"
FORMAT, FORMAT_VERSION = "sparsh_multiome_figures", "1"
# From this version of the tool on the comparison of the predicted expression has to be there;
# the version of the format did not move with it.
COMPARED_FROM = (0, 7, 0)
OF_GENE = ("abn", "status", "l2", "lineage_used", "lineage_level", "lineage_mean", "lineage_z", "lineage_correlation", "lineage_shown")
SIDES = {"Overexpressed": "+", "Underexpressed": "-"}       # the marks of the tool
NO_REFERENCE = "not_assessable"
# Of a marker and of the sample the reader keeps these and no more. What the page
# says of the share of blasts, stated or chosen, is left where it is.
OF_MARKER = ("cd", "gene", "sym", "g7", "plot_genes", "l2", "sd", "nb", "biaxial_nb", "default_not_assessed", "not_assessed_by_method",
             "plot_axis_only", "is_entity_pointer", "no_call_allowed", "summary_continuous_only", "no_line_reading", "ref_q")
OF_PLACE = ("available", "qcFailed", "withheldLowBlast", "planes", "planeDisplay")
STATED = "statedBlastPct"        # read by `outcome` alone
ON_BLASTS = re.compile(r"stated_?blast|blast_?(pct|percent|level|given)|^level$", re.I)
MISSING = 255                    # a cell of a reference case without a value
DRAWN, OPEN, BY_RULE, NO_SCORE = "drawn", "open", "not drawn by the rule of the tool", "no score"


class PictureError(report_config.ConfigError):
    pass


# -------------------------------------------------------------------- the tables

def read(assets):
    """{pictures: [...], tables: what tool_tables holds}, or None where the folder of
    assets has none."""
    path, tables = Path(assets) / FILE, tool_tables.read(assets)
    if not path.is_file() or tables is None:
        return None
    pictures = []
    for row in report_config.read_asset(path, COLUMNS):
        where = f"{FILE}, {row['picture']}"
        needs = [n.strip() for n in row["needs"].split("|")]
        wrong = [n for n in needs if not n.startswith("table:") and n not in NAMES]
        if row["kind"] not in KINDS or wrong:
            raise PictureError(f"{where}: kind is one of {', '.join(KINDS)}, and needs names table:ID or one of {', '.join(NAMES)}")
        pictures.append({"id": row["picture"], "order": report_config.whole(row["order"], where), "kind": row["kind"],
                         "title": row["title"], "needs": needs, "about": row["about"]})
    if len({p["id"] for p in pictures}) != len(pictures):
        raise PictureError(f"{FILE}: a picture is named twice")
    pictures.sort(key=lambda p: p["order"])
    return {"pictures": [{k: v for k, v in p.items() if k != "order"} for p in pictures], "tables": tables}


# -------------------------------------------------------------- the one reader

def outcome(picture, maps, stated):
    """What the rule of the tool on the stated share of blasts leaves of a map: DRAWN,
    OPEN, BY_RULE, or NO_SCORE where the tool has no scores for it. The rule stands in
    the tool's file as a sentence, which has to name the number of the asset table."""
    rule = maps[picture["kind"]]["rule"]
    if f"{rule['from']:g}" not in re.findall(r"\d+", str(picture.get("rule") or "")):
        raise PictureError(f"the rule the tool writes beside its map {picture['kind']} does not name {rule['from']:g}, the number of "
                           f"{tool_tables.MAPS_FILE}: the rule has changed, and the table has to be read again")
    if not picture["scores_available"]:
        return NO_SCORE
    if rule["key"] == "open_below":
        return OPEN if stated is None or stated < rule["from"] else DRAWN
    return BY_RULE if stated is not None and stated < rule["from"] else DRAWN


def marrow_of(panel, maps, stated):
    """The marrow panel as the report reads it, or None where the tool wrote none."""
    if not isinstance(panel, dict):
        return None
    if panel["status"] not in (tool_tables.OK, tool_tables.FEW, tool_tables.OTHER_BUILD):
        raise PictureError(f"the marrow panel of the tool has a state this report does not know: {str(panel['status'])[:40]!r}")

    def line(own):
        return {"share": own.get("share_pct_rounded"), "lower_95": own.get("lower_95_rounded"), "upper_95": own.get("upper_95_rounded")}
    out = {"status": panel["status"], "gate_lineage": panel["gate_lineage"], "informative_reads": int(panel["informative_reads"]), "table_kind": panel.get("table_kind"),
           "lines": {}, "words": {k: v for k, v in panel.items() if k.endswith("_word")}, "picture": None}
    if panel["status"] != tool_tables.OK:
        return out
    out["lines"] = {name: line(own) for name, own in panel["lines"].items()}
    for name, own in panel.items():              # a line with reads of its own stands beside the others
        if isinstance(own, dict) and "informative_reads" in own and "share" in own:
            out["lines"][name] = dict(line(own), word=own.get("word"), reads=int(own["informative_reads"]), few=own["status"] == tool_tables.FEW)
    picture = panel.get("picture")
    if picture:
        if picture["kind"] not in maps:
            raise PictureError(f"the marrow panel of the tool brings a map this report does not know: {str(picture['kind'])[:40]!r}")
        one, says = maps[picture["kind"]], outcome(picture, maps, stated)
        out["picture"] = {"kind": picture["kind"], "outcome": says, "points": picture["points"] if says in (DRAWN, OPEN) else [],
                          "own": [picture[one[a]["key"]] for a in "xy"] if says in (DRAWN, OPEN) else None,
                          "spread": [picture[one[a]["spread"]] or 0 if one[a]["spread"] else 0 for a in "xy"] if says in (DRAWN, OPEN) else None}
    return out


def version_of(held):
    found = re.match(r"(\d+)\.(\d+)\.(\d+)", str(held.get("packageVersion") or ""))
    if not found:
        raise PictureError(f"the file of figures of the tool does not name its version: packageVersion {str(held.get('packageVersion'))[:20]!r}")
    return tuple(int(n) for n in found.groups())


def expression_of(held):
    """What the tool compared the predicted expression with and the genes it marks, or None
    where its version gives no such comparison: {status, lineage, at, cases, marks}. A
    mark is taken only as the tool sets it, and only on a gene it says it assessed."""
    part, genes = held.get("expression_reference"), held.get("expr")
    if not isinstance(part, dict):
        if version_of(held) >= COMPARED_FROM:
            raise PictureError("the file of figures of the tool has no expression_reference, which its version writes")
        return None
    status = part.get("status")
    if status not in (tool_tables.ASSESSED, NO_REFERENCE):
        raise PictureError(f"the comparison of the predicted expression has a state this report does not know: {str(status)[:40]!r}")
    lacking = sorted({k for g in genes or [] for k in OF_GENE if k not in g} | {k for k in ("lineage", "level", "n_cases") if status == tool_tables.ASSESSED and part.get(k) is None})
    if not isinstance(genes, list) or lacking:
        raise PictureError(f"the file of figures of the tool gives the predicted expression without {', '.join(lacking) or 'expr'}")
    out = {"status": status, "lineage": None, "at": None, "cases": None, "marks": []}
    if status == tool_tables.ASSESSED:
        out.update(lineage=str(part["lineage"]), at=int(part["level"]), cases=int(part["n_cases"]))
    for g in genes:
        if g["abn"] is None:
            continue
        if g["abn"] not in SIDES or status != tool_tables.ASSESSED or g["status"] != tool_tables.ASSESSED or not g["lineage_shown"] or g["lineage_z"] is None:
            raise PictureError(f"the tool marks {g['gene']} as {str(g['abn'])[:40]!r} and does not say that it assessed it")
        out["marks"].append({"name": g["gene"], "side": SIDES[g["abn"]], "z": rounded(g["lineage_z"]), "own": rounded(g["l2"]), "mean": rounded(g["lineage_mean"]), "correlation": rounded(g["lineage_correlation"])})
    return out


def without_blasts(held):
    """The same without any entry named after the share of blasts."""
    if isinstance(held, dict):
        return {k: without_blasts(v) for k, v in held.items() if not ON_BLASTS.search(str(k))}
    return [without_blasts(v) for v in held] if isinstance(held, list) else held


def kept(held, tables):
    """The parts of what the tool wrote that the report is made of; a part the tool left
    empty is a part that is missing."""
    out = {n: held[n] for n in NAMES if held.get(n) is not None and n != "expression_reference"}
    compared = expression_of(held)
    if compared:
        out["expression_reference"] = compared
    stated = (held.get("vip_placement") or {}).get(STATED)
    names = tool_tables.hidden(tables)
    if "sample" in out:
        own = out["sample"]
        out["sample"] = {"qc": {"passed": (own.get("qc") or {}).get("passed")}, "lineage": (own.get("gateLineage") or {}).get("gate_lineage")}
    if "vipt" in out:
        out["vipt"] = [{k: m.get(k) for k in OF_MARKER} for m in out["vipt"] if m.get("cd") not in names]
    if "gates" in out:
        out["gates"] = {"ellipseSd": out["gates"]["ellipseSd"], "tubes": [
            {"id": t["id"], "label": t["baseLabel"], "gates": [{k: g[k] for k in ("gx", "cx", "gy", "cy")} for g in t["gates"] if not names & {g["cx"], g["cy"]}]}
            for t in out["gates"]["tubes"]]}
    if "vip_placement" in out:
        out["vip_placement"] = {k: out["vip_placement"].get(k) for k in OF_PLACE}
    if "signature_rows" in out:
        out["signature_rows"] = signature_rows.kept(out["signature_rows"])
    if "marrowPanel" in out:
        out["marrowPanel"] = marrow_of(out["marrowPanel"], tables["maps"], stated if isinstance(stated, (int, float)) else None)
    return without_blasts(out)


def read_figures(paths, tables):
    """{name: value} of the file of figures of the tool, or None where there is none.
    What the file says it is comes first: nothing else of another file is looked at."""
    paths = [Path(p) for p in paths]
    if not paths:
        return None
    if len(paths) != 1:
        raise PictureError(f"one file of figures is read for a sample, not {len(paths)}")
    try:
        held = json.loads(paths[0].read_text(encoding="utf-8"))
    except ValueError as exc:
        raise PictureError(f"the file of figures of the tool cannot be read: {type(exc).__name__}") from exc
    says = [held.get(k) if isinstance(held, dict) else None for k in ("format", "formatVersion")]
    if says != [FORMAT, FORMAT_VERSION]:
        raise PictureError(f"the file of figures of the tool has format {str(says[0])[:60]!r} and formatVersion {str(says[1])[:20]!r}; "
                           f"this report reads format {FORMAT!r}, formatVersion {FORMAT_VERSION!r}")
    return kept(held, tables)


def figures_of(cfg, inputs):
    """(the tables of tool_tables, the figures of the case): (None, None) without the
    tables, (tables, None) without the file."""
    tables = tool_tables.read(cfg.assets)
    if tables is None:
        return None, None
    try:
        return tables, read_figures(inputs.get(SOURCE, []), tables)
    except (KeyError, TypeError, AttributeError) as exc:
        raise PictureError(f"the file of figures of the tool is not laid out as its version says: {exc!r}") from exc


def numbers(kind, text):
    """The numbers of a packed list, little end first as the tool packs them."""
    out = array(kind)
    out.frombytes(base64.b64decode(text))
    if sys.byteorder != "little":
        out.byteswap()
    return out


def rounded(x, digits=4):
    if x is None or isinstance(x, bool) or not math.isfinite(float(x)):
        return None
    return round(float(x), digits)


# ------------------------------------------------------------------ the pictures

def by_score(scores, own):
    """(the cases from the lowest score to the highest, the place of the sample): after
    every case whose score is not above its own."""
    order = sorted(range(len(scores)), key=lambda i: scores[i])
    return order, sum(1 for s in scores if s <= own)


def signature_z(sig, cohort):
    """A signature of genes: how far each lies from the middle of the reference cases,
    in their standard deviations."""
    n, at = cohort["n_cases"], {g: i for i, g in enumerate(cohort["genes"])}
    scores, cells = numbers("f", cohort["sig_scores_f32_b64"][sig["key"]]), numbers("b", cohort["z_int8_b64"])
    order, place = by_score(scores, sig["sample_score"])
    scale, rows, out = cohort["z_scale"], [], bytearray()
    for gene in sorted(sig["genes"], key=lambda g: g["direction"] != "+"):
        i, value = at.get(gene["gene"]), None
        if i is not None:
            if gene["sample_log2tpm1"] is not None:
                value = (gene["sample_log2tpm1"] - cohort["gene_means"][i]) / max(1e-5, cohort["gene_sds"][i])
            out += bytes(cells[i * n + c] + 127 if cells[i * n + c] > -128 else 0 for c in order)
        else:
            out += bytes([MISSING]) * n
        rows.append({"name": gene["gene"], "side": gene["direction"], "own": rounded(value, 3)})
    return rows, order, place, scores, bytes(out), {"zero": 127, "scale": scale, "of": "z"}


def signature_share(sig):
    """A signature of regions: the share of methylated reads in each."""
    ref = sig["jung84_ref"]
    n, scores, cells = ref["n_cases"], numbers("f", ref["scores_f32_b64"]), numbers("H", ref["beta_u16_b64"])
    order, place = by_score(scores, sig["sample_score"])
    known, rows, out = {r["region_id"]: r for r in sig["regions"]}, [], bytearray()
    for name in sorted(ref["region_ids"], key=lambda r: known[r]["direction"] != "+"):
        i, region = ref["region_ids"].index(name), known[name]
        out += bytes(MISSING if cells[i * n + c] == ref["missing_sentinel"] else round(cells[i * n + c] / ref["beta_scale"] * 200) for c in order)
        rows.append({"name": region["label"] or region["gene"], "side": region["direction"], "own": rounded(region["sample_value"]) if region["has_read"] else None})
    return rows, order, place, scores, bytes(out), {"zero": 0, "scale": 200, "of": "share"}


def signatures(data, words):
    """(the signatures that apply, [[label, why not]]), of those the tool shows and under
    the label it shows."""
    detail, out, left = data["sig_detail"], [], []
    labels = {str(i["key"]): str(i["label"]) for i in data["signature_rows"]["all_rows"] or []}
    for key, sig in detail["signatures"].items():
        if key not in labels:
            continue
        sig = dict(sig, label=labels[key])
        if not sig["applicable"]:
            left.append([sig["label"], words["tool_not_for_lineage"]])
            continue
        cohort = detail["cohorts"].get(sig["ref_lineage"]) or {}
        if sig["sample_score"] is None:
            left.append([sig["label"], words["tool_no_score"]])
            continue
        if sig.get("kind") == "jung84_regions" and sig.get("jung84_ref") and sig.get("has_region_values"):
            rows, order, place, scores, cells, unit = signature_share(sig)
        elif not sig.get("kind") and key in (cohort.get("sig_scores_f32_b64") or {}):
            rows, order, place, scores, cells, unit = signature_z(sig, cohort)
        else:
            left.append([sig["label"], words["tool_no_cases"]])
            continue
        out.append({"key": key, "label": sig["label"], "lineage": sig["ref_lineage"], "n": len(order), "place": place, "percentile": rounded(sig["sample_pct"], 1),
                    "own": rounded(sig["sample_score"]), "scores": [rounded(scores[c]) for c in order], "rows": rows, "unit": unit,
                    "cells": base64.b64encode(cells).decode()})
    return out, left


def line_of(marker, name="nb"):
    """The upper end of the negative reference, or None where the tool draws none."""
    if marker["default_not_assessed"] or marker["no_call_allowed"] or marker["is_entity_pointer"] or marker["plot_axis_only"] or marker["no_line_reading"]:
        return None
    return rounded(marker.get(name))


def reads(marker):
    """What a marker reads against its line, by the limits of the tool's own page."""
    if marker["not_assessed_by_method"] or marker["default_not_assessed"] or marker["l2"] is None:
        return "not assessed"
    line = None if marker["summary_continuous_only"] else line_of(marker)
    if line is None:
        return "no line"
    d = marker["l2"] - marker["nb"]
    return "borderline" if 0 < d <= 0.5 or -0.25 <= d <= 0 and marker["l2"] >= 0.9 else "above" if d > 0.5 else "below"


def phenotype(data):
    rows = []
    for m in data["vipt"]:
        if m["plot_axis_only"]:
            continue
        said, q = reads(m), m.get("ref_q") or {}
        rows.append({"name": m["cd"], "gene": m["gene"], "group": m["g7"], "reads": said,
                     "own": None if said == "not assessed" else rounded(m["l2"]), "sd": None if said == "not assessed" else rounded(m["sd"]),
                     "line": line_of(m) if said != "no line" else None, "reference": [rounded(q.get(k)) for k in ("q10", "q25", "q50", "q75", "q90")] if q else None})
    return {"rows": rows}


def expression(data, words):
    """(the genes the tool marks and what it compared them with, why there is nothing to draw)."""
    part = data["expression_reference"]
    if part["status"] != tool_tables.ASSESSED or not part["marks"]:
        return None, words["tool_not_assessable" if part["status"] != tool_tables.ASSESSED else "tool_no_mark"]
    return {"rows": sorted(part["marks"], key=lambda r: (-r["z"], r["name"])), "reference": tool_tables.said_of_reference(part, words)}, None


def flow(data, lineages):
    """The plots of each group of the tool whose two markers it predicts."""
    def of(gene):
        return next((m for m in data["vipt"] if not m["not_assessed_by_method"] and m["l2"] is not None
                     and gene in [m["gene"], m["sym"]] + list(m.get("plot_genes") or [])), None)
    out = []
    for tube in data["gates"]["tubes"]:
        plots = []
        for p in tube["gates"]:
            x, y = of(p["gx"]), of(p["gy"])
            if x is None or y is None:
                continue
            ex, ey = data["ellipses"].get(p["gx"]), data["ellipses"].get(p["gy"])
            plots.append({"x": p["cx"], "y": p["cy"], "own": [rounded(x["l2"]), rounded(y["l2"])], "sd": [rounded(x["sd"]), rounded(y["sd"])],
                          "line": [line_of(x, "biaxial_nb"), line_of(y, "biaxial_nb")], "not_for_lineage": [x["default_not_assessed"], y["default_not_assessed"]],
                          "ends": [ex["b"] if ex else [-0.8, 10.4], ey["b"] if ey else [-0.8, 10.4]],
                          "groups": [[k, *[rounded(v) for v in ex["lin"][k]], *[rounded(v) for v in ey["lin"][k]]] for k in ex["lin"] if k in ey["lin"]] if ex and ey else []})
        if plots:
            out.append({"id": tube["id"], "label": tube["label"], "plots": plots})
    start = (lineages.get((data.get("sample") or {}).get("lineage")) or {}).get("tube")
    return {"tubes": out, "times": data["gates"]["ellipseSd"], "start": start if any(t["id"] == start for t in out) else out[0]["id"] if out else None}


def populations(data, tables, words):
    """(the lines of the marrow panel with what is said under them, why there is none)."""
    panel = data["marrowPanel"]
    why = tool_tables.state_of(panel, words)
    if why:
        return None, why
    note = (tables["lineages"].get(panel["gate_lineage"]) or {}).get("note")
    return {"rows": tool_tables.lines_of(tables, panel), "reads": panel["informative_reads"], "note": note}, None


def marrow_map(data, tables, words):
    """(the map of the marrow panel, why there is none)."""
    panel = data["marrowPanel"]
    why = tool_tables.state_of(panel, words)
    if why:
        return None, why
    own = panel["picture"]
    if own is None:
        return None, words["tool_marrow_no_map"]
    if own["outcome"] in (BY_RULE, NO_SCORE):
        return None, words["tool_marrow_by_rule" if own["outcome"] == BY_RULE else "tool_marrow_no_score"]
    one, groups = tables["maps"][own["kind"]], []
    named = {g["key"] for g in one["groups"]}
    for g in one["groups"]:
        points = [[p[one["x"]["at"]], p[one["y"]["at"]]] for p in own["points"] if p[g["at"]] == g["key"] or g["key"] == "*" and p[g["at"]] not in named]
        groups.append({"name": g["label"], "about": g["label"], "colour": g["colour"], "points": points, "ring": None, "unnamed": False})
    lost = len(own["points"]) - sum(len(g["points"]) for g in groups)
    if lost:
        raise PictureError(f"the map {own['kind']} of the tool holds {lost} cases of a group that {tool_tables.MAPS_FILE} does not name")
    return {"id": own["kind"], "title": "", "x": one["x"]["label"], "y": one["y"]["label"], "ends": [one["x"]["ends"], one["y"]["ends"]], "own": own["own"],
            "spread": own["spread"], "open": own["outcome"] == OPEN, "strip": one["strip"] or None, "groups": groups, "cases": len(own["points"])}, None


def planes(data, words):
    """(the planes of the reference map the tool places the sample on, [[title, why not]])."""
    ref, own, out, left = data["vip_ref_map"], data["vip_placement"], [], []
    if not own["available"] or own["qcFailed"] or own["withheldLowBlast"]:
        return out, [[p["title"], words["tool_no_place"]] for p in ref["planesMeta"]]
    places, codes = numbers("h", ref["coordsI16B64"]), base64.b64decode(ref["codesU8B64"])
    for n, plane in enumerate(ref["planesMeta"]):
        if (own["planeDisplay"].get(plane["id"]) or {}).get("muted") or not own["planes"].get(plane["id"]):
            left.append([plane["title"], words["tool_other_plane"]])
            continue
        groups = []
        for t in ref["territories"]:
            if t["idx"] not in plane["focusIdx"]:
                continue
            points = [[places[i * 6 + 2 * n] / 100, places[i * 6 + 2 * n + 1] / 100] for i in range(ref["nRef"]) if codes[i] == t["idx"]]
            ring = next(([rounded(e[k]) for k in ("cx", "cy", "rx", "ry", "ang")] for e in ref["ellipses"][plane["id"]] if e["idx"] == t["idx"]), None)
            groups.append({"name": t["short"], "about": t["name"], "colour": t["color"], "points": points, "ring": ring, "unnamed": bool(t["noLabel"])})
        out.append({"id": plane["id"], "title": plane["title"], "x": plane["xLabel"], "y": plane["yLabel"], "ends": [plane["xLim"], plane["yLim"]],
                    "own": [rounded(v) for v in own["planes"][plane["id"]]], "groups": groups})
    return out, left


# ----------------------------------------------------------- what the page is given

def signatures_read(cfg, inputs, data, rule_files, labels):
    """What the tool reads of its signatures, in words (signature_rows.make), or None."""
    table = signature_rows.read_words(cfg.assets)
    if table is None:
        return None
    cfg.files["signature_words"] = cfg.assets / signature_rows.WORDS_FILE
    places, targets, reach = signature_rows.read_places(cfg.assets), None, None
    if places:
        cfg.files["signature_regions"] = cfg.assets / signature_rows.REGIONS_FILE
    if inputs.get(signature_rows.GIVEN) and signature_rows.PANEL in rule_files:
        targets, reach = {}, signature_rows.distance(inputs[signature_rows.GIVEN][0])
        for region in drawings.read_regions(rule_files[signature_rows.PANEL]).values():
            for chrom, start, end in region:
                targets.setdefault(chrom, []).append((start, end))
    return signature_rows.make(data, table, places, targets, reach, labels)


def make(cfg, inputs, built, rules, rule_files=None):
    """(entry of the manifest, {file: payload}), or (None, {}) without the tables of this
    module or without the add-on. `built` holds the ids of the tables of the report."""
    held = read(cfg.assets)
    paths = inputs.get(SOURCE, [])
    tables = {n[6:] for p in (held or {}).get("pictures", []) for n in p["needs"] if n.startswith("table:")}
    if held is None or not paths and not tables & set(built):
        return None, {}
    cfg.files["tool_pictures"] = cfg.assets / FILE
    words = rules["label"]
    _tables, data = figures_of(cfg, inputs)
    entry = {"pictures": [], "absent": [n for n in NAMES if n not in (data or {})], "file": None, "signatures": None}
    passed = ((data or {}).get("sample") or {}).get("qc", {}).get("passed")
    payload = {}
    for p in held["pictures"]:
        one = {"id": p["id"], "kind": p["kind"], "title": p["title"], "about": p["about"], "why": None, "left": []}
        lacking = [n for n in p["needs"] if (n[6:] not in built if n.startswith("table:") else n not in (data or {}) and n != "marrowPanel")]
        if data is None or passed is None:
            one["why"] = words["tool_no_figures"]
        elif not passed:
            one["why"] = words["tool_quality"]
        elif lacking:
            one["why"] = words["tool_lacks"].replace("{names}", ", ".join(lacking))
        elif p["kind"] == "signatures":
            payload["signatures"], one["left"] = signatures(data, words)
            one["parts"] = [[s["key"], s["label"]] for s in payload["signatures"]]
            entry["signatures"] = signatures_read(cfg, inputs, data, rule_files or {}, words)
            spans = {s["key"]: [s["scores"][0], s["scores"][-1]] for s in payload["signatures"]}
            if entry["signatures"]:
                entry["signatures"].update(title=p["title"], research=words["tool_research"])
            for row in (entry["signatures"] or {"rows": []})["rows"]:
                row["span"] = spans.get(row["key"])          # the scores its curve runs over; None: there is none to draw
        elif p["kind"] == "expression":
            made, one["why"] = expression(data, words)
            if made:
                payload["expression"] = made
        elif p["kind"] == "phenotype":
            payload["phenotype"] = phenotype(data)
        elif p["kind"] == "flow":
            payload["flow"] = flow(data, held["tables"]["lineages"])
            one["parts"], one["start"] = [[t["id"], t["label"]] for t in payload["flow"]["tubes"]], payload["flow"]["start"]
        elif p["kind"] == "map":
            payload["map"], one["left"] = planes(data, words)
            one["parts"] = [[m["id"], m["title"]] for m in payload["map"]]
        elif p["kind"] in ("populations", "marrow_map"):
            made, one["why"] = (populations if p["kind"] == "populations" else marrow_map)(dict({"marrowPanel": None}, **data), held["tables"], words)
            if made:
                payload[p["kind"]] = made
        if one["why"] is None and one.get("parts") == [] and not (p["kind"] == "signatures" and entry["signatures"]):
            one["why"] = words["tool_none_applies"] if p["kind"] == "signatures" else words["tool_no_place"]
        entry["pictures"].append(one)
    entry["file"] = "tool.js" if payload else None
    return entry, {"tool.js": ("tool", payload)} if payload else {}


# ------------------------------------------------------------------------ the check

def check(payload, data) -> list:
    """What of the pictures does not agree with the file of the tool: every cell of
    every heatmap, every marker and every place, read by another way than `make`."""
    wrong = []
    detail = data.get("sig_detail") or {}
    for s in payload.get("signatures") or []:
        sig, cells, n = detail["signatures"][s["key"]], base64.b64decode(s["cells"]), s["n"]
        share = s["unit"]["of"] == "share"
        ref = sig["jung84_ref"] if share else detail["cohorts"][sig["ref_lineage"]]
        scores = [x[0] for x in struct.iter_unpack("<f", base64.b64decode(ref["scores_f32_b64"] if share else ref["sig_scores_f32_b64"][s["key"]]))]
        if not sig["applicable"] or len(cells) != n * len(s["rows"]) or n != len(scores) or s["scores"] != [round(x, 4) for x in sorted(scores)]:
            wrong.append(f"{s['key']}: its cases or their scores"); continue
        if any(x > sig["sample_score"] for x in sorted(scores)[:s["place"]]) or any(x <= sig["sample_score"] for x in sorted(scores)[s["place"]:]):
            wrong.append(f"{s['key']}: the place of the sample")
        raw, size = base64.b64decode(ref["beta_u16_b64" if share else "z_int8_b64"]), 2 if share else 1
        labels = [(r["label"] or r["gene"]) for r in sig["regions"]] if share else None
        ranked = sorted(range(n), key=scores.__getitem__)
        for r, row in enumerate(s["rows"]):
            if share:
                region = next(x for x in sig["regions"] if labels[sig["regions"].index(x)] == row["name"] and (round(x["sample_value"], 4) if x["has_read"] else None) == row["own"])
                line, own = ref["region_ids"].index(region["region_id"]), region["sample_value"] if region["has_read"] else None
            elif row["name"] not in ref["genes"]:
                line = None
            else:
                line = ref["genes"].index(row["name"])
                own = next(g["sample_log2tpm1"] for g in sig["genes"] if g["gene"] == row["name"])
                own = None if own is None else (own - ref["gene_means"][line]) / max(1e-5, ref["gene_sds"][line])
            if line is None:
                continue
            if (own is None) != (row["own"] is None) or own is not None and abs(own - row["own"]) > 0.0006:
                wrong.append(f"{s['key']}, {row['name']}: the value of the sample")
            for c, case in enumerate(ranked):
                at, got = (line * n + case) * size, cells[r * n + c]
                if share:
                    value = raw[at] | raw[at + 1] << 8
                    ok = got == MISSING if value == ref["missing_sentinel"] else abs(got / 200 - value / ref["beta_scale"]) <= 0.0026
                else:
                    value = raw[at] - 256 if raw[at] > 127 else raw[at]
                    ok = got - s["unit"]["zero"] == max(-127, value)
                if not ok:
                    wrong.append(f"{s['key']}, {row['name']}: the value of a reference case"); break
    by_name = {}
    for m in data.get("vipt") or []:
        by_name.setdefault((m["cd"], m["gene"]), m)
    for row in (payload.get("phenotype") or {}).get("rows") or []:
        m = by_name[(row["name"], row["gene"])]
        if row["own"] is not None and abs(row["own"] - m["l2"]) > 6e-5 or row["line"] is not None and abs(row["line"] - m["nb"]) > 6e-5:
            wrong.append(f"marker {row['name']}")
        if row["own"] is None and not (m["default_not_assessed"] or m["not_assessed_by_method"] or m["l2"] is None):
            wrong.append(f"marker {row['name']}: it has a value")
    for tube in (payload.get("flow") or {}).get("tubes") or []:
        for p in tube["plots"]:
            for side, value in zip("xy", p["own"]):
                if not any(m["l2"] is not None and abs(m["l2"] - value) <= 6e-5 for m in data["vipt"]):
                    wrong.append(f"plot {p['x']} and {p['y']}: {side}")
    for plane in payload.get("map") or []:
        ref, own = data["vip_ref_map"], data["vip_placement"]["planes"][plane["id"]]
        n = [m["id"] for m in ref["planesMeta"]].index(plane["id"])
        raw = list(struct.iter_unpack("<6h", base64.b64decode(ref["coordsI16B64"])))
        want = sorted((p[2 * n], p[2 * n + 1]) for p, code in zip(raw, base64.b64decode(ref["codesU8B64"])) if code in ref["planesMeta"][n]["focusIdx"])
        got = sorted((round(x * 100), round(y * 100)) for g in plane["groups"] for x, y in g["points"])
        if want != got or any(abs(a - b) > 6e-5 for a, b in zip(own, plane["own"])):
            wrong.append(f"map {plane['id']}: a place")
    held = data.get("expression_reference") or {"marks": [], "status": None}
    marked = {m["name"]: m for m in held["marks"]}
    rows = (payload.get("expression") or {}).get("rows") or []
    if len(rows) != len(marked) or any(row != marked.get(row["name"]) or (row["z"] > 0) != (row["side"] == "+") for row in rows) or rows and held["status"] != tool_tables.ASSESSED:
        wrong.append("predicted expression: its genes are not those the tool marks")
    return wrong + check_marrow(payload, data)


def check_marrow(payload, data) -> list:
    wrong, panel = [], data.get("marrowPanel") or {}
    for row in (payload.get("populations") or {}).get("rows") or []:
        own = panel["lines"][row["line"]]
        if [row[k] for k in tool_tables.SHARES] != [own[k] for k in tool_tables.SHARES] or row["reads"] not in (own.get("reads"), panel["informative_reads"]):
            wrong.append(f"marrow panel, {row['line']}")
        if row["word"] and row["word"] not in [own.get("word"), *panel["words"].values()]:
            wrong.append(f"marrow panel, {row['line']}: its word is not the tool's")
    drawn = payload.get("marrow_map")
    if drawn:
        said = panel["picture"]
        want = sorted(tuple(sorted(x for x in p if not isinstance(x, str))) for p in said["points"])
        if want != sorted(tuple(sorted(p)) for g in drawn["groups"] for p in g["points"]) or drawn["own"] != said["own"] or drawn["open"] != (said["outcome"] == OPEN):
            wrong.append("marrow map: a place")
    return wrong


def check_signatures(entry, data) -> list:
    """What the report says of the signatures against the file of the tool."""
    return signature_rows.check(entry["signatures"], data) if entry and entry.get("signatures") else []
