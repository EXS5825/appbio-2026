#!/usr/bin/env python3
"""
PCA plot from an RNA-seq count matrix and a design table.

What it does:
  1. Loads the design table (sample, group, color columns) and the count matrix.
  2. Keeps only the count columns named in the design, in design order.
  3. Removes genes with low counts (fewer than MIN_COUNT reads in at least
     MIN_SAMPLES samples).
  4. Normalizes to counts per million (CPM) and log2-transforms: log2(CPM + PSEUDO).
  5. Keeps the TOP_N most variable genes, centers them, and runs PCA.
  6. Plots PC1 vs PC2, colored by the design's color column, and saves a PDF.

Progress messages go to stderr; nothing is written to stdout.
"""

import sys

# Input design table (needs: sample, group, color columns)
DESIGN_FILE = "design.csv"

# Input gene counts (first column gene id, then optional 'name', then one column per sample)
COUNT_FILE = "gene_counts.csv"

# Output PCA plot (PDF)
PCA_PLOT = "results/pca.pdf"

# Output table of PCA coordinates per sample
PCA_TABLE = "results/pca.csv"

# Minimum read count a gene must reach in a sample to count as expressed
MIN_COUNT = 10

# Minimum number of samples in which a gene must reach MIN_COUNT
MIN_SAMPLES = 3

# Number of most variable genes used for the PCA
TOP_N = 500

# Pseudocount added before the log2 transform
PSEUDO = 1

# Plot width and height in inches
WIDTH, HEIGHT = 6, 5

# Size of the sample points
POINT_SIZE = 90

# --- all definitions above the line, all code below the line ---

import argparse
import os

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def log(msg=""):
    print(f"# {msg}", file=sys.stderr)


# Command-line options override the file paths defined at the top.
parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
parser.add_argument("--design", default=DESIGN_FILE, help="design table (CSV)")
parser.add_argument("--counts", default=COUNT_FILE, help="count matrix (CSV)")
parser.add_argument("--plot", default=PCA_PLOT, help="output plot (PDF)")
parser.add_argument("--table", default=PCA_TABLE, help="output table (CSV)")
args = parser.parse_args()
DESIGN_FILE, COUNT_FILE, PCA_PLOT, PCA_TABLE = args.design, args.counts, args.plot, args.table


# Load the design.
log(f"Loading design from: {DESIGN_FILE}")
design = pd.read_csv(DESIGN_FILE)
for col in ("sample", "group", "color"):
    if col not in design.columns:
        sys.exit(f"# ERROR: design file is missing the '{col}' column")
samples = design["sample"].tolist()
log(f"Samples: {len(samples)} in {design['group'].nunique()} groups "
    f"({', '.join(design['group'].unique())})")

# Load the counts.
log(f"Loading gene counts from: {COUNT_FILE}")
counts = pd.read_csv(COUNT_FILE, index_col=0)
missing = [s for s in samples if s not in counts.columns]
if missing:
    sys.exit(f"# ERROR: samples missing from the count file: {', '.join(missing)}")
counts = counts[samples]
log(f"Genes in count file: {len(counts):,}")

# Filter low-count genes.
log(f"Filter: at least {MIN_COUNT} reads in at least {MIN_SAMPLES} samples")
keep = (counts >= MIN_COUNT).sum(axis=1) >= MIN_SAMPLES
before = len(counts)
counts = counts[keep]
log(f"Genes after filtering: {len(counts):,} (removed {before - len(counts):,})")

# Normalize: log2 counts per million.
log(f"Normalization: log2(CPM + {PSEUDO})")
cpm = counts / counts.sum(axis=0) * 1e6
logcpm = np.log2(cpm + PSEUDO)

# Keep the most variable genes.
n_top = min(TOP_N, len(logcpm))
top = logcpm.loc[logcpm.var(axis=1).sort_values(ascending=False).index[:n_top]]
log(f"Using the {n_top:,} most variable genes")

# PCA by singular value decomposition of the centered matrix (samples as rows).
log("Method: PCA (SVD on gene-centered log2 CPM)")
mat = top.T.values
mat = mat - mat.mean(axis=0)
u, s, _ = np.linalg.svd(mat, full_matrices=False)
pcs = u * s
var_pct = s ** 2 / np.sum(s ** 2) * 100
for i, v in enumerate(var_pct[:min(4, len(var_pct))], start=1):
    log(f"PC{i} explains {v:.1f}% of the variance")

# Save the coordinates.
os.makedirs(os.path.dirname(PCA_TABLE) or ".", exist_ok=True)
coords = pd.DataFrame(pcs[:, :2], columns=["PC1", "PC2"], index=samples)
coords.insert(0, "group", design["group"].values)
coords.round(4).to_csv(PCA_TABLE, index_label="sample")
log(f"Saving PCA coordinates to: {PCA_TABLE}")

# Plot.
fig, ax = plt.subplots(figsize=(WIDTH, HEIGHT))
for group, sub in design.groupby("group", sort=False):
    idx = sub.index
    ax.scatter(pcs[idx, 0], pcs[idx, 1], s=POINT_SIZE, color=sub["color"].iloc[0],
               label=group, edgecolor="white", linewidth=0.8, zorder=3)
for i, name in enumerate(samples):
    ax.annotate(name, (pcs[i, 0], pcs[i, 1]), xytext=(6, 4),
                textcoords="offset points", fontsize=8, color="#444444")
ax.set_xlabel(f"PC1 ({var_pct[0]:.1f}%)")
ax.set_ylabel(f"PC2 ({var_pct[1]:.1f}%)")
ax.set_title(f"PCA of {n_top} most variable genes")
ax.axhline(0, color="#dddddd", linewidth=0.8, zorder=1)
ax.axvline(0, color="#dddddd", linewidth=0.8, zorder=1)
ax.legend(title="Group", frameon=False)
ax.spines[["top", "right"]].set_visible(False)
ax.margins(0.2)
fig.tight_layout()

os.makedirs(os.path.dirname(PCA_PLOT) or ".", exist_ok=True)
fig.savefig(PCA_PLOT)
log(f"Saving PCA plot to: {PCA_PLOT}")
