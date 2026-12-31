#!/usr/bin/env Rscript
# cnv_exome_depth.R SAMPLE.tsv OUT_PREFIX TRANSITION_PROBABILITY
#
# ExomeDepth (Plagnol and others, 2012), the caller inside DECoN, on counts it is given. Called by bin/cnv_exome_depth.py, which
# makes the table: chrom, start, end, name, sample, reference (molecules of the sample and of the pooled normals at each exon).
#
# DECoN counts reads itself, by their overlap with an exon; a long read that passes over an exon with a deletion would show it.
# The counts here are those of bin/cnv_count.py. No limit is applied: every call is written with its Bayes factor, and
# the overdispersion that ExomeDepth fits stands in OUT_PREFIX.fit.tsv.
suppressPackageStartupMessages(library(ExomeDepth))
arg <- commandArgs(trailingOnly = TRUE)
if (length(arg) == 1 && arg[1] == "--version") {
    cat("cnv_exome_depth.R 0.1.0, ExomeDepth", as.character(packageVersion("ExomeDepth")), "\n")
    quit()
}
if (length(arg) != 3) stop("SAMPLE.tsv OUT_PREFIX TRANSITION_PROBABILITY")
d <- read.delim(arg[1], stringsAsFactors = FALSE)
x <- new("ExomeDepth", test = d$sample, reference = d$reference, formula = "cbind(test, reference) ~ 1")
x <- CallCNVs(x, transition.probability = as.numeric(arg[3]), chromosome = d$chrom, start = d$start, end = d$end, name = d$name)
calls <- x@CNV.calls
out <- if (is.null(calls) || nrow(calls) == 0) {
    data.frame(first = integer(0), last = integer(0), type = character(0), bf = numeric(0), expected = numeric(0), observed = numeric(0), ratio = numeric(0))
} else {
    data.frame(first = calls$start.p, last = calls$end.p, type = calls$type, bf = calls$BF, expected = calls$reads.expected, observed = calls$reads.observed, ratio = calls$reads.ratio)
}
write.table(out, paste0(arg[2], ".calls.tsv"), sep = "\t", quote = FALSE, row.names = FALSE)
write.table(data.frame(exons = nrow(d), correlation = round(cor(d$sample, d$reference), 5), phi = signif(x@phi[1], 5), expected_share = signif(x@expected[1], 5)),
            paste0(arg[2], ".fit.tsv"), sep = "\t", quote = FALSE, row.names = FALSE)
