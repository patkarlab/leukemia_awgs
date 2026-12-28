#!/usr/bin/env python3
"""
A state of its own for the common allele, and each reason once.

An entry whose only effect alleles are common ones reads "common allele", no
longer "no variant"; it is still no finding. In an entry that was not assessed
the detail says what was read and the reason why there is no result: nothing
stands in both. Positions with the same reason share one sentence.
"""

import sys

import patchlib

EDITS = {
    'bin/pgx_entries.py': [
        (
            '                 as such, and counts no finding.\n'
            '  no variant     an entry of the engine: every phenotype it gives is normal. Any other\n'
            '                 entry: every position with a stated effect allele has a call, none a finding.\n',
            '                 as such, and counts no finding.\n'
            '  common allele  an entry read at its named positions: every position with a stated\n'
            '                 effect allele has a call, and the only effect alleles are common ones.\n'
            '                 No finding.\n'
            '  no variant     an entry of the engine: every phenotype it gives is normal. Any other\n'
            '                 entry: every position with a stated effect allele has a call, none holds it.\n',
        ),
        (
            '                 without a call, no caller, no stated effect allele.\n',
            '                 without a call, no caller, no stated effect allele. What was read stands\n'
            '                 in the detail, what is missing in the reason, and nothing in both.\n',
        ),
        ('__version__ = "0.2.0"\n', '__version__ = "0.3.0"\n'),
        (
            'def positions_row(row, mine, table_row, words):\n',
            'def sentences(open_, words):\n'
            '    """What is missing in one sentence for each reason, with the names of its positions."""\n'
            '    return [words[key].format(name=", ".join(names), reason=why).rstrip(".") for (key, why), names in open_.items()]\n'
            '\n'
            '\n'
            'def positions_row(row, mine, table_row, words):\n',
        ),
        (
            '    said, shown, reasons = [], [], []\n'
            '    carried = without = 0\n',
            '    said, shown, open_ = [], [], {}      # open_: {(the sentence, its reason): [position]}\n'
            '    carried = usual = without = 0\n',
        ),
        (
            '            text = words["no_caller_position" if p["reading"] == NO_CALLER else "not_read_position"].format(name=name, note=p["note"])\n'
            '            said.append(text)\n'
            '            reasons.append(text)\n'
            '            continue\n',
            '            open_.setdefault(("no_caller_position" if p["reading"] == NO_CALLER else "not_read_position", p["note"]), []).append(name)\n'
            '            continue\n',
        ),
        (
            '            reason = low or p["reason"]\n'
            '            said.append(words["no_call"].format(name=name, reason=reason))\n'
            '            reasons.append(words["no_call"].format(name=name, reason=reason))\n'
            '            continue\n',
            '            open_.setdefault(("no_call", low or p["reason"]), []).append(name)\n'
            '            continue\n',
        ),
        (
            '            said.append(words["no_effect_allele"].format(name=name, genotype=p["genotype"], note=p["note"]) + counted)\n'
            '            reasons.append(words["no_effect_state"])\n'
            '            continue\n',
            '            open_.setdefault(("no_effect_allele", p["note"]), []).append(f"{name} {p[\'genotype\']}{counted}")\n'
            '            continue\n',
        ),
        (
            '        carried, without = carried + bool(n and not common), without + bool(common or not n)\n',
            '        carried, usual, without = carried + bool(n and not common), usual + bool(common), without + bool(not n)\n',
        ),
        (
            '    state = "finding" if carried else "no_variant" if without and not missing else "not_assessed"\n'
            '    row.update(state=words[state], result="; ".join(shown) or words["not_assessed"], detail=". ".join(s.rstrip(".") for s in said) + ".",\n'
            '               reason="; ".join(dict.fromkeys(r.rstrip(".") for r in reasons)) if state == "not_assessed" else EMPTY,\n',
            '    state = "finding" if carried else "not_assessed" if missing or not usual + without else "common" if usual else "no_variant"\n'
            '    said, why = [s.rstrip(".") for s in said], sentences(open_, words)\n'
            '    said, why = (said, why) if state == "not_assessed" else (said + why, [])\n'
            '    row.update(state=words[state], result="; ".join(shown) or words["not_assessed"],\n'
            '               detail=". ".join(said) + "." if said else EMPTY, reason=". ".join(why) + "." if why else EMPTY,\n',
        ),
        (
            '            row.update(state=words["not_assessed"], result=words["not_assessed"], detail=" ".join(listed) or EMPTY,\n',
            '            row.update(state=words["not_assessed"], result=words["not_assessed"], detail=EMPTY,\n',
        ),
        (
            '    count = {s: sum(r["state"] == words[s] for r in rows) for s in ("finding", "no_variant", "not_assessed")}\n'
            '    sys.stderr.write(f"pgx_entries: {len(rows)} entries: {count[\'finding\']} finding, {count[\'no_variant\']} no variant, {count[\'not_assessed\']} not assessed\\n")\n',
            '    count = ", ".join(f"{sum(r[\'state\'] == words[s] for r in rows)} {words[s]}" for s in ("finding", "common", "no_variant", "not_assessed"))\n'
            '    sys.stderr.write(f"pgx_entries: {len(rows)} entries: {count}\\n")\n',
        ),
    ],
    'assets/pgx_entry_words.tsv': [
        ('no_variant\tno variant\n', 'common\tcommon allele\nno_variant\tno variant\n'),
        ('no_caller_position\t{name}: {note}. Not a negative result.\nnot_read_position\t{name}: {note}.\n',
         'no_caller_position\t{name}: {reason}. Not a negative result.\nnot_read_position\t{name}: {reason}.\n'),
        ('no_effect_allele\t{name} {genotype}: effect allele not stated ({note})\n'
         'no_effect_state\tClinPGx states no effect allele; the genotype is shown and no finding is counted\n',
         'no_effect_allele\t{name}: effect allele not stated ({reason}), no finding is counted\n'),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'pgx_common_state_v1', '.pgxcommonstate.bak', EDITS))
