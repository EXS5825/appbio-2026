#!/usr/bin/env python3
"""
Differential expression analysis of the airway data with PyDESeq2.

Reads a count matrix (genes x samples) and a design file, drops genes with
low counts, fits a DESeq2 model that accounts for the cell line (paired
design: ~ celltype + group), and tests treated vs. control. Writes the full
results table, a list of significant genes, and a volcano plot.

The count matrix columns can be either the design's sample names or its SRR
run IDs; the script works out which one matches.
"""

import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

# Input count matrix (first column = gene ID, one column per sample)
COUNT_FILE = "csv/count-matrix.csv"

# Column in the count matrix with gene symbols (set to None if there isn't one)
GENE_COL = "name"

# Input design file
DESIGN_FILE = "csv/design.csv"

# Column in the design file with the condition being tested
GROUP_COL = "group"

# Column in the design file with the pairing/batch factor (set to None to ignore)
BATCH_COL = "celltype"

# Reference (control) level of the condition
REF_LEVEL = "Ctrl"

# Test (treatment) level of the condition
TEST_LEVEL = "Dex"

# Keep genes with at least this many reads in total across all samples
MIN_TOTAL_COUNT = 10

# Adjusted p-value (FDR) threshold for calling a gene significant
FDR = 0.05

# Minimum absolute log2 fold change for calling a gene significant
MIN_LFC = 1.0

# Number of CPU cores to use
N_CPUS = 2

# Output: full results table
RESULT_FILE = "csv/deseq2.csv"

# Output: significant genes only
SIG_FILE = "csv/deseq2_significant.csv"

# Output: volcano plot
VOLCANO_PLOT = "pdf/volcano.pdf"

# --- all definitions above the line, all code below the line ---


def msg(text):
    print(f"# {text}", file=sys.stderr)


import os  # noqa: E402

for path in [RESULT_FILE, SIG_FILE, VOLCANO_PLOT]:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)


from pydeseq2.dds import DeseqDataSet  # noqa: E402
from pydeseq2.default_inference import DefaultInference  # noqa: E402
from pydeseq2.ds import DeseqStats  # noqa: E402

msg(f"Loading count matrix from: {COUNT_FILE}")
counts = pd.read_csv(COUNT_FILE, index_col=0)
symbols = counts[GENE_COL] if GENE_COL and GENE_COL in counts.columns else None
msg(f"Count matrix: {counts.shape[0]} genes x {counts.shape[1]} columns")

msg(f"Loading design from: {DESIGN_FILE}")
design = pd.read_csv(DESIGN_FILE)

# Find the design column whose values match the count matrix column names.
id_col = None
for col in design.columns:
    if set(design[col].astype(str)) <= set(counts.columns):
        id_col = col
        break
if id_col is None:
    sys.exit("# ERROR: no design column matches the count matrix column names")
msg(f"Matching samples on design column: {id_col}")

design = design.set_index(id_col)
counts = counts[design.index]
msg(f"Samples used: {len(design)}")
for level, n in design[GROUP_COL].value_counts().items():
    msg(f"  {GROUP_COL} = {level}: {n} samples")

# Filter low-count genes.
before = counts.shape[0]
counts = counts[counts.sum(axis=1) >= MIN_TOTAL_COUNT]
after = counts.shape[0]
msg(f"Filtering genes with fewer than {MIN_TOTAL_COUNT} total reads")
msg(f"Genes before: {before}, after: {after}, removed: {before - after}")

# Fit the model.
formula = f"~ {BATCH_COL} + {GROUP_COL}" if BATCH_COL else f"~ {GROUP_COL}"
msg(f"Method: PyDESeq2, design {formula}")
msg(f"Contrast: {TEST_LEVEL} vs {REF_LEVEL}")

metadata = design.copy()
metadata[GROUP_COL] = pd.Categorical(
    metadata[GROUP_COL], categories=[REF_LEVEL, TEST_LEVEL]
)

inference = DefaultInference(n_cpus=N_CPUS)
dds = DeseqDataSet(
    counts=counts.T,
    metadata=metadata,
    design=formula,
    refit_cooks=True,
    inference=inference,
    quiet=True,
)
dds.deseq2()

stats = DeseqStats(
    dds, contrast=[GROUP_COL, TEST_LEVEL, REF_LEVEL], inference=inference, quiet=True
)
stats.summary()

res = stats.results_df.copy()
res.index.name = "id"
res = res.sort_values("padj")
if symbols is not None:
    res.insert(0, "gene", symbols.reindex(res.index))

# Add normalized mean counts per group, handy for checking results.
norm = pd.DataFrame(dds.layers["normed_counts"], index=dds.obs_names, columns=dds.var_names)
for level in [REF_LEVEL, TEST_LEVEL]:
    ids = metadata.index[metadata[GROUP_COL] == level]
    res[f"mean_{level}"] = norm.loc[ids].mean(axis=0).reindex(res.index).round(1)

sig = res[(res["padj"] < FDR) & (res["log2FoldChange"].abs() >= MIN_LFC)]
n_up = int((sig["log2FoldChange"] > 0).sum())
n_down = int((sig["log2FoldChange"] < 0).sum())
pct = 100 * len(sig) / len(res)
msg(f"Significant genes (FDR < {FDR}, |log2FC| >= {MIN_LFC}): {len(sig)} ({pct:.1f}%)")
msg(f"  Up in {TEST_LEVEL}: {n_up}")
msg(f"  Down in {TEST_LEVEL}: {n_down}")

msg(f"Saving results to: {RESULT_FILE}")
res.to_csv(RESULT_FILE)
msg(f"Saving significant genes to: {SIG_FILE}")
sig.to_csv(SIG_FILE)

# Volcano plot.
plot = res.dropna(subset=["padj"])
y = -np.log10(plot["padj"].clip(lower=1e-300))
up = (plot["padj"] < FDR) & (plot["log2FoldChange"] >= MIN_LFC)
down = (plot["padj"] < FDR) & (plot["log2FoldChange"] <= -MIN_LFC)
rest = ~(up | down)

fig, ax = plt.subplots(figsize=(6, 5))
ax.scatter(plot.loc[rest, "log2FoldChange"], y[rest], s=4, c="#bbbbbb", lw=0, label="Not significant")
ax.scatter(plot.loc[up, "log2FoldChange"], y[up], s=6, c="#c0392b", lw=0, label=f"Up ({n_up})")
ax.scatter(plot.loc[down, "log2FoldChange"], y[down], s=6, c="#2471a3", lw=0, label=f"Down ({n_down})")
ax.axhline(-np.log10(FDR), ls="--", lw=0.8, c="black")
ax.axvline(MIN_LFC, ls="--", lw=0.8, c="black")
ax.axvline(-MIN_LFC, ls="--", lw=0.8, c="black")
ax.set_xlabel(f"log2 fold change ({TEST_LEVEL} / {REF_LEVEL})")
ax.set_ylabel("-log10 adjusted p-value")
ax.set_title("Airway smooth muscle cells: dexamethasone vs control")
ax.legend(frameon=False, fontsize=8)
fig.tight_layout()
msg(f"Saving volcano plot to: {VOLCANO_PLOT}")
fig.savefig(VOLCANO_PLOT)
