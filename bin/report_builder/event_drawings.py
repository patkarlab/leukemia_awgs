#!/usr/bin/env python3
"""
event_drawings.py

What the drawing of a rearrangement shows, worked out from the records of the
callers and the exons of the genes: which kind of event it is, whether its
orientation is settled, which chromosomes the junctions make, which exons are
joined, missing or repeated, and whether the reading frame is kept. The page
draws what stands here (assets/js/report_drawings.js) and works nothing out.

A drawing states no more than the tables do:

  orientation   two signs, one per end: + where the part before the break
                stays (it runs up to the break), - where the part after it
                stays. Each caller states its own. +- and -+ are the two
                junctions of one exchange, and so are ++ and --. Callers that
                state orientations of both pairs disagree: the breaks are
                drawn and nothing is built from them. The same holds where no
                caller says which of two orientations it saw.
  joined gene   only where one end keeps the start of its gene and the other
                the end of its gene, both ends lie in a transcript, and
                neither is an element (a class of the anchor that the rules
                name, a band, a locus without a transcript).
  frame         only where both breaks lie between coding exons of transcripts
                whose coding sequence is a whole number of codons: the bases
                before the junction and after it then decide. Anywhere else
                nothing is said.
  exon numbers  those of the whole transcript in the table of exons, as the
                gene-level step numbers them.

No gene, sample or case is named here. Limits and classes come from
assets/report_drawing_rules.tsv.
"""

from __future__ import annotations

import bisect
import gzip
import re

import table_view

TWO_SIGNS = re.compile(r"(?<![+-])([+-])([+-])(?![+-])")
PAIR_OF = {"+-": "one strand", "-+": "one strand", "++": "two strands", "--": "two strands"}
MIRROR = {"+-": "-+", "-+": "+-", "++": "--", "--": "++"}
WITHIN = {"DEL": ("deletion", "+-"), "DUP": ("duplication", "-+"), "INV": ("inversion", None), "INS": ("insertion", None)}
SEPARATORS = re.compile(r"[/+,_]")


class DrawingError(Exception):
    pass


# ---------------------------------------------------------------------- exons

class Transcript:
    """One transcript at one place of one reference: its exons in the order of
    the transcript, exon 1 first."""

    __slots__ = ("chrom", "start", "end", "strand", "gene", "name", "basis", "exons", "coding", "stumps")

    def __init__(self, cells: dict):
        self.chrom, self.strand, self.gene = cells["chrom"], cells["strand"], cells["gene"]
        self.name, self.basis = cells["transcript"], cells["basis"]
        self.start, self.end = int(cells["start"]), int(cells["end"])
        self.exons = list(zip(map(int, cells["exon_starts"].split(",")), map(int, cells["exon_ends"].split(","))))
        self.coding = None if cells["coding_start"] == "none" else (int(cells["coding_start"]), int(cells["coding_end"]))
        self.stumps = {}

    def record(self) -> dict:
        out = {"chrom": self.chrom, "strand": self.strand, "transcript": self.name, "basis": self.basis,
               "starts": [s for s, _ in self.exons], "ends": [e for _, e in self.exons],
               "coding": list(self.coding) if self.coding else None}
        return dict(out, stumps=self.stumps) if self.stumps else out

    def stump_of(self, whole) -> dict:
        """{exon: {held, part}}: the exons this place holds a part of only,
        against a whole copy of the transcript. The part is "last" or "first"
        where the coding sequence settles which end is there: the stump holds
        none of it, and the other end of the whole exon does. Else "some"."""
        out = {}
        for n, ((s, e), (ws, we)) in enumerate(zip(self.exons, whole.exons), 1):
            held = e - s
            if held >= we - ws:
                continue
            part, coded = "some", whole.coding if not self.coding else None
            if coded:
                ends = [(ws, ws + held), (we - held, we)]
                first, last = ends if whole.strand == "+" else reversed(ends)
                reads = [min(b, coded[1]) > max(a, coded[0]) for a, b in (first, last)]
                part = {(True, False): "last", (False, True): "first"}.get(tuple(reads), "some")
            out[n] = {"held": held, "part": part}
        return out

    def coding_bases(self) -> list:
        """The coding bases of each exon."""
        if not self.coding:
            return [0] * len(self.exons)
        low, high = self.coding
        return [max(0, min(e, high) - max(s, low)) for s, e in self.exons]

    def place(self, position: int) -> dict:
        """Where a base counted from 1 lies on the transcript: inside exon n,
        or between exon n and the next."""
        at = position - 1
        for n, (s, e) in enumerate(self.exons, 1):
            if s <= at < e:
                return {"exon": n}
        before = [n for n, (s, e) in enumerate(self.exons, 1) if (e <= at if self.strand == "+" else s > at)]
        return {"after": max(before) if before else 0}


# How the basis of a transcript begins that no annotation places, but its
# sequence (bin/derive_transcript_exons.py, --placed).
BASIS_PLACED = "placed by sequence"


def mark_stumps(tables) -> None:
    """A transcript that was placed by its sequence, because its reference
    holds a part of it only: which of its exons are stumps, against the copy
    of the same transcript with the most bases on any reference."""
    every = [t for table in tables for held in table.by_gene.values() for t in held]
    placed = [t for t in every if t.basis.startswith(BASIS_PLACED)]
    for t in placed:
        copies = [c for c in every if c not in placed and c.name.split(".")[0] == t.name.split(".")[0]
                  and c.gene.upper() == t.gene.upper() and len(c.exons) == len(t.exons)]
        if copies:
            t.stumps = t.stump_of(max(copies, key=lambda c: sum(e - s for s, e in c.exons)))


class Exons:
    """The table of exons of one reference (bin/derive_transcript_exons.py)."""

    def __init__(self, path):
        self.by_gene, self.by_chrom, header = {}, {}, None
        opener = gzip.open if str(path).endswith(".gz") else open
        with opener(path, "rt") as fh:
            for line in fh:
                if line.startswith("#") or not line.strip():
                    continue
                cells = line.rstrip("\n").split("\t")
                if header is None:
                    header = cells
                    continue
                one = Transcript(dict(zip(header, cells)))
                self.by_gene.setdefault(one.gene.upper(), []).append(one)
                self.by_chrom.setdefault(one.chrom, []).append(one)
        if header is None:
            raise DrawingError(f"{path}: no table of exons")
        self._starts, self._reach = {}, {}
        for chrom, held in self.by_chrom.items():
            held.sort(key=lambda t: (t.start, t.end))
            self._starts[chrom] = [t.start for t in held]
            self._reach[chrom] = max(t.end - t.start for t in held)

    def of(self, gene, chrom):
        """The transcript of a gene on a chromosome, or None."""
        return next((t for t in self.by_gene.get(str(gene).upper(), []) if t.chrom == chrom), None)

    def over(self, chrom, start, end) -> list:
        """The transcripts that share a base with [start, end), by place."""
        held = self.by_chrom.get(chrom, [])
        if not held:
            return []
        first = bisect.bisect_left(self._starts[chrom], start - self._reach[chrom])
        last = bisect.bisect_left(self._starts[chrom], end)
        return [t for t in held[first:last] if t.end > start]


# ----------------------------------------------------------------- the records

def signs(cell: str, swapped: bool):
    """(the orientations a caller states, whether it leaves open which of
    them it saw), with the ends in the order of the event."""
    found = ["".join(reversed(m)) if swapped else "".join(m) for m in TWO_SIGNS.findall(str(cell))]
    return found, " or " in str(cell)


def orientation_of(records, columns, words) -> dict:
    """{settled, tokens, why} of the records of an event between two
    chromosomes, or of an inversion: what the callers state together."""
    clear, pairs, stated = [], set(), 0
    for record in records:
        if str(record["cells"].get("caller_orientations_agree", "")).strip() == "no":
            return {"settled": False, "tokens": [], "why": words["callers_disagree"]}
        for column in columns:
            found, open_which = signs(record["cells"].get(column, ""), record["swapped"])
            stated += bool(found)
            pairs.update(PAIR_OF[t] for t in found)
            if not open_which:
                clear += [t for t in found if t not in clear]
    if len(pairs) > 1:
        return {"settled": False, "tokens": [], "why": words["callers_disagree"]}
    if not clear:
        return {"settled": False, "tokens": [], "why": words["orientation_open" if stated else "orientation_none"]}
    return {"settled": True, "tokens": clear, "why": ""}


def reads_of(record) -> float:
    number = table_view.to_number(record["cells"].get("support_reads", ""))
    return number if number is not None else 0.0


def ends_of(token, records, columns):
    """The place of both ends as the records that state this orientation give
    them: those that state it alone before those that hold both junctions of
    an exchange; of these the one with the most reads."""
    def rank(record):
        found = {t for c in columns for t in signs(record["cells"].get(c, ""), record["swapped"])[0]
                 if not signs(record["cells"].get(c, ""), record["swapped"])[1]}
        return (token in found) * 2 + (found == {token}), reads_of(record)
    best = max(records, key=rank)
    return best["a"], best["b"]


# ------------------------------------------------------------- genes at an end

def tokens_of(label) -> list:
    return [t.strip().upper() for t in SEPARATORS.split(str(label)) if t.strip()]


def end_model(chrom, position, label, source, band, anchors, exons, element) -> dict:
    """What lies at an end: the transcript the break is in, or the nearest of
    the genes the annotation names there, with its distance; the band and the
    label where no gene of the label has a transcript."""
    out = {"chrom": chrom, "pos": position, "band": band, "label": label, "gene": None, "inside": False,
           "distance": None, "element": element}
    named = tokens_of(label)
    inside = exons.over(chrom, position - 1, position)
    wanted = [t for t in anchors if t in named] + named
    held = [t for t in inside if t.gene.upper() in wanted]
    held.sort(key=lambda t: wanted.index(t.gene.upper()))
    if held:
        out.update(gene=held[0].gene, inside=True, distance=0)
        return out
    near = [(max(t.start - position, position - t.end, 0), wanted.index(g), t)
            for g in dict.fromkeys(wanted) for t in [exons.of(g, chrom)] if t]
    if near:
        near.sort(key=lambda n: ((n[2].gene.upper() not in anchors), n[0], n[1]))
        out.update(gene=near[0][2].gene, distance=near[0][0])
        if near[0][0] and inside:
            out["lies_in"] = inside[0].gene
    elif inside and source != "cytoband":
        out.update(gene=inside[0].gene, inside=True, distance=0)
    elif inside:
        out["lies_in"] = inside[0].gene
    return out


def kept_part(transcript, sign) -> str:
    """Which part of its gene an end keeps: its start or its end."""
    return "start" if (sign == "+") == (transcript.strand == "+") else "end"


def frame_of(five, last, three, first):
    """"kept" or "lost" where the reading frame across a junction between two
    exons can be worked out, else None."""
    a, b = five.coding_bases(), three.coding_bases()
    if not sum(a) or not sum(b) or sum(a) % 3 or sum(b) % 3:
        return None
    # The last exon before the junction and the first after it have to be coding,
    # with the start of the first gene's sequence before the junction and the
    # end of the second gene's after it, and neither cut by the junction.
    if not a[last - 1] or not b[first - 1] or not sum(a[last:]) or not sum(b[:first - 1]):
        return None
    return "kept" if sum(a[:last]) % 3 == sum(b[:first - 1]) % 3 else "lost"


def joined_gene(token, a, b, exons, words):
    """The gene two ends make when they are joined, or the reason there is
    none: {five, three, frame} or {why}."""
    first, second = exons.of(a["gene"], a["chrom"]), exons.of(b["gene"], b["chrom"])
    parts = {kept_part(first, token[0]): (first, a), kept_part(second, token[1]): (second, b)}
    if len(parts) != 2:
        only = next(iter(parts))
        return {"why": words["both_keep_start" if only == "start" else "both_keep_end"]}
    out = {}
    for part, key in (("start", "five"), ("end", "three")):
        transcript, end = parts[part]
        place = transcript.place(end["pos"])
        last = len(transcript.exons)
        if "exon" in place:
            exon, cut = place["exon"], True
        else:
            exon, cut = (place["after"], False) if part == "start" else (place["after"] + 1, False)
            if not 1 <= exon <= last:
                return {"why": words["break_outside"]}
        out[key] = {"gene": transcript.gene, "exon": exon, "cut": cut, "exons": last, "pos": end["pos"],
                    "chrom": transcript.chrom}
    if not out["five"]["cut"] and not out["three"]["cut"]:
        frame = frame_of(parts["start"][0], out["five"]["exon"], parts["end"][0], out["three"]["exon"])
        if frame:
            out["frame"] = frame
    return out


# ------------------------------------------------------------------ the events

def touched(transcript, start, end) -> list:
    """The first and the last exon that share a base with [start, end)."""
    hit = [n for n, (s, e) in enumerate(transcript.exons, 1) if s < end and e > start]
    return [min(hit), max(hit)] if hit else []


def stretch_model(kind, chrom, start, end, exons, most) -> dict:
    """The genes a stretch of one chromosome touches, the exons of each that
    lie in it, and whether the stretch lies inside one gene."""
    genes = exons.over(chrom, start, end)
    inside = [t for t in genes if t.start <= start and t.end >= end]
    out = {"start": start, "end": end, "genes": len(genes),
           "touched": [{"gene": t.gene, "exons": touched(t, start, end), "of": len(t.exons),
                        "whole": start <= t.start and end >= t.end} for t in genes[:most]]}
    if inside:
        t = max(inside, key=lambda x: (bool(touched(x, start, end)), len(x.exons)))
        out["inside"] = {"gene": t.gene, "exons": touched(t, start, end), "of": len(t.exons)}
        if kind == "deletion" and out["inside"]["exons"]:
            first, last = out["inside"]["exons"]
            whole = t.exons[first - 1][0] >= start and t.exons[first - 1][1] <= end \
                and t.exons[last - 1][0] >= start and t.exons[last - 1][1] <= end
            if whole and first > 1 and last < len(t.exons):
                frame = frame_of(t, first - 1, t, last + 1)
                if frame:
                    out["inside"]["frame"] = frame
    return out


def event_model(key, name, records, columns, exons, rules, words, reference) -> dict:
    """The model of one event. `records` are its caller records in the order
    of the event: {cells, swapped, a: (chrom, pos), b: (chrom, pos)}, a being
    side A of the event; `columns` the orientation columns of the callers."""
    lead = records[0]
    cells = lead["cells"]
    model = {"key": key, "name": name, "reference": reference, "kind": None, "settled": True, "why": "",
             "ends": [], "junctions": []}
    chrom_a, chrom_b = lead["a"][0], lead["b"][0]
    anchors = tokens_of(cells.get("anchor", ""))
    element_classes = set(rules["element_classes"])

    def side(which):
        """The cells of an end of the lead record: a or b of the record."""
        return ({"a": "b", "b": "a"}[which]) if lead["swapped"] else which

    def end(which, place):
        s = side(which)
        classes = set(tokens_of_classes(cells.get("anchor_class", ""))) & element_classes
        return end_model(place[0], place[1], cells.get(f"gene_{s}", ""), cells.get(f"gene_{s}_source", ""),
                         cells.get(f"band_{s}", ""), anchors, exons, bool(classes))

    places = {(r["a"][0], r["b"][0]) for r in records}
    model["ends"] = [end("a", lead["a"]), end("b", lead["b"])]
    spread = max(max(r[s][1] for r in records) - min(r[s][1] for r in records) for s in ("a", "b"))
    if len(places) > 1 or spread > rules["event_spread_bp"]:
        model.update(kind="between" if chrom_a != chrom_b else "within", settled=False, why=words["more_partners"])
        model["ends"] = [end("a", r["a"]) if n == 0 else dict(
            end_model(r[s][0], r[s][1], r["cells"].get(f"gene_{o}", ""), r["cells"].get(f"gene_{o}_source", ""),
                      r["cells"].get(f"band_{o}", ""), anchors, exons, False))
            for n, (r, s, o) in enumerate(distinct_ends(records, rules["event_spread_bp"]))]
        return model
    if chrom_a == chrom_b:
        kind, fixed = WITHIN.get(cells.get("sv_type", ""), (None, None))
        if kind is None:
            model.update(kind="within", settled=False, why=words["type_unknown"])
            return model
        said = orientation_of(records, columns, words)
        model["kind"] = kind
        wanted = "two strands" if kind == "inversion" else "one strand"
        if said["settled"] and any(PAIR_OF[t] != wanted or (fixed and t != fixed) for t in said["tokens"]) \
                or said["why"] == words["callers_disagree"]:
            model.update(settled=False, why=words["callers_disagree"])
            return model
        low, high = sorted((lead["a"][1], lead["b"][1]))
        if kind == "insertion":
            model["length"] = cells.get("sv_len", "")
            model["stretch"] = stretch_model(kind, chrom_a, low - 1, low, exons, rules["genes_named"])
            return model
        # The last base before a deletion and the first after it are the two ends:
        # what lies between them is gone. A repeated or a turned stretch holds
        # its ends.
        start, stop = (low, high - 1) if kind == "deletion" else (low - 1, high)
        model["stretch"] = stretch_model(kind, chrom_a, start, max(stop, start + 1), exons, rules["genes_named"])
        tokens = [fixed] if fixed else said["tokens"]
        if kind == "inversion":
            model["both_junctions"] = len(set(tokens)) == 2
    else:
        model["kind"] = "between"
        said = orientation_of(records, columns, words)
        if not said["settled"]:
            model.update(settled=False, why=said["why"])
            return model
        tokens = sorted(said["tokens"], key=lambda t: -max(
            (reads_of(r) for r in records if t in {x for c in columns for x in signs(r["cells"].get(c, ""), r["swapped"])[0]}),
            default=0))
    ends = model["ends"]
    drawn = [e for e in ends if e["gene"] and e["inside"] and not e["element"]]
    model["element"] = len(drawn) < 2
    for token in tokens:
        a, b = ends_of(token, records, columns)
        junction = {"signs": token, "a": a[1], "b": b[1]}
        same_gene = ends[0]["gene"] and ends[0]["gene"] == ends[1]["gene"]
        if not model["element"] and not same_gene:
            low_first = chrom_a != chrom_b or lead["a"][1] <= lead["b"][1]
            first, second = (dict(ends[0], pos=a[1]), dict(ends[1], pos=b[1]))
            if not low_first and fixed:
                first, second = second, first
            for e in (first, second):
                t = exons.of(e["gene"], e["chrom"])
                if not t.start < e["pos"] <= t.end:
                    break
            else:
                junction["joined"] = joined_gene(token, first, second, exons, words)
        model["junctions"].append(junction)
    return model


def tokens_of_classes(text) -> list:
    return [t.strip() for t in str(text).split(",") if t.strip()]


def distinct_ends(records, spread) -> list:
    """(record, side of the event, side of the record) of every place the
    records of an event name, places closer than the spread counted once."""
    seen, out = [], []
    for r in records:
        for s in ("a", "b"):
            chrom, position = r[s]
            if any(c == chrom and abs(p - position) <= spread for c, p in seen):
                continue
            seen.append((chrom, position))
            out.append((r, s, {"a": "b", "b": "a"}[s] if r["swapped"] else s))
    return out


def duplication_model(key, gene, chrom, start, length, end, exons, rules, reference) -> dict:
    """The model of a row of a duplication caller: a repeated stretch at one
    place, from its start over its length."""
    stop = end if end is not None and end > start else start + max(1, length) - 1
    out = {"key": key, "name": gene, "reference": reference, "kind": "duplication", "settled": True, "why": "",
           "ends": [], "junctions": [], "element": True, "length": length,
           "stretch": stretch_model("duplication", chrom, start - 1, stop, exons, rules["genes_named"])}
    place = {"chrom": chrom, "band": "", "label": gene, "gene": gene, "inside": True, "distance": 0, "element": False}
    out["ends"] = [dict(place, pos=start), dict(place, pos=stop)]
    return out


def genes_of(model) -> set:
    """(gene, chromosome) of every transcript the drawing of a model reads."""
    out = {(e["gene"], e["chrom"]) for e in model["ends"] if e["gene"]}
    chrom = model["ends"][0]["chrom"] if model["ends"] else None
    out |= {(t["gene"], chrom) for t in (model.get("stretch") or {}).get("touched", [])}
    if (model.get("stretch") or {}).get("inside"):
        out.add((model["stretch"]["inside"]["gene"], chrom))
    return out
