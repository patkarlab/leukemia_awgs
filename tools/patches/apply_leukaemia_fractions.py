#!/usr/bin/env python3
"""
apply_leukaemia_fractions.py

Beside the predicted allele fractions of a heterozygous variant of the
normal cells: the fraction a variant present in every leukaemia cell would
read under the hypothesis, on one copy and on every copy of the parental
copy held more often. Facts for the reader; they feed no rule, no filter
and no label. (Laboratory, 27 Dec 2026.)

  bin/copy_state.py    the part leukaemia_fractions, two columns
  conf                 the germline candidates take the part; the checksum
                       of the columns table
  tools, tests         follow

The rows of assets/copy_state_columns.tsv and of the report's asset tables
are added in the same commit.
"""

import sys

import patchlib

EDITS = {
    'bin/copy_state.py': [
        (
            '                    the normal cells is expected to show under that state\n'
            '  mean_copies       mean copies over all cells that the hypothesis expects,\n',
            '                    the normal cells is expected to show under that state\n'
            '  leukaemia_fractions  the allele fractions that a variant present in every\n'
            '                    leukaemia cell, and in no normal cell, is expected to\n'
            '                    show under that state: on one copy, and on every copy of\n'
            '                    the parental copy held more often\n'
            '  mean_copies       mean copies over all cells that the hypothesis expects,\n',
        ),
        (
            '__version__ = "0.2.0"\n',
            '__version__ = "0.3.0"\n',
        ),
        (
            'PARTS = ("note", "state", "allele_fractions", "mean_copies")\n',
            'PARTS = ("note", "state", "allele_fractions", "leukaemia_fractions", "mean_copies")\n',
        ),
        (
            'HANDLES = ("note", "hypothesis", "het_fraction_lower", "het_fraction_higher", "selected_by", "total_copies",\n',
            'HANDLES = ("note", "hypothesis", "het_fraction_lower", "het_fraction_higher", "leukaemia_fraction_one_copy",\n'
            '           "leukaemia_fraction_major_copies", "selected_by", "total_copies",\n',
        ),
        (
            '\n'
            '    def mean_predicted(self):\n',
            '\n'
            '    def _leukaemia_fractions(self, cols: Columns, piece: Piece) -> tuple:\n'
            '        """The two allele fractions of a variant that every leukaemia cell carries and no normal\n'
            '        cell: a share p of the cells holds the state, with the variant on one of its copies, or on\n'
            '        every copy of the parental copy held more often; the others are normal cells without it."""\n'
            '        s = self.state\n'
            '        if piece.total == 0:\n'
            '            return (cols.w("leukaemia_not_applicable"),) * 2\n'
            '        if s.purity is None:\n'
            '            return (cols.w("not_assessed_no_purity"),) * 2\n'
            '        p, cells = s.purity, s.purity * piece.total + (1 - s.purity) * s.normal_at(self.chrom)\n'
            '        if cells <= 0:\n'
            '            return (cols.w("not_assessed_no_copies"),) * 2\n'
            '        major = cols.w("not_assessed_minor") if piece.minor is None else f"{p * (piece.total - piece.minor) / cells:.3f}"\n'
            '        return f"{p / cells:.3f}", major\n'
            '\n'
            '    def mean_predicted(self):\n',
        ),
        (
            '        """Handle -> text, for the parts note, state and allele_fractions."""\n',
            '        """Handle -> text, for the parts note, state, allele_fractions and leukaemia_fractions."""\n',
        ),
        (
            '            out.update({h: missing for h in cols.handles(("note", "state", "allele_fractions")) if h not in out})\n',
            '            out.update({h: missing for h in cols.handles(\n'
            '                ("note", "state", "allele_fractions", "leukaemia_fractions")) if h not in out})\n',
        ),
        (
            '        fractions = [self._het_fractions(cols, p) for p in self.pieces]\n'
            '        out.update({\n',
            '        fractions = [self._het_fractions(cols, p) for p in self.pieces]\n'
            '        leukaemia = [self._leukaemia_fractions(cols, p) for p in self.pieces]\n'
            '        out.update({\n',
        ),
        (
            '            "het_fraction_higher": cols.joined("states_separator", [f[1] for f in fractions]),\n'
            '        })\n',
            '            "het_fraction_higher": cols.joined("states_separator", [f[1] for f in fractions]),\n'
            '            "leukaemia_fraction_one_copy": cols.joined("states_separator", [f[0] for f in leukaemia]),\n'
            '            "leukaemia_fraction_major_copies": cols.joined("states_separator", [f[1] for f in leukaemia]),\n'
            '        })\n',
        ),
        (
            '        if "allele_fractions" in parts or measured:\n',
            '        if "allele_fractions" in parts or "leukaemia_fractions" in parts or measured:\n',
        ),
    ],
    'conf/modules.config': [
        (
            "        ext.args   = '--parts state,allele_fractions --chrom-column Chr --pos-column Start'\n",
            "        ext.args   = '--parts state,allele_fractions,leukaemia_fractions --chrom-column Chr --pos-column Start'\n",
        ),
    ],
    'conf/panels.config': [
        (
            "                copy_state_columns : '16f488d3',\n",
            "                copy_state_columns : 'e31e8984',\n",
        ),
    ],
    'tests/test_copy_state.py': [
        (
            '\n'
            '\n'
            '# ---------------------------------------------------------------------------\n'
            '# 2. the state at a position\n',
            '\n'
            '\n'
            'def leukaemia(row):\n'
            '    return row[NAME["leukaemia_fraction_one_copy"]], row[NAME["leukaemia_fraction_major_copies"]]\n'
            '\n'
            '\n'
            '# ---------------------------------------------------------------------------\n'
            '# 2. the state at a position\n',
        ),
        (
            '      het(by["single_x"]) == (ONE, ONE) and het(by["gain_on_x"]) == (ONE, ONE), str(het(by["single_x"])))\n'
            'female = write_state(tmp / "female", sex="female", x_expected=2,\n',
            '      het(by["single_x"]) == (ONE, ONE) and het(by["gain_on_x"]) == (ONE, ONE), str(het(by["single_x"])))\n'
            '\n'
            '# A variant that every leukaemia cell carries and no normal cell, at a purity of 0.80.\n'
            'out_l = tmp / "leukaemia.out.tsv"\n'
            'r_l = run(table, out_l, "state,allele_fractions,leukaemia_fractions", more=("--insert-after", "copy_number_note"))\n'
            'check("the step runs with the fractions of a variant of the leukaemia", r_l.returncode == 0, r_l.stderr[-300:])\n'
            'notes_l, header_l, rows_l = read(out_l)\n'
            'leu = {row["name"]: row for row in rows_l}\n'
            'at_l = header_l.index(NAME["het_fraction_higher"])\n'
            'check("the two columns stand beside the fractions of a heterozygous variant of the normal cells, named as "\n'
            '      "predicted under the selected hypothesis, and the note line on computed values stands above the table",\n'
            '      header_l[at_l + 1:at_l + 3] == [NAME["leukaemia_fraction_one_copy"], NAME["leukaemia_fraction_major_copies"]] and\n'
            '      all(n.startswith("predicted_under_selected_hypothesis_leukaemia_variant_fraction_") for n in\n'
            '          header_l[at_l + 1:at_l + 3]) and any("computed, not measured" in n for n in notes_l), str(header_l))\n'
            'check("the columns that were there do not change with them",\n'
            '      all(leu[name][c] == by[name][c] for name in by for c in names("state", "allele_fractions")))\n'
            'check("two copies, one of each parent: half the purity, on one copy and on every copy of the major allele",\n'
            '      leukaemia(leu["unchanged"]) == ("0.400", "0.400"), str(leukaemia(leu["unchanged"])))\n'
            'check("one copy left: 0.8 of the 1.2 copies", leukaemia(leu["loss"]) == ("0.667", "0.667"), str(leukaemia(leu["loss"])))\n'
            'check("three copies, two of one parent: 0.8 and 1.6 of the 2.8 copies",\n'
            '      leukaemia(leu["gained_chromosome"]) == ("0.286", "0.571"), str(leukaemia(leu["gained_chromosome"])))\n'
            'check("two copies of one parent: 0.8 and 1.6 of the 2.0 copies", leukaemia(leu["one_parent"]) == ("0.400", "0.800"),\n'
            '      str(leukaemia(leu["one_parent"])))\n'
            'check("the single X of a male: a variant of the leukaemia lies on it, 0.8 of the one copy; where the fit gives no "\n'
            '      "minor copies the second value is not assessed",\n'
            '      leukaemia(leu["single_x"]) == ("0.800", WORD["not_assessed_minor"]) and\n'
            '      leukaemia(leu["gain_on_x"]) == ("0.444", WORD["not_assessed_minor"]),\n'
            '      f"{leukaemia(leu[\'single_x\'])} {leukaemia(leu[\'gain_on_x\'])}")\n'
            'gone = write_state(tmp / "gone", segments=[("chrA", 1, 100, 0, "0", "yes", "0.80", "0.78 to 0.82")], changes=[])\n'
            'out_g = tmp / "gone.out.tsv"\n'
            'run(table, out_g, "leukaemia_fractions", state=gone)\n'
            '_n, _h, rows_g = read(out_g)\n'
            'none_left = next(row for row in rows_g if row["name"] == "unchanged")\n'
            'check("no copy left: not applicable, and why", leukaemia(none_left) == (WORD["leukaemia_not_applicable"],) * 2,\n'
            '      str(leukaemia(none_left)))\n'
            'female = write_state(tmp / "female", sex="female", x_expected=2,\n',
        ),
        (
            'run(table, out_n2, "state,allele_fractions", state=flat)\n',
            'run(table, out_n2, "state,allele_fractions,leukaemia_fractions", state=flat)\n',
        ),
        (
            '      str(het(nop2["loss"])))\n'
            'doubled_flat = write_state(tmp / "doubled_flat", purity=NO_PURITY, baseline=4, x_expected=2, y_expected=2,\n',
            '      str(het(nop2["loss"])))\n'
            'check("no purity: the fractions of a variant of the leukaemia are not assessed, balanced state or not",\n'
            '      leukaemia(nop2["unchanged"]) == (WORD["not_assessed_no_purity"],) * 2 == leukaemia(nop2["loss"]),\n'
            '      str(leukaemia(nop2["unchanged"])))\n'
            'doubled_flat = write_state(tmp / "doubled_flat", purity=NO_PURITY, baseline=4, x_expected=2, y_expected=2,\n',
        ),
        (
            '      set(PART.values()) == {"note", "state", "allele_fractions", "mean_copies"})\n',
            '      set(PART.values()) == {"note", "state", "allele_fractions", "leukaemia_fractions", "mean_copies"})\n',
        ),
        (
            '      "ext.args   = \'--parts state,allele_fractions --chrom-column Chr --pos-column Start\'" in germ)\n',
            '      "ext.args   = \'--parts state,allele_fractions,leukaemia_fractions --chrom-column Chr --pos-column Start\'" in germ)\n',
        ),
    ],
    'tools/make_report_example.py': [
        (
            '         "--parts", "state,allele_fractions", "--chrom-column", "Chr", "--pos-column", "Start",\n',
            '         "--parts", "state,allele_fractions,leukaemia_fractions", "--chrom-column", "Chr", "--pos-column", "Start",\n',
        ),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'leukaemia_fractions_v1', '.leukaemiafractions.bak', EDITS))
