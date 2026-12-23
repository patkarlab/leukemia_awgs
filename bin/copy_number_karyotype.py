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
  expected      the copies a chromosome is expected to hold: the baseline; for
                the single X of a male, and for Y, one for every two copies of
                the baseline, at least one. Y is not fitted.
  count         the copies counted for every chromosome, plus Y in a male.
                A chromosome with at least whole_chromosome_min_share of its
                bins in one state is counted at that state. Any other
                chromosome is counted at the level beside its centromere (the
                median of centromere_flank_bins bins on each side); where the
                two sides differ, at the level between them that is nearest
                to the copies expected, so that an arm lost or gained up to
                the centromere does not change the count. The sex string
                shows the X that was counted ("no X" where none is).
  whole         a chromosome counted at other than the copies expected: "+N"
                or "-N", once per copy. The count is the expected count plus
                and minus these, and nothing else changes it.
  arm           an arm with at least whole_chromosome_min_share of its bins in
                one state other than the copies counted for its chromosome,
                and no segment of at least min_segment_bins left at those
                copies: "del(Nq)" or "gain(Nq)". Where such a segment is
                left, the change does not reach over the arm and is written
                as a part.
  part of arm   a segment of at least min_segment_bins inside an arm, in
                another state than its arm where the arm is written, and than
                the copies counted for its chromosome where it is not:
                "del(Nq:a-b Mb)" or "gain(Nq:a-b Mb)".
  one parent    the expected number of copies, all from one parent, where the
                allele evidence was assessed: "cnLOH(N)", "cnLOH(Nq)" or
                "cnLOH(Nq:a-b Mb)".
  short         segments shorter than min_segment_bins are counted, not listed;
                they are in the segment table.

A gain or a loss is always written against the copies of what holds it: a
chromosome against the copies expected, an arm against the copies counted for
its chromosome, a part against its arm or its chromosome. "-N,gain(Nq:a-b Mb)"
is a chromosome counted as lost with a part of it at one copy more, and that
part can hold the copies most of the genome holds. The copies themselves are
in the segment and arm tables; state_of() reads a row of the segment table by
its own copies against the copies expected.

Every change of the list also says against how many copies it is written
(copies_against) and whether it reaches the end of its arm, the outermost bin
that was read (reaches_end_of_arm). copy_number_iscn.py writes the changes of
this list, one for one, in the notation of ISCN; it decides nothing.

Names of chromosome-count classes and of lesions come from two asset tables.
Neither this script nor the fit names a gene, a lesion or a class.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from copy_number_tables import chrom_key, die, number, read_table  # noqa: E402

__version__ = "0.3.0"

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


def expected_copies(baseline: int, single_x: bool) -> int:
    """The copies a chromosome is expected to hold under a hypothesis: its baseline; for the single
    X of a male, and for Y, one for every two copies of the baseline, at least one."""
    return max(1, baseline // 2) if single_x else baseline


def state_of(seg: dict, baseline: int, single_x: bool) -> str:
    """The state of a row of the segment table by its own copies, against the copies expected of its
    chromosome: loss, gain, one parent (the copies expected, all from one parent) or unchanged.
    `single_x` says that the row lies on the single X of a male. This is not how the karyotype line
    names the row: the line writes a change against the copies of the chromosome or arm that holds
    it."""
    total = number(seg["total_copies"])
    if total is None:
        return "unchanged"
    ref = expected_copies(baseline, single_x)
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
        # the copies the change is written against: those of what holds it
        against = int(tot) - int(copies) if kind == "gain" else int(tot) + int(copies) if kind == "loss" else int(tot)
        if scope == "whole":
            reaches = "not applicable: a whole chromosome"
        else:
            in_arm = np.where((sample.chrom == chrom) & (sample.arm == arm))[0]
            reaches = "yes" if (a == int(in_arm.min()) if arm == "p" else b == int(in_arm.max())) else "no"
        abn.append({
            "label": label, "chrom": chrom, "scope": scope, "arm": arm, "kind": kind, "total_copies": int(tot),
            "minor_copies": int(mn) if mn is not None and mn >= 0 else "not assessed",
            "start": int(sample.start[a]), "end": int(sample.end[b]), "bins": int(b - a + 1),
            "copies_changed": int(copies), "copies_against": against, "reaches_end_of_arm": reaches,
            "evidence": evidence(a, b),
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

    def long_run_at(ia, level):
        """Whether an arm holds at least min_segment_bins neighbouring bins at `level`."""
        run = 0
        for j in range(len(ia)):
            if total[ia[j]] != level:
                run = 0
                continue
            run = run + 1 if run and ia[j] == ia[j - 1] + 1 else 1
            if run >= min_bins:
                return True
        return False

    labels, x_counted = [], None
    for ch in sorted(set(sample.chrom), key=chrom_key):
        idx = np.where(sample.chrom == ch)[0]
        a0, b0 = int(idx.min()), int(idx.max())
        single_x = ch == sample.x_name and sample.male
        ref = expected_copies(base, single_x)
        t = total[idx]
        arms = sample.arm[idx]
        name = short_name(ch)
        t_mode = int(np.bincount(t).argmax())
        whole = float(np.mean(t == t_mode)) >= share_min
        # The copies counted for the chromosome. In one state: that state. Otherwise the level
        # beside the centromere, and where its two sides differ the level between them nearest
        # to the copies expected: an arm lost or gained up to the centromere leaves the count as
        # it is. (The median of both sides together, cut to a whole number, took the lower side.
        # A lost arm then cost a chromosome, and the other arm was written as gained against the
        # copies that were left.) The single X of a male follows the same rule as every other
        # chromosome, against the copies expected of it.
        cut = int(np.argmax(arms == "q")) if (arms == "q").any() and (arms == "p").any() else 0
        sides = [float(np.median(s)) for s in (t[max(0, cut - flank): cut], t[cut: cut + flank]) if len(s)]
        if whole or not sides:
            copies = t_mode
        else:
            copies = min(max(ref, int(np.floor(min(sides)))), int(np.ceil(max(sides))))
        count += copies
        if ch == sample.x_name:
            x_counted = copies
        one_parent_whole = False
        if copies != ref:
            kind = "gain" if copies > ref else "loss"
            n = abs(copies - ref)
            labels += [("+" if kind == "gain" else "-") + name] * n
            add(("+" if kind == "gain" else "-") + name, ch, "whole", "whole", kind, copies,
                modal(minor[idx] if whole else minor[idx][t == copies]), a0, b0, n)
        elif whole and not single_x and copies >= 2 and modal(minor[idx]) == 0:
            one_parent_whole = True
            labels.append(f"cnLOH({name})")
            add(f"cnLOH({name})", ch, "whole", "whole", "one parent", copies, 0, a0, b0)
        # one parent is written at the copies expected only, and not a second time inside a
        # chromosome that is written as from one parent
        loh = copies == ref and not single_x and not one_parent_whole
        # Arms and parts, each against the copies of what holds it: an arm against the copies
        # counted for the chromosome, a part against its arm where the arm is written, and
        # against the chromosome where it is not. An arm is written only where the change
        # reaches over it: with a long run left at the copies of the chromosome it is a part.
        for arm in ("p", "q"):
            ia = idx[arms == arm]
            if len(ia) == 0:
                continue
            ta = total[ia]
            a_mode = int(np.bincount(ta).argmax())
            arm_whole = len(ia) >= min_bins and float(np.mean(ta == a_mode)) >= share_min
            aa, ab = int(ia.min()), int(ia.max())
            if arm_whole and a_mode != copies and not long_run_at(ia, copies):
                kind = "gain" if a_mode > copies else "loss"
                lab = f"{'gain' if kind == 'gain' else 'del'}({name}{arm})"
                labels.append(lab)
                add(lab, ch, "arm", arm, kind, a_mode, modal(minor[ia]), aa, ab, abs(a_mode - copies))
                parts(ia, name, ch, arm, a_mode, False)
            elif arm_whole and a_mode == copies and loh and a_mode >= 2 and modal(minor[ia]) == 0:
                labels.append(f"cnLOH({name}{arm})")
                add(f"cnLOH({name}{arm})", ch, "arm", arm, "one parent", a_mode, 0, aa, ab)
                parts(ia, name, ch, arm, a_mode, False)
            else:
                parts(ia, name, ch, arm, copies, loh)
    if sample.male:
        y_copies = expected_copies(base, True)
        count += y_copies
        sex = "X" * (1 if x_counted is None else x_counted) + "Y" * y_copies
        cautions.append(f"Y is not fitted: {y_copies} Y counted in a male, half of the {base} copies that most "
                        "of the genome holds under this hypothesis, at least one")
    else:
        sex = "X" * (2 if x_counted is None else x_counted) or "no X"
        cautions.append(f"sex female or not determined: X is read against the {base} copies that most of the "
                        "genome holds under this hypothesis")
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
        "x_chromosome": sample.x_name,
        "line": line, "class": class_of(int(count), classes), "abnormalities": abn,
        "abnormality_count": len(abn), "altered_segments": int(h["altered_long_segments"]),
        "short_segments": len(short), "short_segments_candidate_artefacts": int(short_art), "cautions": cautions,
        "version": __version__,
    }
