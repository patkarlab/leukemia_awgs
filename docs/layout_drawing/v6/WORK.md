# Round 6: rows of another hypothesis, and all reads for the Jung 2015 score

Work on `develop/v0.3`. Decided by the user on 29 December 2026. All rules of rounds 3 to 5 stay.
No gene, sample or case in code.

## A. A row ticked under another hypothesis (now)

Today a copy number row that was ticked under one hypothesis, and left ticked after another was chosen, is named
in a box on the printed page ("... belongs to hypothesis ... It is not in this report.").

1. Such a row is left out of the final report without a word on the page. This holds for every table that follows a
   choice (`form.follows`), not for the copy number table alone.
2. On the screen, above the page, in the same place as the line on changed results: "2 included rows belong to
   another hypothesis and are not printed.", with a list to open. Never printed. The word for the choice comes from
   the text table.
3. The tick is kept. When the reader goes back to the first hypothesis, the row is in the report again. The list has
   one button that takes these ticks out.
4. `render_final_report.py` does the same: the rows go to its log and its message, not onto the page.
5. Tests: tick under one hypothesis, change it, print: no box and no row; change back: the row is there; the same with
   a reload in between, and held to one processor. Look at the printed page.
6. Look for any other box or sentence about the working of the report that can still reach the printed page, and name
   what you find. Failed pipeline checks and regions below the depth threshold are results and stay.

## B. All reads for the Jung 2015 score (after SPARSH multiome 0.7.0 is tagged; begin nothing of it before)

The user has decided that this score is computed from all reads. 22 of its 78 regions lie within 10,000 bases of a
target and are without reads today. Everything else in the tool keeps the reads outside the targets.

7. The tool gets an option for it. The request is below, in the words given to the session of the tool. Do not
   compute the score in this pipeline and do not edit the tool.
8. When it is tagged: hand the tool the alignment on GRCh37 of all reads that SPARSH_PILEUP keeps, for this signature
   only. The status row and the card of the signature say which reads it rests on. The sentence that regions are
   missing because of the panel goes for this signature when they are no longer missing.
9. Expected from point 7 of round 5, acute myeloid sample: -4.16, 75 of 78 regions, High / High. The other two samples:
   -6.77 and -7.23, 78 of 78 regions each. If it differs, stop and show it.
10. The move of the pin follows `docs/multiome_pin/PIN_0.6.8.md`: everything but this signature must keep its values,
    or the change must be one that the notes of 0.7.0 name. Then one rebuild of the three reports for A and B together.

## The request to the tool

Two options of `run_bam.py`, also as columns of the sample sheet: a second alignment of the same sample, and the
signatures that are to be read from it (`JUNG84`; `CIMP_BORSSEN` possible). Read only at the sites of those
signatures. Without them the output is unchanged. The figures file and the summary name, for each such signature,
which alignment it was read from and how many regions had a read.
