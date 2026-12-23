#!/usr/bin/env python3
"""
The karyotype line of a male whose X is not at one level over its length.

  bin/copy_number_karyotype.py
      The arms and parts of a single X are written against the count that
      the sex string shows for it, the most common level of X. They were
      read against the count expected of a male at the ploidy of the
      hypothesis, with a second reference for the kind of a part. Under a
      hypothesis of three copies, an X at two copies over most of its
      length and four over a part was written "XXY, gain(Xp), del(Xq:..),
      gain(Xq:..)": the second X named twice, and a loss with no copy
      lost. It is now "XXY, gain(Xq:..)", the same list as under two and
      four copies.
  tests/test_copy_number_fit.py
      Five checks on that case, which fail with the script as it was.

No fit, score or choice changes. Under a hypothesis where most of X is at
the count expected of a male, the line is as before.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {'bin/copy_number_karyotype.py': [('        ref_ch = copies if not whole else ref\n        for arm in ("p", "q"):\n', '        ref_ch = copies if not whole else ref\n        if single_x:\n            # The single X of a male that is not at one level over its length: its arms and\n            # parts are written against the count that the sex string shows for it, the most\n            # common level of X. Read against the count expected of a male at this ploidy,\n            # the same copies were named twice (in the sex string and as a gain of an arm),\n            # and a part could be called a loss with no copy lost.\n            ref = ref_ch = t_mode\n        for arm in ("p", "q"):\n'), ('                    if rb - ra + 1 >= min_bins and rt != (ref_ch if not single_x else ref):\n', '                    if rb - ra + 1 >= min_bins and rt != ref_ch:\n')], 'tests/test_copy_number_fit.py': [('\nprint(f"{passed} passed, {failed} failed")\n', '\n# ------------------------------------------------- the single X of a male, not at one level\nimport copy_number_karyotype as karyo  # noqa: E402\n\nkb = sim.synthetic_bins()\nk_sample = SimpleNamespace(chrom=kb["chrom"], start=kb["start"], end=kb["end"], arm=kb["arm"],\n                           x_name=rules.s("sex_x_chromosome"), male=True)\nk_x = np.where(kb["chrom"] == k_sample.x_name)[0]\nk_gained = k_x[int(len(k_x) * 0.6):]                      # the last two fifths of X, all on the long arm\nk_classes, k_lesions = karyo.read_classes(sim.CLASSES), karyo.read_lesions(sim.LESIONS)\nk_out = {}\nk_cases = [(2, 1), (3, 1), (3, 2), (4, 2)]              # copies of the genome, copies of most of X\nfor k_base, k_level in k_cases:\n    k_states = np.full(len(kb["chrom"]), k_base, dtype=np.int64)\n    k_states[k_x] = k_level\n    k_states[k_gained] = 2 * k_level\n    k_h = {"states_all": k_states, "minor_all": np.where(kb["chrom"] == k_sample.x_name, -1, k_base // 2),\n           "baseline_state": k_base, "flat": False, "id": k_base, "altered_long_segments": 1}\n    k_out[(k_base, k_level)] = karyo.describe(k_sample, k_h, [], SimpleNamespace(cnv=np.arange(7, dtype=float)),\n                                   k_classes, k_lesions, rules)\nk_x_labels = {b: [(a["label"], a["kind"], a["copies_changed"]) for a in o["abnormalities"] if a["chrom"] == k_sample.x_name]\n              for b, o in k_out.items()}\ncheck("all of the gained part lies on the long arm in this test", set(kb["arm"][k_gained]) == {"q"})\ncheck("a single X with a gained part: one gain is written, of the copies added to the count of the sex string",\n      all(len(v) == 1 and v[0][1] == "gain" and v[0][2] == b[1] for b, v in k_x_labels.items()),\n      str(k_x_labels))\ncheck("the same part has the same label under two, three and four copies of the genome",\n      len({v[0][0] for v in k_x_labels.values() if v}) == 1, str(k_x_labels))\ncheck("no change is written with no copy changed",\n      all(a["copies_changed"] > 0 for o in k_out.values() for a in o["abnormalities"]))\ncheck("the sex string shows the most common count of X",\n      [k_out[b]["sex_chromosomes"] for b in k_cases] == ["XY", "XY", "XXY", "XXYY"],\n      str([o["sex_chromosomes"] for o in k_out.values()]))\n\nprint(f"{passed} passed, {failed} failed")\n')]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "karyotype_single_x_reference_v1", ".xref.bak", EDITS))
