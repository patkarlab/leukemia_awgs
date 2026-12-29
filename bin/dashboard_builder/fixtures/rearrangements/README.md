# Fixture for the Rearrangements tab

Read by `bin/check_report_interactive.py`, which builds the tab from these
three files and fails when a filter of the tab does not change the number of
visible rows, or when the tab's default view is not the rows the table marks
`default_view`.

Every row is made up: the chromosomes, genes, names and entities do not
exist, and no row comes from a patient. There is at least one row on each
side of every filter, so a filter that stops acting is seen. When a filter
is added to `parsers/rearrangements.py`, add the rows it needs here.
