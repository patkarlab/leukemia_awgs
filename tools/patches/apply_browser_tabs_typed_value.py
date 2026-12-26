#!/usr/bin/env python3
"""
The browser test of the tabs types a number that leaves rows out into a box
whose quick buttons cover every value of its column but the smallest.

  tests/test_report_browser_tabs.py
    - the plan of check 13 (the number typed into a box): the number typed
      was the middle one of the values of the column that are no quick
      button. Where the only such value is the smallest of the column, a
      lowest value of that number leaves no row out, and the check "the
      number typed into ... leaves rows out" failed by the choice of the
      test, not by the page. The smallest value of the column is no longer
      a candidate for a lowest value; where no other is free the test types
      one more than the largest, as it did before when none was free.

    The stored example held the asset tables of an earlier step, in which
    the tables of the variants had no box for the callers; the example of
    this step holds the present ones, whose box offers 2 and 3 on a column
    of the values 1, 2 and 3.

Usage:
  python3 tools/patches/apply_browser_tabs_typed_value.py --check
  python3 tools/patches/apply_browser_tabs_typed_value.py
  python3 tools/patches/apply_browser_tabs_typed_value.py --revert
"""

import sys

import patchlib

EDITS = {
    'tests/test_report_browser_tabs.py': [
        (
            '                # What is typed: a value of the column that is not a quick\n'
            '                # button, the middle one, so that it leaves rows out; a box\n'
            '                # takes whole numbers, the other kinds any number.\n'
            '                whole = box["kind"] not in rc.ANY_NUMBER_KINDS\n'
            '                numbers = sorted({int(number(c)) if whole else number(c)\n'
            '                                  for c in store[table["id"]][box["column"]]\n'
            '                                  if table_view.to_number(c) is not None})\n'
            '                free = [n for n in numbers if n not in box["values"] and n > 0]\n',
            '                # What is typed: a value of the column that is not a quick\n'
            '                # button, the middle one, so that it leaves rows out; a box\n'
            '                # takes whole numbers, the other kinds any number. A lowest\n'
            '                # value leaves rows out only when it lies above the\n'
            '                # smallest value of the column.\n'
            '                whole = box["kind"] not in rc.ANY_NUMBER_KINDS\n'
            '                numbers = sorted({int(number(c)) if whole else number(c)\n'
            '                                  for c in store[table["id"]][box["column"]]\n'
            '                                  if table_view.to_number(c) is not None})\n'
            '                free = [n for n in numbers if n not in box["values"] and n > 0\n'
            '                        and (box["kind"] == "highest" or n > numbers[0])]\n',
        ),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'browser_tabs_typed_value_v1', '.browser_tabs_typed_value.bak', EDITS))
