#!/usr/bin/env python3
"""
addon_sample_sheet.py

The one-row sample sheet of an add-on tool that takes the stated values of a
sample only through a sheet of its own.

A column of the sheet is given in one of two ways:

  --column NAME=VALUE
        the value as given: the sample's name, the path of its reads.

  --stated NAME=VARIABLE=LABEL
        the value of the environment variable VARIABLE. Where the variable
        is not set, is empty or holds "." (the pipeline's sign for no value)
        the column is left out of the sheet: the tool is told nothing.
        LABEL is the name of the value in the pipeline's own words.

A stated value reaches the step through the environment and is written to
the sheet alone. It is never an argument of this script, and no output or
message of this script repeats it. The script prints one line for the status
row of the add-on, which names by label the values that were stated and the
ones that were not:

    stated to the tool: blast percentage; not stated: age in years

A stated value must be a plain number (digits, with or without a decimal
part). Anything else stops the step with a message that names the label and
not the value.

The names of the columns are the tool's own and are given by the step:
nothing about a tool is written in this script. The sheet is tab-separated,
one header line and one row.
"""
import argparse
import os
import re
import sys
from pathlib import Path

__version__ = "0.1.0"

NO_VALUE = "."
NUMBER = re.compile(r"\d+(\.\d+)?")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--column", action="append", default=[], metavar="NAME=VALUE",
                    help="a column with the value as given")
    ap.add_argument("--stated", action="append", default=[], metavar="NAME=VARIABLE=LABEL",
                    help="a column whose value is read from an environment variable; left out when not stated")
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args()

    names, values = [], []
    for item in args.column:
        name, sep, value = item.partition("=")
        if not sep or not name or not value:
            sys.exit(f"ERROR: --column takes NAME=VALUE, not '{item}'")
        if "\t" in value or "\n" in value:
            sys.exit(f"ERROR: the value of column '{name}' holds a tab or a line break")
        names.append(name)
        values.append(value)
    if not names:
        sys.exit("ERROR: a sheet needs at least one --column")

    stated, not_stated = [], []
    for item in args.stated:
        parts = item.split("=", 2)
        if len(parts) != 3 or not all(parts):
            sys.exit(f"ERROR: --stated takes NAME=VARIABLE=LABEL, not '{item}'")
        name, variable, label = parts
        value = os.environ.get(variable, "").strip()
        if value in ("", NO_VALUE):
            not_stated.append(label)
            continue
        if not NUMBER.fullmatch(value):
            # the value itself is not repeated: it is a stated value of a sample
            sys.exit(f"ERROR: the stated {label} is not a plain number")
        names.append(name)
        values.append(value)
        stated.append(label)
    if len(set(names)) != len(names):
        sys.exit("ERROR: a column is named twice")

    args.out.write_text("\t".join(names) + "\n" + "\t".join(values) + "\n")
    print(f"stated to the tool: {', '.join(stated) if stated else 'nothing'}; "
          f"not stated: {', '.join(not_stated) if not_stated else 'nothing'}")


if __name__ == "__main__":
    main()
