#!/usr/bin/env python3
"""
apply_pgx_entry_statements.py: what an entry of the pharmacogenomic table may say.

  1. An entry that was not assessed says so, and nothing of what a result would mean; a
     prescriptive one names the established test.
  2. A prescriptive entry gives the sentence of its phenotype or says that none is held;
     never the general sentence of the entry.
  3. A genotype the source does not make its statement for is "other genotype": shown,
     no finding.
  4. A reason does not name a column of the engine's table.

    python3 tools/patches/apply_pgx_entry_statements.py [--check]
"""
import sys

import patchlib

SCRIPT = "bin/pgx_entries.py"
EDITS = {SCRIPT: [
    ("""                 effect (assets/pgx_named_positions.tsv, effect_allele), and that allele
                 is not the common one. A common allele""",
     """                 effect (assets/pgx_named_positions.tsv, effect_allele), its genotype is
                 one the source makes the statement for (stated_for), and that allele
                 is not the common one. A common allele"""),
    ("""  common allele  an entry read at its named positions:""",
     """  other genotype an entry read at its named positions: it carries the effect allele in a
                 genotype the source does not make its statement for, and every position
                 with a stated effect allele has a call. No finding. Where the source
                 names no genotypes the allele alone decides.
  common allele  an entry read at its named positions:"""),
    ("""  The row of assets/pgx_implications.tsv for the phenotype, else the row "any". A
""",
     """  An entry that was not assessed gets no statement of what a result would mean: it says
  so, and a prescriptive one names the established test. Any other entry has the row of
  assets/pgx_implications.tsv for the phenotype, else the row "any"; a prescriptive one
  never takes the row "any" and says that no sentence is held for the phenotype. A
"""),
    ("""ANY, EMPTY, NOT_STATED = "any", ".", "not stated"
""",
     """ANY, EMPTY, NOT_STATED = "any", ".", "not stated"
PRESCRIPTIVE = "prescriptive"
IN_BRACKETS = re.compile(r"\\s*\\(([^()]*)\\)")
"""),
    ('__version__ = "0.3.0"', '__version__ = "0.4.0"'),
    ('''"genotype_quality", "genotype", "allele_fraction", "phase_set", "effect_allele", "copies_of_effect_allele", "effect", "stated_for", "drug",''',
     '''"genotype_quality", "genotype", "allele_fraction", "phase_set", "effect_allele", "copies_of_effect_allele", "effect", "stated_for", "genotype_stated", "drug",'''),
    ('''def count_bases(bam, position, rules):''',
     '''def is_stated(genotype, stated_for):
    """yes or no: whether the source makes its statement for the genotype, in any order
    of its bases; "." where it names no genotypes."""
    if stated_for in (NOT_STATED, "not applicable"):
        return EMPTY
    return "yes" if sorted(genotype.split("/")) in [sorted(g) for g in stated_for.split("|")] else "no"


def without_columns(text, columns):
    """The text without a bracket that names a column of the table it comes from."""
    return IN_BRACKETS.sub(lambda m: "" if any(w in columns for w in re.findall(r"\\w+_\\w+", m.group(1))) else m.group(0), text)


def count_bases(bam, position, rules):'''),
    ('''allele_fraction=EMPTY, phase_set=EMPTY, copies_of_effect_allele=EMPTY, common=''',
     '''allele_fraction=EMPTY, phase_set=EMPTY, copies_of_effect_allele=EMPTY, genotype_stated=EMPTY, common='''),
    ('''                got["copies_of_effect_allele"] = str(shown.count(r["effect_allele"]))
''',
     '''                got["copies_of_effect_allele"] = str(shown.count(r["effect_allele"]))
                got["genotype_stated"] = is_stated(got["genotype"], r["stated_for"])
'''),
    ('''def meaning_of(entry, phenotypes, table, held, both, words):
    """(what the result means, what is said of the entry in general, the basis)."""
    general = table.get((entry, ANY))
''',
     '''def meaning_of(row, phenotypes, table, held, both, words):
    """(what the result means, what is said of the entry in general, the basis)."""
    entry, prescriptive = row["entry"], row["reporting_class"] == PRESCRIPTIVE
    if row["state"] == words["not_assessed"]:
        return " ".join([words["not_assessed_meaning"]] + [words["established_test"]] * prescriptive), "", EMPTY
    general = None if prescriptive else table.get((entry, ANY))
'''),
    ('''                said.append((phenotype, row["implication"]))
                basis.append(row["basis"])
''',
     '''                said.append((phenotype, row["implication"]))
                basis.append(row["basis"])
            elif prescriptive:
                said.append((phenotype, words["no_phenotype_row"]))
'''),
    ('''    return " ".join(said) or words["no_meaning"], text,''',
     '''    return " ".join(said) or words["no_phenotype_row" if prescriptive else "no_meaning"], text,'''),
    ('''            row = table.get((entry, plain.removeprefix(words["possible_phenotype"] + " ")))
            if row:
                said.append((phenotype, row["implication"]))
                basis.append(row["basis"])
''',
     '''            one = table.get((entry, plain.removeprefix(words["possible_phenotype"] + " ")))
            if one:
                said.append((phenotype, one["implication"]))
                basis.append(one["basis"])
'''),
    ('''result=words["not_assessed"], reason=table_row["not_assessed_reason"], detail=''',
     '''result=words["not_assessed"], reason=without_columns(table_row["not_assessed_reason"], table_row), detail='''),
    ('''    carried = usual = without = 0
''', '''    carried = usual = other = without = 0
'''),
    ('''        common = p["common"] == "yes" and calls.number(p["copies_of_effect_allele"])
''',
     '''        another = p["genotype_stated"] == "no" and calls.number(p["copies_of_effect_allele"])
        common = not another and p["common"] == "yes" and calls.number(p["copies_of_effect_allele"])
'''),
    ('''        carried, usual, without = carried + bool(n and not common), usual + bool(common), without + bool(not n)
        if n:
            said.insert(len(said) if common else 0, words["carries"].format(''',
     '''        carried, usual, other, without = carried + bool(n and not common and not another), usual + bool(common), other + bool(another), without + bool(not n)
        if n:
            said.insert(len(said) if common or another else 0, words["carries"].format('''),
    ('''else words["stated_genotypes"].format(genotypes=p["stated_for"].replace("|", ", ")))
''',
     '''else words["other_genotypes" if another else "stated_genotypes"].format(genotypes=p["stated_for"].replace("|", ", ")))
'''),
    ('''not usual + without else "common" if usual else "no_variant"''',
     '''not usual + other + without else "other" if other else "common" if usual else "no_variant"'''),
    ('''meaning_of(row["entry"], found[row["entry"]], meanings, held, both, words)''',
     '''meaning_of(row, found[row["entry"]], meanings, held, both, words)'''),
    ('''for s in ("finding", "common", "no_variant", "not_assessed"))''',
     '''for s in ("finding", "other", "common", "no_variant", "not_assessed"))'''),
]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "pgx_entry_statements_v1", ".entrystatements.bak", EDITS))
