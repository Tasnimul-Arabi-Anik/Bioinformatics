#!/usr/bin/env Rscript

args <- commandArgs(trailingOnly = TRUE)
if (length(args) < 3) {
  stop("Usage: run_panstripe_optional.R <gene_presence_absence.Rtab> <treefile> <outdir> [nboot=1000]")
}

rtab_file <- normalizePath(args[[1]], mustWork = TRUE)
tree_file <- normalizePath(args[[2]], mustWork = TRUE)
out_dir <- args[[3]]
nboot <- if (length(args) >= 4) as.integer(args[[4]]) else 1000
if (is.na(nboot) || nboot < 1) stop("nboot must be a positive integer")

suppressPackageStartupMessages({
  library(ape)
  library(panstripe)
})

dir.create(out_dir, recursive = TRUE, showWarnings = FALSE)
pa <- read_rtab(rtab_file)
tree <- read.tree(tree_file)

missing_in_tree <- setdiff(rownames(pa), tree$tip.label)
missing_in_pa <- setdiff(tree$tip.label, rownames(pa))
writeLines(c(
  paste("Panstripe version:", as.character(packageVersion("panstripe"))),
  paste("Rtab:", rtab_file),
  paste("Tree:", tree_file),
  paste("Presence/absence genomes:", nrow(pa)),
  paste("Presence/absence genes:", ncol(pa)),
  paste("Tree tips:", length(tree$tip.label)),
  paste("Missing PA genomes in tree:", paste(missing_in_tree, collapse = ", ")),
  paste("Missing tree tips in PA:", paste(missing_in_pa, collapse = ", "))
), file.path(out_dir, "panstripe_input_check.txt"))

if (length(missing_in_tree) > 0 || length(missing_in_pa) > 0) {
  stop("Tree tips and presence/absence genome rows do not match; see panstripe_input_check.txt")
}

set.seed(20260704)
fit <- panstripe(
  pa,
  tree,
  asr_method = "max.parsimony",
  family = "Tweedie",
  fit_method = "glm",
  ci_type = "perc",
  nboot = nboot,
  boot_type = "branch",
  conf = 0.95,
  quiet = FALSE
)

saveRDS(fit, file.path(out_dir, "panstripe_fit.rds"))
capture.output({
  print(fit)
  str(fit, max.level = 2)
}, file = file.path(out_dir, "panstripe_fit_structure.txt"))

for (name in names(fit)) {
  value <- fit[[name]]
  if (is.data.frame(value) || is.matrix(value)) {
    write.csv(value, file.path(out_dir, paste0("panstripe_", name, ".csv")), row.names = TRUE)
  }
}

writeLines("Panstripe analysis complete", file.path(out_dir, "DONE.txt"))

