"""
transcript_notes.py

The consequence of a variant and its description can be of two transcripts: the
consequence is of the transcript VEP chose, the description of the one the describing
tool holds. The report names both then, each beside its own, so that a change inside an
intron is not read together with a consequence in an exon.

A table with the rule `other_transcript` of report_forms.tsv gets one column for each
item of the rule:

  the first item    the columns that name the transcript of the consequence, all of them
                    names of the same transcript (its RefSeq names first). It is written
                    where the first description that states something is of another
                    transcript
  every other item  the column of a description; it is written where this description is
                    of another transcript than the consequence

A cell reads as the text `other_transcript` of report_texts.tsv, with the name of the
transcript, or "none". Two names are compared without their versions. Where the change
reads the same on both (the text behind the colon) nothing is said: the names of the
two sources can then be of one transcript. No gene and no transcript is named here.
"""

from __future__ import annotations

import re

NAME = re.compile(r"\b((?:[NX][MR]_|ENS[A-Z]*T)\d+)(?:\.\d+)?")
NONE = "none"


def names_in(cell):
    """[(name without its version, name)] of the transcripts a cell names."""
    return [(found.group(1), found.group(0)) for found in NAME.finditer(cell)]


def change_of(cell):
    return cell.rpartition(":")[2]


def make(rule, table, text):
    """{column: [cells]} of the columns of the rule. `text` is the wording with {transcript}."""
    own, described = rule["columns"][0], rule["columns"][1:]
    of = {column: table.column(column) for _made, listed in rule["columns"] for column in listed}
    reference = table.column(rule["change"])
    out = {made: [] for made, _listed in rule["columns"]}
    for r in range(table.rows):
        named = [n for column in own[1] for n in names_in(of[column][r])]
        same, first = {base for base, _full in named}, None
        for made, (column,) in described:
            cell = of[column][r]
            found = names_in(cell)
            other = bool(found and same) and not same & {base for base, _full in found} and change_of(cell) != change_of(reference[r])
            if found and first is None:
                first = other
            out[made].append(text.format(transcript=found[0][1]) if other else NONE)
        out[own[0]].append(text.format(transcript=named[0][1]) if first else NONE)
    return out
