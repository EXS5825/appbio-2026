#
# Evaluate differential expression results against a simulated ground truth.
#
# Reads the simulated count file, which holds the true status of every gene
# (changed / unchanged), and the result files from edgeR and DESeq2. For each
# method, every gene is classified at the chosen FDR threshold as:
#
#   TP  changed   and FDR <  threshold
#   FP  unchanged and FDR <  threshold
#   TN  unchanged and FDR >= threshold
#   FN  changed   and FDR >= threshold
#
# Genes missing from a result file (removed by the method's own low-count
# filter) or with no adjusted p-value (NA, e.g. DESeq2 independent filtering)
# are counted as NOT significant. They stay in the evaluation, so a changed
# gene that a method filtered out counts as a false negative.
#
# The evaluation is reported for all genes with data and, if the count file
# has a filter column, for the genes that pass the coverage filter.
# The two methods are then compared with each other.
#
# Requires only base R.
#
# Usage: Rscript src/evaluate.r
#

# Ground truth: simulated counts with gene, status and filter columns
COUNT_FILE = "simulated_counts.csv"

# edgeR results (needs a gene column and an adjusted p-value column)
EDGER_FILE = "edger.csv"

# DESeq2 results (needs a gene column and an adjusted p-value column)
DESEQ2_FILE = "deseq2.csv"

# Name of the gene identifier column (falls back to "gene" if not found)
GENE_COLUMN = "id"

# Name of the adjusted p-value column (falls back to "padj" if not found)
FDR_COLUMN = "FDR"

# FDR threshold for calling a gene significant
FDR = 0.05

# Drop genes whose total count across all samples is below this (0 keeps all)
MIN_TOTAL = 1

# Output: summary metrics, one row per method and gene set
SUMMARY_FILE = "evaluation_summary.csv"

# Output: per-gene table with the FDR and call from each method
GENES_FILE = "evaluation_genes.csv"

# --- all definitions above the line, all code below the line ---

# Print a #-prefixed progress line to stderr.
say <- function(fmt, ...) message("# ", sprintf(fmt, ...))

# Percentage helper that tolerates zero denominators.
pct <- function(x, n) if (n > 0) 100 * x / n else NA

# Ratio helper that returns NA instead of NaN for 0/0.
ratio <- function(x, n) if (n > 0) x / n else NA

# Rename the gene identifier column to "gene" (GENE_COLUMN, else "gene").
standardize_gene <- function(df, path) {
  col <- if (GENE_COLUMN %in% names(df)) GENE_COLUMN else "gene"
  if (!col %in% names(df)) {
    stop("File ", path, " needs a '", GENE_COLUMN, "' (or 'gene') column. Found: ",
         paste(names(df), collapse = ", "))
  }
  names(df)[names(df) == col] <- "gene"
  df
}

say("")
say("Evaluate differential expression against the simulated ground truth")
say("")
say("FDR threshold: %s", FDR)
say("Minimum total count per gene: %s", MIN_TOTAL)

# ---- Ground truth ----

say("Loading ground truth from: %s", COUNT_FILE)
data <- read.csv(COUNT_FILE, stringsAsFactors = FALSE, check.names = FALSE)
data <- standardize_gene(data, COUNT_FILE)

if (!"status" %in% names(data)) {
  stop("Count file needs a 'status' column. Found: ",
       paste(names(data), collapse = ", "))
}
if (!all(data$status %in% c("changed", "unchanged"))) {
  stop("The status column must contain only 'changed' or 'unchanged'.")
}
has_filter <- "filter" %in% names(data)

# Count columns are the numeric columns other than the annotations.
annot_cols <- intersect(c("gene", "status", "filter"), names(data))
count_cols <- setdiff(names(data)[sapply(data, is.numeric)], annot_cols)
say("Samples found: %d (%s)", length(count_cols), paste(count_cols, collapse = ", "))

say("Genes in count file: %d", nrow(data))
keep <- rowSums(data[, count_cols, drop = FALSE]) >= MIN_TOTAL
say("Removed genes with total count < %s: %d", MIN_TOTAL, sum(!keep))
truth <- data[keep, annot_cols, drop = FALSE]
say("Genes kept for evaluation: %d", nrow(truth))

changed <- truth$status == "changed"
say("Changed genes: %d (%.1f%%)", sum(changed), pct(sum(changed), nrow(truth)))
if (has_filter) {
  pass <- truth$filter == "pass"
  say("Genes passing coverage filter: %d", sum(pass))
  say("Changed genes passing coverage filter: %d (%.1f%%)",
      sum(changed & pass), pct(sum(changed & pass), sum(changed)))
} else {
  say("No filter column found, evaluating all genes only")
}

# ---- Results ----

# Load a result file and return the FDR for every ground-truth gene
# (NA where the gene is absent or has no adjusted p-value).
load_fdr <- function(path, method) {
  say("Loading %s results from: %s", method, path)
  res <- read.csv(path, stringsAsFactors = FALSE, check.names = FALSE)
  res <- standardize_gene(res, path)

  col <- FDR_COLUMN
  if (!col %in% names(res) && "padj" %in% names(res)) col <- "padj"
  if (!col %in% names(res)) {
    stop("File ", path, " needs a '", FDR_COLUMN,
         "' (or 'padj') column. Found: ", paste(names(res), collapse = ", "))
  }
  say("%s genes in results: %d (adjusted p-value column: %s)", method, nrow(res), col)

  fdr <- res[[col]][match(truth$gene, res$gene)]
  absent <- !truth$gene %in% res$gene
  say("%s genes not in results (filtered by the method): %d, counted as not significant",
      method, sum(absent))
  say("%s genes with no adjusted p-value (NA): %d, counted as not significant",
      method, sum(is.na(fdr) & !absent))
  fdr
}

# Classify each gene as TP, FP, TN or FN.
classify <- function(sig) {
  ifelse(changed, ifelse(sig, "TP", "FN"), ifelse(sig, "FP", "TN"))
}

# Compute the confusion counts and derived metrics for a subset of genes.
metrics <- function(call, subset, method, gene_set) {
  x  <- call[subset]
  tp <- sum(x == "TP"); fp <- sum(x == "FP")
  tn <- sum(x == "TN"); fn <- sum(x == "FN")
  data.frame(
    method      = method,
    gene_set    = gene_set,
    genes       = length(x),
    TP = tp, FP = fp, TN = tn, FN = fn,
    sensitivity = ratio(tp, tp + fn),   # fraction of changed genes recovered
    specificity = ratio(tn, tn + fp),   # fraction of unchanged genes left alone
    precision   = ratio(tp, tp + fp),   # fraction of calls that are real
    observed_fdr = ratio(fp, tp + fp)   # should stay near the nominal FDR
  )
}

methods <- list(edgeR = EDGER_FILE, DESeq2 = DESEQ2_FILE)
fdrs  <- list()
calls <- list()
rows  <- list()

for (method in names(methods)) {
  fdr <- load_fdr(methods[[method]], method)
  sig <- !is.na(fdr) & fdr < FDR
  say("%s significant at FDR < %s: %d (%.1f%%)", method, FDR, sum(sig), pct(sum(sig), length(sig)))

  fdrs[[method]]  <- fdr
  calls[[method]] <- classify(sig)

  rows[[length(rows) + 1]] <- metrics(calls[[method]], rep(TRUE, nrow(truth)), method, "all")
  if (has_filter) {
    rows[[length(rows) + 1]] <- metrics(calls[[method]], pass, method, "pass_filter")
  }
}

summary <- do.call(rbind, rows)

# ---- Report ----

say("")
say("Method   Gene set       Genes    TP    FP     TN    FN   Sens   Prec  Obs.FDR")
for (i in seq_len(nrow(summary))) {
  r <- summary[i, ]
  say("%-8s %-12s %6d %5d %5d %6d %5d  %5.3f  %5.3f  %5.3f",
      r$method, r$gene_set, r$genes, r$TP, r$FP, r$TN, r$FN,
      r$sensitivity, r$precision, r$observed_fdr)
}

# ---- Compare edgeR and DESeq2 ----

e_sig <- calls$edgeR  %in% c("TP", "FP")
d_sig <- calls$DESeq2 %in% c("TP", "FP")

say("")
say("Comparing edgeR and DESeq2 calls")
say("Significant in both: %d", sum(e_sig & d_sig))
say("Significant in edgeR only: %d", sum(e_sig & !d_sig))
say("Significant in DESeq2 only: %d", sum(!e_sig & d_sig))
say("True positives found by both: %d", sum(calls$edgeR == "TP" & calls$DESeq2 == "TP"))
say("True positives found by edgeR only: %d", sum(calls$edgeR == "TP" & calls$DESeq2 != "TP"))
say("True positives found by DESeq2 only: %d", sum(calls$edgeR != "TP" & calls$DESeq2 == "TP"))
say("Changed genes missed by both: %d", sum(changed & !e_sig & !d_sig))
say("False positives shared by both: %d", sum(calls$edgeR == "FP" & calls$DESeq2 == "FP"))

# ---- Save ----

numeric_cols <- c("sensitivity", "specificity", "precision", "observed_fdr")
summary[numeric_cols] <- lapply(summary[numeric_cols], round, 4)

say("")
say("Saving summary to: %s", SUMMARY_FILE)
write.csv(summary, SUMMARY_FILE, row.names = FALSE, quote = FALSE)

genes <- data.frame(truth,
                    edger_FDR   = signif(fdrs$edgeR, 4),
                    edger_call  = calls$edgeR,
                    deseq2_FDR  = signif(fdrs$DESeq2, 4),
                    deseq2_call = calls$DESeq2)
say("Saving per-gene calls to: %s", GENES_FILE)
write.csv(genes, GENES_FILE, row.names = FALSE, quote = FALSE)