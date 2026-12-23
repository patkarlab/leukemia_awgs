#!/usr/bin/env python3
"""
copy_number_karyotype.py

The karyotype of one hypothesis of the copy number fit: chromosome count, the
line, and the list of abnormalities with their evidence. Used by
copy_number_fit.py for every hypothesis, so that choosing another hypothesis
changes the karyotype and every copy state with it.

How the line is built (general rules; the numbers are rows of the rules table):

  baseline      the copy state of most scored bins of the hypothesis. The line
                describes changes against it and names it when it is not two
                ("<4n>").
  count         for each autosome the copies at its centromere (the median of
                the bins on both sides), plus the copies of X, plus one Y in a
                male. Y is not fitted.
  whole         a chromosome with at least whole_chromosome_min_share of its
                bins in one state other than the baseline: "+N" or "-N", once
                per copy.
  arm           the same for an arm of a chromosome that is not whole:
                "del(Nq)" or "gain(Nq)".
  part of arm   a segment of at least min_segment_bins inside an arm:
                "del(Nq:a-b Mb)" or "gain(Nq:a-b Mb)". Inside a chromosome
                that is changed as a whole, a part in another state is
                written after it, against the copies of that chromosome.
  one parent    the baseline number of copies, all from one parent, where the
                allele evidence was assessed: "cnLOH(Nq)".
  short         segments shorter than min_segment_bins are counted, not listed;
                they are in the segment table.

Names of chromosome-count classes and of lesions come from two asset tables.
Neither this script nor the fit names a gene, a lesion or a class.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from copy_number_tables import chrom_key, die, number, read_table  # noqa: E402

__version__ = "0.1.0"

CLASS_COLUMNS = ["class", "min_chromosomes", "max_chromosomes", "status", "basis", "source"]
LESION_COLUMNS = ["lesion", "chrom", "arm", "kind", "part_of_arm_counts", "group", "status", "basis", "source"]


def read_classes(path) -> list:
    rows = read_table(path)
    if not rows or list(rows[0].keys()) != CLASS_COLUMNS:
        die(f"{path}: the header must be {' '.join(CLASS_COLUMNS)}")
    for r in rows:
        if not r["basis"].strip() or not r["status"].strip():
            die(f"{path}: the class '{r['class']}' has no status or no basis")
    return [(r["class"], int(r["min_chromosomes"]), int(r["max_chromosomes"])) for r in rows]


def read_lesions(path) -> list:
    rows = read_table(path)
    if not rows or list(rows[0].keys()) != LESION_COLUMNS:
        die(f"{path}: the header must be {' '.join(LESION_COLUMNS)}")
    for r in rows:
        if not r["basis"].strip() or not r["status"].strip():
            die(f"{path}: the lesion '{r['lesion']}' has no status or no basis")
        if r["arm"] not in ("p", "q", "whole") or r["kind"] not in ("loss", "gain"):
            die(f"{path}: the lesion '{r['lesion']}' has a bad arm or kind")
    return rows


def class_of(count: int, classes: list) -> str:
    for name, lo, hi in classes:
        if lo <= count <= hi:
            return name
    return "no class of the table covers this count"


def lesion_names(chrom: str, scope: str, arm: str, kind: str, lesions: list) -> list:
    """Rows of the lesion table that an abnormality matches: (lesion, group)."""
    out = []
    for r in lesions:
        if r["chrom"] != chrom or r["kind"] != kind:
            continue
        if scope == "whole":
            hit = True
        elif scope == "arm":
            hit = r["arm"] == arm
        else:
            hit = r["arm"] == arm and r["part_of_arm_counts"] == "yes"
        if hit and (r["lesion"], r["group"]) not in out:
            out.append((r["lesion"], r["group"]))
    return out


def named_change(seg: dict, abnormalities: list):
    """The change of a karyotype record that covers more than half of a row of the segment table,
    or None. Of several, the one that covers most."""
    s, e = int(seg["start"]), int(seg["end"])
    best, cover = None, 0
    for a in abnormalities:
        if a["chrom"] != seg["chrom"]:
            continue
        overlap = min(e, int(a["end"])) - max(s, int(a["start"]))
        if overlap > cover:
            best, cover = a, overlap
    return best if best is not None and 2 * cover > e - s else None


def read_against(seg: dict, abnormalities: list, baseline: int, x_count: int, single_x: bool) -> int:
    """The copies against which the karyotype reads a row of the segment table. For a row inside a
    gain or loss of the record: the copies of that change before it (its copies less, or plus, the
    copies changed). For any other row: the baseline, or on the single X of a male the X of the sex
    string."""
    best = named_change(seg, abnormalities)
    if best is not None and best["kind"] in ("gain", "loss"):
        changed = int(best["copies_changed"])
        return int(best["total_copies"]) - changed if best["kind"] == "gain" else int(best["total_copies"]) + changed
    return x_count if single_x else baseline


def kind_of(seg: dict, abnormalities: list, baseline: int, x_count: int, single_x: bool) -> str:
    """What the karyotype of a hypothesis calls a row of its segment table: loss, gain, one parent or
    unchanged. `abnormalities` is the list of its karyotype record, `baseline` its baseline copies,
    `x_count` the X of its sex string; `single_x` says that the row lies on the single X of a male."""
    best = named_change(seg, abnormalities)
    if best is not None:
        return best["kind"]
    if seg["takes_part_in_choice"] == "yes":
        return "unchanged"
    # a short segment, which the karyotype line does not list: by its own copies
    total = number(seg["total_copies"])
    if total is None:
        return "unchanged"
    ref = x_count if single_x else baseline
    if total > ref:
        return "gain"
    if total < ref:
        return "loss"
    if not single_x and total >= 2 and seg["minor_copies"].strip() == "0":
        return "one parent"
    return "unchanged"


def short_name(chrom: str) -> str:
    return chrom[3:] if chrom.startswith("chr") else chrom


def describe(sample, h: dict, seg_rows: list, scorer, classes: list, lesions: list, rules) -> dict:
    """Chromosome count, line and abnormality list of one hypothesis."""
    cnv = scorer.cnv
    total = cnv[h["states_all"]].round().astype(int)
    minor = h["minor_all"]
    base = int(round(cnv[h["baseline_state"]]))
    share_min = rules.f("whole_chromosome_min_share")
    flank = rules.i("centromere_flank_bins")
    min_bins = rules.i("min_segment_bins")
    abn, count, cautions = [], 0, []

    def evidence(a, b):
        for r in seg_rows:
            if r["chrom"] == sample.chrom[a] and int(r["start"]) <= int(sample.start[a]) \
                    and int(r["end"]) >= int(sample.end[b]):
                return {k: r[k] for k in ("log2_median", "log2_predicted", "on_target_sites",
                                          "on_target_minor_share", "on_target_predicted", "two_read_sites",
                                          "two_read_rate", "two_read_predicted", "readings_agree",
                                          "state_rests_on", "cell_fraction_from_depth")}
        return {"note": "spans more than one segment; see the arm table"}

    def add(label, chrom, scope, arm, kind, tot, mn, a, b, copies=1):
        names = lesion_names(chrom, scope, arm, kind, lesions) if kind in ("loss", "gain") else []
        abn.append({
            "label": label, "chrom": chrom, "scope": scope, "arm": arm, "kind": kind, "total_copies": int(tot),
            "minor_copies": int(mn) if mn is not None and mn >= 0 else "not assessed",
            "start": int(sample.start[a]), "end": int(sample.end[b]), "bins": int(b - a + 1),
            "copies_changed": int(copies), "evidence": evidence(a, b),
            "named_lesion": "; ".join(n for n, _ in names) if names else "none",
            "lesion_group": "; ".join(sorted({g for _, g in names})) if names else "none",
        })

    def modal(values):
        v = values[values >= 0]
        return int(np.bincount(v).argmax()) if len(v) else None

    def parts(ia, name, ch, arm, against, one_parent):
        """Long runs of one state inside an arm: a gain or loss where the copies differ from
        `against`; with `one_parent`, also a run at unchanged copies that are all from one parent."""
        ta = total[ia]
        run_start = 0
        for j in range(1, len(ia) + 1):
            if j == len(ia) or ta[j] != ta[run_start] or ia[j] != ia[j - 1] + 1:
                ra, rb, rt = int(ia[run_start]), int(ia[j - 1]), int(ta[run_start])
                rm = modal(minor[ra: rb + 1])
                span = f"{int(sample.start[ra]) // 1_000_000}-{int(sample.end[rb]) // 1_000_000} Mb"
                if rb - ra + 1 >= min_bins and rt != against:
                    kind = "gain" if rt > against else "loss"
                    lab = f"{'gain' if kind == 'gain' else 'del'}({name}{arm}:{span})"
                    labels.append(lab)
                    add(lab, ch, "part of arm", arm, kind, rt, rm, ra, rb, abs(rt - against))
                elif rb - ra + 1 >= min_bins and one_parent and rt >= 2 and rm == 0:
                    labels.append(f"cnLOH({name}{arm}:{span})")
                    add(f"cnLOH({name}{arm}:{span})", ch, "part of arm", arm, "one parent", rt, 0, ra, rb)
                run_start = j

    labels = []
    for ch in sorted(set(sample.chrom), key=chrom_key):
        idx = np.where(sample.chrom == ch)[0]
        a0, b0 = int(idx.min()), int(idx.max())
        single_x = ch == sample.x_name and sample.male
        ref = max(1, base // 2) if single_x else base
        t = total[idx]
        arms = sample.arm[idx]
        cut = int(np.argmax(arms == "q")) if (arms == "q").any() and (arms == "p").any() else 0
        near = np.r_[t[max(0, cut - flank): cut], t[cut: cut + flank]]
        copies = int(np.median(near)) if len(near) else int(np.median(t))
        count += copies
        name = short_name(ch)
        t_mode = int(np.bincount(t).argmax())
        whole = float(np.mean(t == t_mode)) >= share_min
        if whole and t_mode != ref:
            kind = "gain" if t_mode > ref else "loss"
            n = abs(t_mode - ref)
            labels += [("+" if kind == "gain" else "-") + name] * n
            add(("+" if kind == "gain" else "-") + name, ch, "whole", "whole", kind, t_mode, modal(minor[idx]),
                a0, b0, n)
            # what is left of the chromosome in another state: written against its own copies
            for arm in ("p", "q"):
                parts(idx[arms == arm], name, ch, arm, t_mode, False)
            continue
        if whole and not single_x and t_mode >= 2 and modal(minor[idx]) == 0:
            labels.append(f"cnLOH({name})")
            add(f"cnLOH({name})", ch, "whole", "whole", "one parent", t_mode, 0, a0, b0)
            for arm in ("p", "q"):
                parts(idx[arms == arm], name, ch, arm, t_mode, False)
            continue
        ref_ch = copies if not whole else ref
        if single_x:
            # The single X of a male that is not at one level over its length: its arms and
            # parts are written against the count that the sex string shows for it, the most
            # common level of X. Read against the count expected of a male at this ploidy,
            # the same copies were named twice (in the sex string and as a gain of an arm),
            # and a part could be called a loss with no copy lost.
            ref = ref_ch = t_mode
        for arm in ("p", "q"):
            ia = idx[arms == arm]
            if len(ia) == 0:
                continue
            ta = total[ia]
            a_mode = int(np.bincount(ta).argmax())
            arm_whole = float(np.mean(ta == a_mode)) >= share_min
            aa, ab = int(ia.min()), int(ia.max())
            if arm_whole and a_mode != ref and len(ia) >= min_bins:
                kind = "gain" if a_mode > ref else "loss"
                lab = f"{'gain' if kind == 'gain' else 'del'}({name}{arm})"
                labels.append(lab)
                add(lab, ch, "arm", arm, kind, a_mode, modal(minor[ia]), aa, ab, abs(a_mode - ref))
                continue
            if arm_whole and not single_x and a_mode >= 2 and modal(minor[ia]) == 0 and len(ia) >= min_bins:
                labels.append(f"cnLOH({name}{arm})")
                add(f"cnLOH({name}{arm})", ch, "arm", arm, "one parent", a_mode, 0, aa, ab)
                continue
            # parts of the arm: long runs of one state other than the reference of the chromosome
            parts(ia, name, ch, arm, ref_ch, not single_x)
    if sample.male:
        y_copies = max(1, base // 2)
        count += y_copies
        x_idx = np.where(sample.chrom == sample.x_name)[0]
        x_copies = int(np.bincount(total[x_idx]).argmax()) if len(x_idx) else 1
        sex = "X" * x_copies + "Y" * y_copies
        cautions.append(f"Y is not fitted: {y_copies} Y counted in a male, half of the {base} copies that most "
                        "of the genome holds under this hypothesis, at least one")
    else:
        x_idx = np.where(sample.chrom == sample.x_name)[0]
        x_copies = int(np.bincount(total[x_idx]).argmax()) if len(x_idx) else 2
        sex = "X" * max(x_copies, 1)
        cautions.append("sex female or not determined: X is read against two copies")
    labels = [lab for lab in labels if not lab.lstrip("+-").startswith("X")] if sample.male else labels
    short = [r for r in seg_rows if r["takes_part_in_choice"] == "no"]
    short_art = sum("candidate reference artefact" in r["flags"] for r in short)
    level = "" if base == 2 else f"<{base}n>"
    line = ",".join([f"{count}{level}", sex] + labels)
    tail = []
    if short:
        tail.append(f"{len(short)} segment(s) under {min_bins} Mb not listed"
                    + (f", {short_art} of them candidate reference artefacts" if short_art else ""))
    if base != 2:
        tail.append(f"changes are written against {base} cop{'y' if base == 1 else 'ies'}")
    if h["flat"]:
        tail.append("no altered segment; purity not estimable from copy number")
    if tail:
        line += " [" + "; ".join(tail) + "]"
    return {
        "hypothesis": h["id"], "chromosomes": int(count), "baseline_copies": base, "sex_chromosomes": sex,
        "line": line, "class": class_of(int(count), classes), "abnormalities": abn,
        "abnormality_count": len(abn), "altered_segments": int(h["altered_long_segments"]),
        "short_segments": len(short), "short_segments_candidate_artefacts": int(short_art), "cautions": cautions,
        "version": __version__,
    }
