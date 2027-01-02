# Changelog

## After 0.2.0

**Ready for another computer, as far as gandalf can show it.** One sample was run from a folder with copies alone, where nothing else of the server could be seen, and agrees with the usual places. Five gaps were
found and closed: the file of chromosome lengths ichorCNA reads (`ichorcna_seqinfo`), `VERSION.tsv` beside gnomAD and ClinVar, the small records of the normals named by gandalf's places,
the git folders of three tools, and digests written into tracked files. New: `bin/check_places.py copy`, `tools/images.py moved --config`, `tools/compare_runs.py` with `assets/compare_known.tsv`, and
`tools/fresh_server.sh` for a fresh Linux server. `docs/IMAGES.md` says what was tried and what a machine needs. No result changes on gandalf.

**ANNOVAR is not used any more** (laboratory, 2 January 2027). VEP gives gene, effect and dbSNP number, and the newer files give frequencies and ClinVar. The steps
CHECK_ANNOVAR_FILES and ANNOVAR_SMALL_VARIANTS, the columns ClinVar_ANNOVAR and COSMIC_ANNOVAR and 29 GB of files go. `COSMIC_ID` and `rsID` hold the names of VEP's existing
variation that begin with COSV, COSM or COSN, and with rs. A row of the report that only ClinVar's table of March 2022 had kept is not in it any more, unless another rule
keeps it. What is lost are the tumour counts of COSMIC. In the six samples read so far no label, no class and no point of OncoVI changes.

**The images are the usual way.** New runs, of patients and of normals, use `-profile gandalf,images --image_processors 0-47`. The former way,
`-profile conda,docker,gandalf`, stays and gives the same results. `tools/normals.py add` names the processors by itself, for podman gives a step all of the computer. A
sample whose sequencer files have no index no longer stops at QC_FIGURES, and the stub run now reaches that step.

**Every step can run from an image, and the places of the server stand in one block.** `-profile gandalf,images` runs each of the 101 steps in an image that holds
its environment, copied as it is and compared file by file, or in the image of its tool. The usual way stays the default. The images lie on the server and
in no registry. Nine steps that started an image from inside their script get it from Nextflow with that profile. Five steps that took Python or bcftools from
the shell of whoever started the run now name their environment (CODE_SYMBOLS, COPY_STATE, DUPLICATION_EVIDENCE, JUNCTION_CARRIERS, DEEPSOMATIC). All fixed
places stand under nine roots in `nextflow.config`, with the same values as before. `assets/reference_files.tsv` lists every reference file with its checksum, and
`bin/check_places.py` compares a computer with it; the files of the locked panel and the normals stand in a table beside the panel. `assets/licences.tsv`
says what may be given on. `assets/software.tsv`: modkit of SPARSH multiome is 0.6.4 and was written down as 0.6.1. `docs/IMAGES.md`.
The three leukaemia samples were run whole from the images and agree with the final run. One difference was found and removed: Clair3 rounds the quality of sites
without a variant otherwise where it may write beside its own code, so its two steps run `--read-only` in the images, as they do without them. Finished containers are
cleared away (`--rm`), and `tools/images.py moved` writes the digests of a computer the images were carried to.
`assets/software.tsv` had no row for CNVkit and ExomeDepth, whose steps do not run for the panel the table was made from: the next normal would have been refused after its
run. Both have their row, and a test reads the steps for tools without one.

**Many stretches with one allele are said to be one thing.** Some people inherit many of them. Where stretches whose copies are not lost lie on three chromosomes or
more (rule `several_chromosomes`, provisional) and no rest of the second allele is seen in them, the table and the card name the chromosomes and say once that they are
most likely inherited. No stretch is left out. New column `several` of `cn_one_allele.tsv`; new rule `said_once` of `assets/report_forms.tsv`.

**The software is fixed and written down.** ClairS-TO was named `latest`, DeepSomatic and VEP by a name that can move. They are fixed by the digest of
the image that lies on the server and read all samples so far; nothing was fetched and no version changes. The steps write the version and the digest
of each image. `assets/software.tsv` lists every image, environment, program and tool with its identity, `assets/software/` the packages of each environment,
and `bin/software_record.py` compares a computer or a run with them. `tools/normals.py add` does so for a new normal and refuses one that was read with other
software. A test fails on an image that is not fixed. `docs/SOFTWARE.md`.

**Stretches with one allele only.** A cell can lose the copy of one parent and keep two of the other: the depth does not change, and no junction shows it.
`bin/one_allele.py` asks the reads of the sample at 5,978,131 common single-base sites whether both bases are there; nothing is filled in from other
people. A stretch is written from 5 Mb on, from 3 Mb on where it holds or touches a gene the panel marks; depth and alleles together say whether
one copy is lost, which is named as before, or both copies come from one parent. Beside it stand the share of the cells, whether the normal cells' rest of the second allele is
seen, how many normals have a stretch there, the genes of the panel and their clinical variants. Whether it was acquired or inherited is not decided.
In the report: a table on the tab Copy number, a bar on the drawing of the chromosome, and on the first page only a stretch with a marked gene that carries
a clinical variant; the others are a count. New steps ONE_ALLELE_SITES and ONE_ALLELE_STRETCHES (`one_allele`), for both panels; the numbers and
words are rows of `assets/one_allele_rules.tsv`. Measured with three normals and with stretches made in their reads: `docs/ONE_ALLELE.md`. No tier,
call or starting view changes. `tools/normals.py version` makes the table of the normals too.

**A small record stands for a normal.** The lists of what the normals carry, the strand line and the reads at the hotspots read the alignments of
every normal, some 90 GB for each. `bin/normal_record.py` makes one small folder of them once: every read on GRCh38 with its bases and, of their
quality, whether it is below the limit of the rules; every alignment to T2T-CHM13 with its parts, without bases; the alignments to GRCh38 of the reads that
T2T splits, clips or breaks, with pore and time; the tables of the run, the counts, the genotypes of the comparison of persons, and the basecalling. The
names of the reads are numbers. All steps read a record as they read an alignment, and count the same. `tools/normals.py add` makes it in
place of the cut alignment, `tools/normals.py record` for a normal that is there, and `tools/normals.py version` reads the records alone. The head of a record
names the panel, the bins, the references, the aligner, the pipeline and the limits; a record made by other values is refused. `bin/normal_record.py
--same` says whether two records of one normal, made on two servers for example, are equal. What a record holds are rows of
`assets/normal_record_rules.tsv`.

**A highlighted gene is named without a junction too.** The line of the highlighted genes on the front page named a gene whose change has a junction and
counted the rest. Which gene is named without one is now a rule of its own table, `assets/report_named_genes.tsv`: where the verdict against the normals
was made, every whole gene in tier 1 or 2, with the words "by depth and allele copies, no junction seen", or "by depth" where depth alone voted; where it
was not, only a gene with a loss of both copies ("no reads: both copies lost?") outside the receptor loci, HLA and the repeat arrays. All others stay a
count, tier 3 among them. The list of the changed genes says by which rule a gene is named (new columns `named_genes`, `named_by`). No tier, filter or
starting view changes.

**Basecalled as the normals were, or not.** A comparison with healthy people holds for reads of one basecalling model: another model makes other errors,
and with them other false changes. `bin/basecalling.py` reads the model, the model for the modified bases, the software and its version, and the kit,
the type of the flow cell, the reference and the target file where they are named, from the heads of the sequencer's files. `tools/normals.py add`
compares them before anything is run: with another model for the bases or the modified bases the sample is not taken, with another software version alone it is
taken and that is said. For every case with a report the step BASECALLING writes one line for the tab Quality, "basecalled as the
normals were" or what differs. It filters nothing and calls nothing. Which differences decide are rows of `assets/normal_admission_rules.tsv`; the table of
the normals lies beside the files of the panel (`normals_basecalling`).

**A new normal with one command, the next version with another.** `tools/normals.py add` takes a healthy person's sample from the files of the
sequencer to its place among the normals of the panel: room on the disk, the run, the checks of depth, sex and person, the counts, the alignment cut
to the regions, and its rows. No two normals may be the same person: the genotypes at 3,000 common variants inside the regions are compared
with every normal there is. `tools/normals.py version` makes the next version of the counts, the limits and the lists beside the versions there are,
says what changed and prints the lines `nextflow.config` needs. Nothing is deleted, and no file of the panel lies in the repository. The limits are
rows of `assets/normal_admission_rules.tsv`, provisional.

**Small losses made in the reads.** The measurement of the copy number took for granted that a junction is found where molecules cross it.
`tools/measure_cnv_junctions.py` cuts a piece out of the reads of one copy of a chromosome, as the sequencer would have given them; they
are aligned again and called by the callers of the pipeline. With three normals, ten genes, and one or three exons in 100, 50 or 30 % of the
cells, each of the 122 junctions that three molecules or more cross was found at both edges, by at least four of the five callers, and 15 of
the 22 that one or two cross. At the same places the reads as they are show none.

**The verdict against the normals makes the starting view of the pan-heme panel.** Where the readings against the normals were made, the tables
of the changes, of the regions and of the segments start with what the normals show: tiers 1 and 2 for every gene, and tier 3, with
the word "weak", for losses of the genes the panel lists as deletion targets and for the directions it marks for a gene (`cnv_view_marked_tiers` in
`assets/cnv_normal_rules.tsv`). The rows of the method against the run-mates stay, under a button of their own that says how many they are
("Present method only: 97"). A gene without reads that every normal reads says "no reads: both copies lost?". ExomeDepth does not vote any more
and is not run (`cnv_normals_exome_depth`, `exome_depth_votes`); its step stays for the next measurement with more normals. A new rule of the
report's tables, `starts_on`, names the button a table starts on when a file is there; without the file the button and its columns
are not there. Nothing changes for a panel without normals.

**A gene lost in both copies is seen first.** A segment with a bin without cover was held back from the starting view, because nobody knew
whether the bin can be read at all. The gene-level step asks now: where a run-mate has its usual depth at the bin and the sample has no reads, or
almost none, it is a finding. Such a loss enters the starting view as "no reads: both copies lost?" (new column `no_reads`; where one copy is
expected, "the only copy"). A place that no run-mate has its usual depth at either holds a segment back as before. The
limits are rows of `assets/gene_cnv_rules.tsv` and provisional. No row leaves the starting view.

**Copy number against the normals, in the pipeline and in the report.** `COPY_NUMBER_NORMALS` runs the readings and the verdict for the samples of
the one panel whose normals are counted (`cnv_normals_panel`); the bins, the counts of the normals and the limits lie in a folder beside
the panel (`cnv_normals`, checked against `cnv_normals_md5`). A new normal needs its own count and no new alignment. In the report
the verdict stands beside the present call of each region (column "Against the normals"), and two new tables show every gene and piece of a gene with
all its readings, and the two copies of each chromosome arm. The gene-level step, its table and what the report shows first do not change. X and Y are "not
assessed" until two normals of the sex are there. For samples of any other panel nothing runs and nothing is shown.

**Copy number read against the normals of the panel: the readings and the verdict.** A sample was read against its run-mates, and a healthy
sample showed 83 to 116 changes of genes. `bin/derive_cnv_bins.py` cuts fixed bins for a panel, `bin/cnv_count.py` counts a sample or a normal
once, and four readings are made: CNVkit against the pooled normals (`bin/cnv_pool.py`), ExomeDepth on the same counts
(`bin/cnv_exome_depth.py`), the two copies of the chromosome on the phased molecules (`bin/cnv_parents.py`), and a junction at both edges.
`bin/cnv_verdict.py` lets them vote: the two readings of depth are one vote, a reading that fails its own check abstains, and a gene that could
not be read is "not assessed" and not unchanged. `bin/cnv_arms.py` reads the two copies of each chromosome arm. The rules stand in
`assets/cnv_normal_rules.tsv`; the limits come from the normals (`bin/derive_cnv_limits.py`) and lie beside their counts, outside
the repository. `tools/measure_cnv_changes.py` takes out or adds the reads of a copy over an exon, a gene or an arm and asks what is found. All limits are
provisional: they were measured with three normals.

**Regions that read low in every normal.** The lists of the normals have a new one, `low_regions.tsv`: the regions of the panel that the
gene-level step calls lost in a normal, and in which normals. Beside such a region, its segments and the changes made from them, and
in a list of the tab Quality, the report says "Reads low in every normal: a loss cannot be told from depth here." where all normals it was read in
show it. The regions come from the tables of the normals (`--region-table` of `bin/derive_normal_lists.py` names one that does not lie among
the results of its run) and are found by their place, so that a panel with other edges finds them too. No call, view or filter changes.

**Hotspots that are stretches have two lines.** The inserted and deleted pieces in an exon or a range of residues are counted apart: those of
1 or 2 bases, and those of 3 bases or more, each against the same line of the normals. The assay makes many of the first kind, and a true
frameshift can be one base long, so both are shown. A new column says how all changes of the line compare with the normals, beside the one
for the change that is shown. **Corrected with it:** at a hotspot that names a frameshift (G646fs, W288fs) a piece is now counted by the first
residue that differs after it. An aligner writes a base more in a run of one base at the start of the run; the commonest frameshift of
ASXL1 lies nine bases before the codon it is named by, and was not counted at its hotspot. The tables of the callers are made another way and do not change.

**Known places: from how many reads a normal counts.** The table has a second number beside `normals`: `normals_any`, for which one read is
enough. The words beside a junction give both where they differ ("Also in 2 of 3 normals (3 of 3 where one read is enough)"), and the head of
the table says from how many reads on a normal counts. Two more places of PAR1 on chromosome X have a row: chrX:583,281-1,347,990 and
chrX:820,181-1,219,472, both inversions by the orientation of their reads and whole on GRCh38, so no event.

**A mobile element among the known places.** The table of known places has a new kind of row, `mobile_element`: an element that copies itself
to other places. Beside a junction with one end in it the report asks to look whether the whole piece was inserted, since a break of a true
rearrangement can fall into the element as well. `bin/mobile_elements.py` reads the alignment at the other end: only where reads join both
edges of the element to one place, not more than `mobile_element_gap_bp` (50) apart, with the element between them, does the report say
"not an event". One edge alone, or a partner in an immunoglobulin or T-cell receptor locus, leaves the tier as it is. The first
element is the one of 2.9 kb beside MYC on chromosome 8. Nothing is filtered.

**An inherited difference at a listed place no longer blocks a risk group.** A junction the report shows as "not an event" (a place of
the table of known places, every read whole on GRCh38) now counts as absent for the risk card, unless another junction of the same pair
stands; the card says beside it that it is a known inherited difference and not that rearrangement, in words made from the pair. A junction
whole on GRCh38 at a place nobody has looked at stays "not read", and one with a read that is split there is found, as before.

**What the normals carry, beside every row.** `bin/derive_normal_lists.py` reads the normals of a panel once and writes lists of their
junctions, small variants, stretches of repeated sequence, altered segments and hotspots, each with a head (panel, version,
number of normals, date, rules) and a checksum; no normal is named in them. `bin/mark_normal_lists.py` writes beside each
junction, small variant and segment of a sample in how many of the normals its place was found, among those in which it was read, and the
class: inherited, technical or not settled. The report has the fact as a measure on the line of a variant, below the molecules of a
rearrangement, in the table of the segments and in the final report. The lists mark and delete nothing: no row leaves a view, a filter
or a tier through them. A limit for that can be set by the laboratory from 21 normals on (`limit_technical` of `assets/normal_list_rules.tsv`);
a rearrangement with a name, a hotspot and a pathogenic variant of a gene of the germline list would stay even then. The step
runs only where a panel's lists are named (`params.normal_lists`, a folder outside the repository, with its checksum). All limits are provisional.

**The normals and their lists are named.** `params.normals_hg38` and `params.normal_lists` point to the folder of the panel on the laboratory's
server: three normals, lists of version 1, held by checksum. Every sample of every panel is read beside them. With three normals the lists only
mark. The stub run has made-up stand-ins with no row, so the two steps run in it as well.

**The pictures of regions that were not read.** For a sample without a Y the gene-level depth step draws the regions of chrY and writes
them apart as not read. The report stopped at such a picture, for it belonged to no row of the table. It now leaves the picture out, as
the row is; a picture that belongs to no row of either file still stops it. No run had met this: it needs run mates and a panel with regions on chrY.

**A report without the methylation tools passes its check.** A run without `--sparsh` and `--sparsh_multiome` ended at the check of the
report: it looked for a line of its own for each page of the tools, where the report rightly says once for all of them that the
steps did not run.

**A field of the final report keeps its lines.** A text of two lines that the reader only clicked into became one line on the page
until it was drawn again.

**The card of the risk group.** The sample sheet has an optional column `tumour_percent`, the share of tumour cells the laboratory
measured after sorting. The card takes it where the copy number fit states no share, and only there, and names its source; without
either the last group is not given, as before. The limit under which a share is called low stays at 50 percent and is marked as
provisional, on the card as well. The card can be put into the final report: it is left out at first, a box on the card includes it, and it
prints as the chosen hypothesis gives it (`report_final_sections.tsv`, kind `risk`). A selection that holds the card is held against a
rebuilt report like any other row.

**The reads at every hotspot, whatever the callers say.** A new step counts the reads on GRCh38 at every hotspot of the panel's
table (`bin/hotspot_reads.py`). At a residue the three bases of its codon are read together; in a region of insertions and
deletions the inserted and deleted pieces are counted with their length. For each change the table has the reads, the strands,
the molecules, the share, the callers that report it, and whether it is the change the row names or another one at the residue. One
read is shown as well. A place without a change says how much could be missed ("0 of 64 reads; up to 5% could be missed"), and a
place with fewer reads than the limit says "not read". The part "Hotspots" of the tab of the variants shows one line per
hotspot with a page of its reads; every line can be included in the final report, and one that no caller has says "Seen in
reads only, no caller reports it." The first tab names only a hotspot with a change above the normals that no caller has. No call
is made from these counts, and no tier, filter or default view reads them. `assets/hotspot_regions.tsv` gives the residues
of the regions the hotspot table names by a word.

**The strands of a small variant, and the same place in the normals.** Beside every row of the clinical table stand its reads by strand
and, where alignments of normals are named (`params.normals_hg38`, a table outside the repository with its checksum), the same
change at the same place there (`bin/variant_strands.py`, `bin/normal_reads.py`). One line says "Probably an error of the assay at a
methylated CpG" where three things hold: C to T or G to A at a CpG, on one strand only although the other has enough reads, and as
often in the normals. Where the normals were not read there it says so instead. The line removes and hides nothing. Its limits and
words are the rows of `assets/normal_read_rules.tsv`, all provisional. A normal is never compared with itself.

**A junction that GRCh38 reads through in one piece makes no risk group.** Every read of a named junction may run through in one
piece on GRCh38: then it is a difference between the references. The card of the risk group now says "not read" for it, with
these words, whether its place is a known one or not, so it can neither make a group nor let the lowest one be given. One read
that is split there is enough for the junction to count as before. The table of known places has a row for an inherited
insertion of about 3 kb that T2T lacks and GRCh38 has, whose reads were named t(14;16) in a normal; the report says "not an
event" there where every read bears it out.

**The risk group of a disease.** A panel can name two tables, `risk_lesions` and `risk_rules`. The report of a sample whose sheet names
the disease group of these tables shows one card on its first tab: the group, the rule that gave it, every lesion with its
evidence, and the reference (`bin/report_builder/risk_group.py`). The first rule that is met gives the group. Copies are read
from the selected hypothesis and from the gene-level table, against the copies the hypothesis expects there; where the two do not
agree, or the share of tumour cells cannot be stated, the lesion was not read. A lesion that was not read is never taken as
absent: the group is given only where every way it could turn out leads to the same one, and otherwise the card says "not
assessed" and names what is missing. The card follows the hypothesis chosen. The column `risk_group` of the dictionary stands
beside the tier of a named pair, on the tab, in the tab of the genes and in the final report. `assets/report_disease_groups.tsv`
holds what a report says of the material of a disease group. Every other report is as before.

**The disease group of a sample.** The sample sheet has an optional column `disease_group`, one of the virtual panels of the
panel. The report of such a sample opens with that button chosen, says so in its header and beside the buttons, and
counts what lies outside, with a button that shows all genes. No table, call or other step changes, and without a value
the report opens on all genes as before (`bin/report_builder/disease_group.py`). The table of the sample sheet's row has a line
for it only where it is stated (column `shown` of `sample_sheet_columns.tsv`). On a phone the name of a line of filters stands over
its buttons.

**The Jung 2015 score.** The report says that its cutoffs are still chosen by the depth of the main alignment, also where the
score is read from all reads.

**A panel outside the repository, with tables of its own.** The block `HEME_v1_2` of `conf/panels.config` names aWGS_HEME v1.2, the
panel for every blood cancer. Its files lie in the folder `params.heme_panel_dir`, not here; the block holds their names and
checksums. Without the folder every other panel runs as before, and a sample of this one stops the run with one line that
names it. A block can name its own table in the place of a shared one: the fusion dictionary, the anchors, the lesion targets, the
gene aliases, the karyotype lesions, the hotspots, the exceptions of the panel check, the extracts of gnomAD, and four tables and
single texts of the report (`bin/panel_report_tables.py`). The table is chosen by the panel of the sample, so a run may hold
samples of two panels. A panel whose target file has had one release is checked against the genome outside it
(`check_enrichment_depth.py --no-added-intervals`). `assets/PANEL_README.md` says for each key whether it is shared. For every panel of the
present a test puts a made-up break in both genes of each named pair that lies on it, at places read from the panel files, and asks
the annotation for the name and the tier of the pair (`tests/test_named_pairs_on_panel.py`).

**The strands of a molecule.** A duplex pore reads the two strands of a molecule one after the other, as two reads. Behind a
junction they count once now: `support_molecules` holds molecules, the new columns `junction_reads` and `molecules_from`
the reads they were counted from. Two reads are the strands of one molecule when the same pore read them within 5 seconds,
in opposite directions, and each covers half of the other (rows of `al_evidence_rules.tsv`; `bin/strand_pairs.py`). A read
whose pore and time are not known stands for a molecule of its own, and the row says so.

**Known places.** A panel can name a table of places where a junction is known not to be what it seems, because the
reference lacks a piece or people inherit a difference (`known_places`, `known_places_t2t.tsv`). Its words stand beside
the name and the tier of such an event wherever the report shows them, and beside the segment of the copy number table
that has the junction at both edges. They filter nothing and change no tier and no view.
`bin/derive_known_place_normals.py` counts the normals that carry each place, and finds further ones: a junction at both
edges of a copy number segment that two samples have and a normal carries gets a row.

**Not an event.** The table of known places also says whether a junction at the place is an event at all (column `event`: yes,
no, not said). Where it says no of both ends, as at the inversions that end where T2T lacks a piece of PAR1, and every read
that carries the junction runs through in one piece on GRCh38, the report shows "not an event" in place of the tier and
keeps the dictionary's tier in a column of its own. Where one read or more does not, or none was counted, the tier stays and
a line says that the reads do not confirm the words of the place (rule `added_line` of `report_forms.tsv`). A row for one end alone
never says so. The event stays in the table, its call, name and view unchanged, and it can be included.

**The line of the changes inside genes.** The line under the genome lists the segments that meet a gene. Those beside a gene and
those at a known inherited place are one count each, which opens the table of the changes with just these rows
(`changes_apart` of `report_drawing_rules.tsv`, two more buttons of the table). The table keeps every row.

**Facts beside a finding.** Two new steps read a fact each from the alignments, for the report of a case. They change no call,
tier, filter or view, and no table of findings. JUNCTIONS_ON_HG38 (`bin/junctions_on_hg38.py`): on how many of the reads that
carry a junction one alignment to GRCh38 runs through the break in one piece ("0 of 40 reads"); such a read is split on T2T
because of the reference. ALLELE_MOLECULES (`bin/allele_molecules.py`): how many molecules the reads with the alternate allele
of a small variant are ("12 of 87 reads, 11 molecules"), the two strands of a molecule counted once. Their limits are the rows
of `alignment_fact_rules.tsv`. A table of the report takes such columns from a file by the rule `facts_from`.

**A deletion of a whole pharmacogenomic entry.** Where junctions take in the whole interval of an entry, its result on the tab
says so: the molecules of these deletions together, the number of callers, and for an allele class that depth decides that the
genotype is not given until the copy number is validated (`<id>.pgx_entry_deletions.tsv`, PGX_DEPTH_FACTS). An entry that lies
inside a receptor locus of the panel (key `receptor_loci` of its block) is said to be probably rearranged by the leukaemic
cells and not lost by inheritance. State, class and result stay. The buttons of the drugs look as the other buttons do.

**The variants the report carries.** The table of every small-variant row made most of a report's size, and nearly all of it is
intronic and intergenic. A new step, EXONS_SMALL_VARIANTS (`bin/small_variant_exons.py`), writes the rows that lie in an exon
of any transcript or within 10 bases of one, and those another rule keeps: a consequence of VEP on any transcript, ClinVar,
a hotspot, a Filter that passes, a row that cannot be judged. The column `kept_because` names the rules. The report reads
that table; the table of every row is published as before, and the page names its file and counts what is left out. The
exons are `assets/exon_intervals_hg38.tsv.gz` (every transcript of the RefSeq annotation, made by
`bin/derive_exon_intervals.py`) and, for transcripts it does not hold, what VEP says; the impact of each term is
`assets/vep_consequence_impacts.tsv`; the margin is a row of the rules table. `tools/check_exon_rows.py` finds the rows that
must be there a second way. Read pages of rows outside the panel genes are drawn only where ClinVar calls the variant
pathogenic, likely pathogenic or conflicting; the other rows stay in the clinical table with their position as text.

**Genes that are read in part.** A panel can name a table of genes that the run cannot read as a whole, with the words of the
laboratory for each (`partly_covered_genes`, `partly_covered_genes_AL_v2.tsv`). They stand beside the gene in the tab
Genes, in every row that names it, in the final report where such a row is included, and once on the tab Quality. They
filter nothing; a panel without the table prints nothing. (`bin/report_builder/partly_covered.py`)

**Two transcripts, one source, one position.** The consequence of a small variant (VEP) and its description
(VariantValidator, CAVA) can be of two transcripts: each names its own then, in the line, in the opened record and in the
tab Genes. The tablet of the population says which source its frequency is from, VEP or the gnomAD files, and says so where
the record in gnomAD fails gnomAD's own filter. Where the star-allele engine names no allele but answers one position,
the entry shows that answer as a fact; its state stays "not assessed". The depth facts of a pending allele class begin
with every deletion that takes in the whole entry, with molecules and callers; no genotype is read from them.

**The fusion dictionary, corrected.** 39 cells of 33 rows of `al_fusion_dictionary.tsv` have other words: 30 references (23 of
them carried the PubMed number of another paper; where no publication was found the row says so and stays), six entities,
and three names with their bands in the order of the nomenclature. No tier, scope, match or order changes, and no call.
`tools/apply_cell_changes.py` writes such a table of changes and stops when a pair or a text before is not found once.

**A gene the reference holds in part.** An annotation leaves out a transcript of which its reference holds a piece only, and
the report drew no exons there. `bin/derive_transcript_exons.py` takes a small table of transcripts placed by their sequence
now (`--placed`, `transcripts_placed_by_sequence.tsv`, with the source of each). Where such a transcript has an exon that is
shorter than on another copy, the drawing says so where it names the exon. One transcript of T2T is placed; every other row
of the two tables of exons is as it was.

**Merge and hg38 alignment, faster.** MERGE_MINKNOW counts the primary records on the sequencer's own files, several side by
side, while it copies them, and hands the number on; REALIGN_HG38 no longer reads the merged file once more to count it.
The aligner waited for the program that writes its reads as text: that one has threads now, and a buffer in memory
(`pipe_buffer.py`) between the two lets both go on. The sort has more threads and memory, and the count and the index at the
end run side by side. For the largest sample of the timed run, alone on the machine, the merge took 2 to 3 minutes and the alignment 27; in the timed run,
beside other steps, they took 13 and 49. The alignment is the same, record for record with all tags and in the same order.

**Pileup of the classifier.** The programs that turn the hg38 alignment back into reads have threads. The input stays the hg38
alignment: read from the sequencer's file the records on GRCh37 are the same as a set, but not in their order, and modkit
takes its threshold from a sample of the reads that depends on the order.

**T2T alignment, the check at the end.** The check for old contig names in the SA tags reads the alignment with threads. The commands
of the alignment are untouched; one leukaemia sample and one normal of the pan-heme panel, aligned again, are the same
as before, record for record.

**What a step reserves.** `conf/resources.config` gives single steps the processors and the memory they were measured to need.
GENE_CNV, ICHORCNA, ANNOVAR and the IGV steps reserved 16 processors and worked on one; they reserve 2. MERGE_MINKNOW reserves 8,
SPARSH 4, SEVERUS 8. cuteSV has 64 GB, above its peak of 39. No tool is told another number than before.

**Depth of a sample counted once.** The gene-level copy number sets each sample against the others of the run, and counted
the depth of all of them again in every task: over 21 samples each alignment was read 21 times. PANEL_BINS now writes the
bins of a panel once and PANEL_DEPTH counts each sample once; GENE_CNV reads the counts, and stops where a count was made
for another panel file, bin size or mapping quality. The bins, the counting rule and every table and drawing are the same,
byte for byte, on the three samples it was tried on.

**Report page, repaired.** Where the table of the copy number hypotheses arrived after the drawings, the page kept
an empty list of its rows until it was loaded again: another hypothesis chosen by the reader fell back to the
pipeline's, and the final report said of its row that it is no longer in the table and stood without the karyotype.
The page now keeps nothing it read from a table that was not loaded yet, and what asks too early waits. No call and
no table of a case is touched. A report built with 0.2.0 shows it at times on a slow computer; loading the page
again puts it right.

**Signatures of the methylation tool.** The report now says of every signature what the tool reads of it: its word,
the cutoffs and what they rest on, the score, the place among the reference cases, what the reading means, its limits
and what was not read. A signature the tool does not assess in the lineage of the sample prints "Not assessed" and
nothing else, although the file of the tool holds a high or low for it; those stand in a closed list. Without an age the
adult and the paediatric reading both stand, and the report says where they differ. Where the tool gives a signature
neither a word nor a cutoff the report says "No cutoff". Words, cutoffs and sentences come from the tool: the sentences
are rows of `report_signature_words.tsv`, taken from its texts, and `report_signature_regions.tsv` says where its
regions lie, so that a region without a read because it lies at a target of the panel is named as missing by design.
Everything can be changed, on the tab and in the final report: a changed cutoff works the word out again and is marked
"Cutoff set by the reader", with the tool's beside it. An included signature stands in a table of its own in the final
report; its picture is included by its own box, and shows the cutoffs as lines and a legend. The signatures are for
research use and feed no rule.

**Drug response, the meaning.** A sentence made for named genotypes is printed as the meaning only of a patient who
has one of them. Any other patient reads that an effect is reported for other genotypes, or that no such allele was
found; the sentence itself stands below, called "In general". `pgx_implications.tsv` has a new column `made_for` with
the phenotypes a general sentence of the star-allele engine is made for. No genotype, state or finding changes.

**A selection made on an earlier report.** The box "The tables have changed since this selection was made" is gone from
the final report. `report_columns.tsv` says of each column whether it holds a result or a wording (`compared`). Another
wording is used and nothing is said. Where a result differs, or a selected row or the chosen hypothesis is no longer in
the tables, one line above the page says how many, on the screen only, with a list and the button Accept, which stores
the new values. Printing and saving ask once while something is not accepted. `render_final_report.py` writes the
differences to its log and counts them in its last line; the page says nothing of them. A chosen hypothesis that is gone
is named there, and the one the report starts on stands for it.

**A row of another hypothesis.** A row of a table that follows the chosen hypothesis, ticked under one hypothesis and left
ticked after another is chosen, is left out of the final report, and the page no longer says so in a box. One line above
the page, on the screen only, counts such rows, with a list and a button that takes their ticks out. Choosing another
hypothesis no longer asks and no longer takes ticks, exclusions or reasons out: the rows are in the report again when
their hypothesis is chosen. The header, the tabs and the counter of a table count the rows that print, and "Clear
included" of a table leaves the ticks of another hypothesis. `render_final_report.py` names the rows and counts them in
its log; `--strict` ends with 1 on them, as before. The word for the choice is the label `choice_word` of the table.

**What the printed page no longer says.** An edited text that is not applied because its original has changed, how a rerun
follows another hypothesis, and that the drawing of the genome or the karyotype is not included stand above the page on the
screen only; the line of an edited text names the part it stands in and has a button that goes to it.
`render_final_report.py` writes the same sentences to its log. In the table of hypotheses only the chosen one is printed:
another one that is ticked keeps its tick and is named on the screen and in the log like the rows of another
hypothesis, so `--strict` ends with 1 on it too. Without a finding the line of the drug response reads "No finding among the included entries."
Two things stay on the page: "chosen in this report; the pipeline selected hypothesis ...", and, where a table prints
copy numbers of another hypothesis than the chosen one, a sentence that names both. It can be neither written over
nor left out, and it no longer stands at a table that prints none of these columns; under the summary it names the table.

**No plain grey drawing of copy number in the final report.** With the karyotype left out the circle on page 1 is not
printed, for a grey ring reads as no change. Where it shows an included rearrangement it stays with the arcs and their names, without the
ring of the copies, and under it stands "Rearrangements only; copy number is not shown." The diagnosis stays on page 1 in both cases, the
buttons keep the reader's choice, and the circle comes back with the karyotype. The same holds for the drawing of the genome, a
chromosome, a gene and the large circle where the report holds no copy numbers for them. The screen says in one line for each what was
left out and why; `render_final_report.py` 0.12.0 does the same and writes it to its log.

**The word of a signature read from its place.** High, average or low is worked out by the report from the two ends of the
middle of the reference cases and rests on no word of the tool. "The word is this report's and not the tool's: it describes
the place among the reference cases of the lineage and is not a tested cutoff." stands beside each such word, on the tab and
in the final report. Where the tool names a word itself, it has to be the word the report reads, else the builder stops.

**SPARSH multiome 0.7.1.** The pin moves from 0.7.0 at the laboratory's word. No value changes: the tool runs its two marrow steps
side by side, and the add-on leaves out the tool's own search for rearrangements by its option `--no_sv_screen`, for the pipeline
has its own callers (`sparsh_multiome_no_sv_screen`, on by default; the status row and the versions table say so). The proofs are in
`docs/HANDOFF_2026-12-31_multiome_071.md`.

**SPARSH multiome 0.7.0.** The pin moves from 0.6.8 at the laboratory's word. Up to 0.6.8 the tool compared the predicted
expression with a wrong reference file, so the z values, the fold changes and the marks of genes in earlier reports do not
hold, and the outside classifiers read uncorrected values. The main input stays the reads outside the targets. For the
methylation signatures the block of the panel names (`multiome_second_alignment_signatures`) the tool also gets
the alignment of all reads, as a second alignment, so that regions near a target are read again. The report says beside such
a signature that it was read from all reads, with the count of its regions, and no longer calls a region missing by design.

**Predicted gene expression.** The report marks a gene only where SPARSH multiome 0.7.0 marks it, against reference cases of
the same lineage and blast level, and says what they were: the lineage, the level as the tool names it and the number of
cases. The tool makes this comparison in one lineage; in every other the report prints its one line, "Gene expression: not
assessable in this lineage by this method.", and no z value and no mark, in the drawing, the tables, the filters and the
final report. Which case it is comes from the tool's own state. A gene it could not judge reads "not assessed", which does not
mean normal. The three columns that rested on the wrong reference file (`ref_mean_log2_tpm1`, `log2fc_vs_ref`,
`zscore_vs_ref`) are in no report any more; `columns_not_shown` of the manifest names them. A file of 0.7.0 or later
without the comparison or one of its fields stops the builder. The heat map of a signature is another thing: it
shows each gene of that signature among the signature's own reference cases, as the page of the tool does.

**CD66c** is left out of the markers, at the laboratory's decision. Over the table of the signatures stands which of them were read
from all reads.

**Workflows on GitHub.** The stub run and the tests run on GitHub's machines without the laboratory's server.

## 0.2.0, 29 December 2026

**Proof of concept on three samples with the panel aWGS_AL_v2. Not validated for clinical use.** The changes were
tested by regression: stored results are compared before and after each change. How often a call is right was not
measured.

**Panel.** One panel for AML and ALL, aWGS_AL_v2, with its target files as released at rev 5.2. Every file is held
to a checksum, the tables are checked against the panel before a sample is touched, and the target file that was
loaded in the sequencer is checked against the depth. The first AML and ALL panels stay for reanalysis and give the
same result as before.

**Rearrangements.** SAVANA joins Sniffles2, cuteSV and Severus; nanomonsv confirms. Junctions are typed by their
orientation, joined into events, and counted in molecules. Genes with many partners and enhancers fire in a window
of their own. Artefacts seen in several patients are listed and excluded by a table. Nothing is dropped for weak
support: the table keeps it and the report starts from a filter the reader can change.

**Copy number.** New: ploidy, purity and allele state of the whole genome as a set of hypotheses, each with a
karyotype line in ISCN form; loss of one parent's copy inside an arm; one picture per hypothesis. Copy number of
every panel gene by exon, with the junctions at its edges. The sex of a sample is read from depth where the sheet
does not give it.

**Small variants.** New path: ClairS-TO, DeepSomatic and Clair3 in one table, annotated by VEP, ANNOVAR, CAVA,
gnomAD and ClinVar, named by VariantValidator, scored by OncoVI, and sorted by the rules of the laboratory's
targeted pipeline. Every row that does not pass keeps its reason. GeneBe, CancerVar, OncoKB and MobiDetails are
asked for the report, with every answer cached.

**Duplications inside a gene.** Exons, reading frame, repeats at the site and carriers in the run stand beside each
row.

**Germline and pharmacogenomics.** New: a table of germline candidates, and 42 entries of pharmacogenomics, by
PharmCAT and position by position. A place that was not read says "not assessed".

**Methylation classifiers.** New and off by default: SPARSH 1.1.0 and SPARSH multiome 0.6.8, with AMLmapR,
ALLCatchR2 and MD-ALL. Research use only.

**Report.** New: one folder per case that opens without a network, with ten tabs, IGV pages for its rows and a
check of everything the run should have published. The reader includes, excludes and annotates; the final report
follows from that choice, on A4, with every part, text and drawing in the reader's hand. The browser and the
command line make the same page.

**Under the hood.** Tools outside the repository are pinned and checked at the start of a step. Every run records its
commit and its versions. Genes, coordinates, thresholds and wording stand in tables and not in code, and a gate
holds the code to it. 139 test files; GitHub runs the lint, the stub run and the tests on every change of `main`.

**Known limitations** are in the [README](README.md#known-limitations).

## 0.1.0

The first version: two references, three structural callers, names from a dictionary and anchors, ClairS-TO,
ichorCNA, Clair3 with VEP, the duplication callers, the AML and the ALL panel. Ported from
[patkarlab/mm-awgs-nextflow](https://github.com/patkarlab/mm-awgs-nextflow).
