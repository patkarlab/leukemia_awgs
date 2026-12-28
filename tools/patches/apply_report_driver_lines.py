#!/usr/bin/env python3
"""
Fewer highlighted genes.

A gene is highlighted for a change of its chromosome or of a part of it, and for
a change inside it only where a junction ends at both of its edges. The other
changes inside genes stay in every table and every finding; the line of the
highlighted genes says how many there are and shows them on a click.
"""

import sys

import patchlib

EDITS = {
    'bin/report_builder/assets/js/report_panels.js': [
        (
            '     * changes inside a gene that carry the same reading (cn_changes), those with a\n'
            '     * junction at both edges first. */\n',
            '     * changes inside a gene that carry the same reading (cn_changes), those with a\n'
            '     * junction at both edges first. One without is quiet: it is not highlighted,\n'
            '     * and stands in the lines only when the reader opens them. */\n',
        ),
        (
            '" " + words.copies, more: both ? words.with_junction : "" });\n',
            '" " + words.copies, more: both ? words.with_junction : "", quiet: !both });\n',
        ),
        (
            '    function regionChrom(region) {',
            '    function highlighted(only) { return drivers(only).filter(function (d) { return !d.quiet; }); }\n'
            '    function regionChrom(region) {',
        ),
        (
            '    /* The buttons of the drivers: one row for each kind, the most telling first. */\n',
            '    /* The buttons of the drivers: one row for each kind, the most telling first.\n'
            '     * What is left out, by their number or as quiet, is counted on the last button. */\n',
        ),
        (
            'name = state + (only || ""), open_ = allDrivers[name], most = rules.drivers_shown;\n'
            '        if (!mine.length) { return null; }\n',
            'name = state + (only || ""), open_ = allDrivers[name];\n'
            '        var quiet = mine.filter(function (d) { return d.quiet; }).length, first = mine.filter(function (d) { return !d.quiet; }).slice(0, rules.drivers_shown);\n'
            '        if (!mine.length) { return null; }\n',
        ),
        (
            '          mine.slice(0, open_ ? mine.length : most).map(function (d) {\n'
            '            return el("button", { type: "button", class: "cr-chip", "data-driver": d.gene,',
            '          (open_ ? mine : first).map(function (d) {\n'
            '            return el("button", { type: "button", class: "cr-chip", "data-driver": d.gene, "data-quiet": d.quiet ? "yes" : null,',
        ),
        (
            '          }), mine.length > most ? [el(',
            '          }), mine.length > first.length ? [el(',
        ),
        (
            'text: open_ ? words.show_fewer : fill(words.all_n, { n: mine.length }),\n'
            '            onclick: function () { allDrivers[name]',
            'text: open_ ? words.show_fewer : fill(quiet ? words.all_n_quiet : words.all_n, { n: mine.length, m: quiet }),\n'
            '            onclick: function () { allDrivers[name]',
        ),
        (
            'small = useSmall(name), of = drivers(name);\n',
            'small = useSmall(name), of = highlighted(name);\n',
        ),
        (
            '            var d = drivers(name).filter(function (x) { return x.region === g.name; })[0], inner',
            '            var d = highlighted(name).filter(function (x) { return x.region === g.name; })[0], inner',
        ),
        (
            '          drivers().forEach(function (d) { if (!marks[d.gene]) { marks[d.gene] = d; } });\n',
            '          highlighted().forEach(function (d) { if (!marks[d.gene]) { marks[d.gene] = d; } });\n',
        ),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'report_driver_lines_v1', '.reportdriverlines.bak', EDITS))
