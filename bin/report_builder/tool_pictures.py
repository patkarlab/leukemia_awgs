#!/usr/bin/env python3
"""
tool_pictures.py

The pictures of the methylation tool, drawn by the report: which there are, what
each is made of, and why one is not shown. The values are those the tool wrote;
nothing is worked out here but the order of the reference cases by their score and
the distance of the sample from their middle, both as the tool's own page has them.

  assets/report_tool_pictures.tsv   the pictures, their order, their words and
                                    what each needs
  assets/report_flow_plots.tsv      the pairs of markers of the virtual flow plots
  assets/report_drawing_rules.tsv   how many genes, colours, limits and words

The values of the tool come through one reader, `read_figures`: from a file of
figures (JSON, plain or compressed) or from the data its page carries
(window.__REPORT_DATA). Both have the same names (NAMES). A name that is missing
leaves out the pictures that need it, and the report says which.

A picture is shown only where the tool's own quality check passed, and a signature
only where the tool says that it applies to the lineage. Neither the share of
blasts the sample sheet states nor a level the tool chose by it is handed on.

`check` holds what was written against the file of the tool, value by value and by
another way than the one that made it.
"""

from __future__ import annotations

import base64
import gzip
import json
import math
import struct
import sys
from array import array
from pathlib import Path

import report_config

FILE, FLOW_FILE = "report_tool_pictures.tsv", "report_flow_plots.tsv"
COLUMNS = ["picture", "order", "kind", "title", "needs", "about"]
FLOW_COLUMNS = ["tube", "label", "order", "gene_x", "name_x", "gene_y", "name_y"]
KINDS = ("expression", "signatures", "phenotype", "flow", "map", "populations")
NAMES = ("sample", "sig_detail", "vipt", "ellipses", "vip_ref_map", "vip_placement")
PAGE_MARK = "window.__REPORT_DATA"
SOURCE = "methylation_page"
# Of a marker and of the sample the reader keeps these and no more. What the page
# says of the share of blasts, stated or chosen, is left where it is.
OF_MARKER = ("cd", "gene", "sym", "g7", "plot_genes", "l2", "sd", "nb", "biaxial_nb", "default_not_assessed", "not_assessed_by_method",
             "plot_axis_only", "is_entity_pointer", "no_call_allowed", "summary_continuous_only", "no_line_reading", "ref_q")
MISSING = 255                    # a cell of a reference case without a value


class PictureError(report_config.ConfigError):
    pass


# -------------------------------------------------------------------- the tables

def read(assets):
    """{pictures: [...], tubes: [...]}, or None where the folder of assets has none."""
    paths = [Path(assets) / FILE, Path(assets) / FLOW_FILE]
    if not all(p.is_file() for p in paths):
        return None
    pictures = []
    for row in report_config.read_asset(paths[0], COLUMNS):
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
    tubes = {}
    for row in report_config.read_asset(paths[1], FLOW_COLUMNS):
        tube = tubes.setdefault(row["tube"], {"id": row["tube"], "label": row["label"], "plots": []})
        if tube["label"] != row["label"]:
            raise PictureError(f"{FLOW_FILE}, {row['tube']}: one group of plots has one label")
        tube["plots"].append((report_config.whole(row["order"], f"{FLOW_FILE}, {row['tube']}"),
                              {k: row[k] for k in ("gene_x", "name_x", "gene_y", "name_y")}))
    for tube in tubes.values():
        tube["plots"] = [p for _n, p in sorted(tube["plots"], key=lambda t: t[0])]
    return {"pictures": [{k: v for k, v in p.items() if k != "order"} for p in pictures], "tubes": list(tubes.values())}


# -------------------------------------------------------------- the one reader

def kept(held):
    """The parts of what the tool wrote that the pictures are made of."""
    out = {n: held[n] for n in NAMES if n in held}
    if "sample" in out:
        own = out["sample"] or {}
        out["sample"] = {"qc": {"passed": (own.get("qc") or {}).get("passed")}, "defaultTubeId": own.get("defaultTubeId")}
    if "vipt" in out:
        out["vipt"] = [{k: m.get(k) for k in OF_MARKER} for m in out["vipt"] or []]
    return out


def read_figures(paths):
    """{name: value} of what the tool wrote for its figures, or None where none of the
    files holds any: a file of figures goes before the page."""
    paths = [Path(p) for p in paths]
    for path in paths:
        if path.name.endswith((".json", ".json.gz")):
            with (gzip.open if path.name.endswith(".gz") else open)(path, "rt", encoding="utf-8") as fh:
                held = json.load(fh)
            if isinstance(held, dict) and any(n in held for n in NAMES):
                return kept(held)
    for path in paths:
        if path.suffix == ".html":
            text = path.read_text(encoding="utf-8")
            at = text.find(PAGE_MARK)
            if at < 0:
                continue
            try:
                held, _end = json.JSONDecoder().raw_decode(text, text.index("{", at))
            except ValueError as exc:
                raise PictureError(f"{path.name}: the data of the page cannot be read ({exc})") from exc
            return kept(held)
    return None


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
    """(the signatures that apply, [[label, why not]])."""
    detail, out, left = data["sig_detail"], [], []
    for key, sig in detail["signatures"].items():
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


def flow(data, tubes):
    """The plots of each group whose two markers the tool predicts."""
    def of(gene):
        return next((m for m in data["vipt"] if not m["not_assessed_by_method"] and m["l2"] is not None
                     and gene in [m["gene"], m["sym"]] + list(m.get("plot_genes") or [])), None)
    out = []
    for tube in tubes:
        plots = []
        for p in tube["plots"]:
            x, y = of(p["gene_x"]), of(p["gene_y"])
            if x is None or y is None:
                continue
            ex, ey = data["ellipses"].get(p["gene_x"]), data["ellipses"].get(p["gene_y"])
            plots.append({"x": p["name_x"], "y": p["name_y"], "own": [rounded(x["l2"]), rounded(y["l2"])], "sd": [rounded(x["sd"]), rounded(y["sd"])],
                          "line": [line_of(x, "biaxial_nb"), line_of(y, "biaxial_nb")], "not_for_lineage": [x["default_not_assessed"], y["default_not_assessed"]],
                          "ends": [ex["b"] if ex else [-0.8, 10.4], ey["b"] if ey else [-0.8, 10.4]],
                          "groups": [[k, *[rounded(v) for v in ex["lin"][k]], *[rounded(v) for v in ey["lin"][k]]] for k in ex["lin"] if k in ey["lin"]] if ex and ey else []})
        if plots:
            out.append({"id": tube["id"], "label": tube["label"], "plots": plots})
    start = (data.get("sample") or {}).get("defaultTubeId")
    return {"tubes": out, "start": start if any(t["id"] == start for t in out) else out[0]["id"] if out else None}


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

def make(cfg, inputs, built, rules):
    """(entry of the manifest, {file: payload}), or (None, {}) without the tables of this
    module or without the add-on. `built` holds the ids of the tables of the report."""
    held = read(cfg.assets)
    paths = inputs.get(SOURCE, [])
    tables = {n[6:] for p in (held or {}).get("pictures", []) for n in p["needs"] if n.startswith("table:")}
    if held is None or not paths and not tables & set(built):
        return None, {}
    cfg.files["tool_pictures"], cfg.files["flow_plots"] = cfg.assets / FILE, cfg.assets / FLOW_FILE
    words = rules["label"]
    data = read_figures(paths) if paths else None
    entry = {"pictures": [], "absent": [n for n in NAMES if n not in (data or {})], "file": None}
    passed = ((data or {}).get("sample") or {}).get("qc", {}).get("passed")
    payload = {}
    for p in held["pictures"]:
        one = {"id": p["id"], "kind": p["kind"], "title": p["title"], "about": p["about"], "why": None, "left": []}
        lacking = [n for n in p["needs"] if (n[6:] not in built if n.startswith("table:") else n not in (data or {}))]
        if data is None or passed is None:
            one["why"] = words["tool_no_figures"]
        elif not passed:
            one["why"] = words["tool_quality"]
        elif lacking:
            one["why"] = words["tool_lacks"].replace("{names}", ", ".join(lacking))
        elif p["kind"] == "signatures":
            payload["signatures"], one["left"] = signatures(data, words)
            one["parts"] = [[s["key"], s["label"]] for s in payload["signatures"]]
        elif p["kind"] == "phenotype":
            payload["phenotype"] = phenotype(data)
        elif p["kind"] == "flow":
            payload["flow"] = flow(data, held["tubes"])
            one["parts"], one["start"] = [[t["id"], t["label"]] for t in payload["flow"]["tubes"]], payload["flow"]["start"]
        elif p["kind"] == "map":
            payload["map"], one["left"] = planes(data, words)
            one["parts"] = [[m["id"], m["title"]] for m in payload["map"]]
        if one["why"] is None and one.get("parts") == []:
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
    return wrong
