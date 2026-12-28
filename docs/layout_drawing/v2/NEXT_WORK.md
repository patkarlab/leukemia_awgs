# Next work on the report, 28 December 2026, after 3011426

Instructions of the laboratory. The rules of REMAINING_WORK.md in this folder stay in force. The driver lines
(junction at both edges) and the CD33 entry are accepted. Commit and push after each part.

## A. Corrections

1. **Highlight inside a gene.** A change inside a gene is highlighted only when a junction supports both edges
   *and* the change covers at least one exon of that gene, whole or in part, coding or not, in the transcript the
   report draws. The rule is general and stands in the rules table; it names no gene and no place. What it leaves out
   stays behind the link at the end of the line and in every table. Expected: 1 / 7 / 0 highlighted changes.
2. **BCL2L11, ACP1 and SH3YL1.** Both outcomes are published, so "osteonecrosis" alone was a wrong correction. The
   "2025 bone-toxicity study" of the panel design is Abaji et al., Clin Pharmacol Ther 2026;120:786-794, doi
   10.1002/cpt.70371, PMC13339436.
   - BCL2L11: "rs724710 and rs2241843: reported with osteonecrosis in earlier treatment protocols and with fractures
     in later ones, in children with acute lymphoblastic leukaemia on glucocorticoids." Sources: PMID 29282361 and doi
     10.1002/cpt.70371.
   - ACP1: "rs11553746 and rs12714403: reported with osteonecrosis on glucocorticoids; in later treatment protocols
     the locus was reported with fractures." Sources: PMC3062406 (rs12714403), PMID 31686588 (rs11553746), doi
     10.1002/cpt.70371.
   - SH3YL1: "rs4241316: same locus as ACP1, read together with it." Source: doi 10.1002/cpt.70371.
   - Correct the corrections table in the same way. Compare the hazard ratios quoted in the design (2.0 and 2.2) with
     PMC13339436, and leave out any that is not in it. Effect alleles that are "not stated" stay so, unless one of
     these papers names the allele.
3. **CD33.** The UK letter was read in full (free copy:
   https://orca.cardiff.ac.uk/112239/1/Gale%20et%20al_CD33.pdf; doi 10.1182/blood-2017-08-802157): 536 randomised
   patients, no significant benefit from gemtuzumab ozogamicin for any genotype. Add it to the sources. The sentence
   says: "CC: gemtuzumab ozogamicin lowered relapse in one trial of the Children's Oncology Group (AAML0531). CT or
   TT: no benefit was seen there. UK trials in younger adults did not confirm this."
4. **Common allele.** An entry that carries only a common effect allele has a state of its own, "Common allele", and no
   longer reads "No variant". It is still no finding. Add it to the filter buttons and the counts.
5. **One reason once.** The reasons of some rows that were not assessed stand there twice, on the page and in print.
6. **Final report, diagnostic summary, "Drug response":** only included entries with a finding. The table below keeps every
   included entry.
7. "Research use only: this result does not feed the classification." stands beside every block that comes from
   SPARSH multiome, on the page and in print. No sentence about the validation of the methylation tools is added.

## B. Input of SPARSH multiome

The multiome session compared 12 forms of the input within each of the three samples. Original SPARSH keeps all reads on
GRCh37. SPARSH multiome gets only the reads outside the targets, at full depth, on GRCh37.

8. New step between the shared alignment and SPARSH_MULTIOME, new panel only, with a parameter that switches it off. A
   read is left out when any of its alignments on GRCh38, supplementary and secondary ones included, comes within
   10,000 bases of a region of the GRCh38 target file of the panel. Choose the reads by name on the GRCh38 alignment,
   take all others from the GRCh37 alignment, methylation tags unchanged. A read without an alignment on GRCh38 is
   kept. No thinning. The distance stands in the rules table.
9. The step writes the reads and bases kept and left out, and the depth that remains. The status row says which input was
   used.
10. SPARSH_MULTIOME still gets the SPARSH result of all reads through --sparsh_predictions, and the stated values as today.
    --no_ichorcna stays on.
11. From such a run the report takes no mutation, fusion, structural variant or copy number of the tool: the reads on the
    targets are missing, so an empty result means nothing. Beside the link to the tool's own page stands that it was made
    without the reads on the targets. The outside classifiers read the expression the tool predicts; state their input
    in the same way.
12. Test on made-up alignments: a read inside a target, one at 9,999 and one at 10,001 bases from it, one with only a
    supplementary alignment near a target, one without an alignment on GRCh38. Then run the selection step alone on
    one full sample; report time, disk and remaining depth.
13. The step is off by default until the pin moves. The pin stays at 0.6.5 until I say so; the tag v0.6.8 does not exist yet.
    With 0.6.8 a normal run on GRCh37 makes the marrow panel and the figures file by itself.

## C. Already settled

14. The MECOM rearrangement of the acute myeloid sample is a known result: named inv(3)/t(3;3), defining, first, 43
    molecules, 3 callers. Do not search for it again. Confirm only that "This classifier has no class for" stands beside both
    methylation results of that sample, and that the rearrangement stands above the methylation result in the final report.

## D. Proof and rebuild

15. Full test suite, lint, stub run, legacy replays, panel gates; the constructed example made anew with pictures.
16. Rebuild the three reports under the same guard as before. No alignment, caller, classifier or multiome run. The 16
    known results hold.
17. Upload only as the laboratory permits in its own message, not by this file.
18. Handoff updated. Stop, and report in a few lines, without genotypes, samples named by lesion.
