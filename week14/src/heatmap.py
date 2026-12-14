#!/usr/bin/env python3
"""
Clustered heatmap from an RNA-seq count matrix and a design table.

What it does:
  1. Loads the design table (sample, group, color columns) and the count matrix.
  2. Keeps only the count columns named in the design, in design order.
  3. Removes genes with low counts (fewer than MIN_COUNT reads in at least
     MIN_SAMPLES samples).
  4. Normalizes to counts per million (CPM) and log2-transforms: log2(CPM + PSEUDO).
  5. Keeps the TOP_N most variable genes and converts each gene to a z-score
     across samples (row scaling).
  6. Clusters genes and samples (hierarchical clustering) and draws a heatmap
     with a group color bar on top. Saves a PDF.

Progress messages go to stderr; nothing is written to stdout.
"""

import sys

# Input design table (needs: sample, group, color columns)
DESIGN_FILE = "design.csv"

# Input gene counts (first column gene id, then optional 'name', then one column per sample)
COUNT_FILE = "gene_counts.csv"

# Output heatmap (PDF)
HEATMAP_PLOT = "results/heatmap.pdf"

# Output table of the z-scores shown in the heatmap, in plotted order
HEATMAP_TABLE = "results/heatmap.csv"

# Minimum read count a gene must reach in a sample to count as expressed
MIN_COUNT = 10

# Minimum number of samples in which a gene must reach MIN_COUNT
MIN_SAMPLES = 3

# Number of most variable genes shown in the heatmap
TOP_N = 50

# Pseudocount added before the log2 transform
PSEUDO = 1

# Clip z-scores to +/- this value so a few genes do not dominate the colors
ZMAX = 2.5

# Clustering linkage method (average, complete, ward, ...)
LINKAGE = "average"

# Distance metric used for clustering (correlation, euclidean, ...)
METRIC = "correlation"

# Cluster the samples (columns) too? If False, design order is kept
CLUSTER_SAMPLES = True

# Colormap: low values blue, high values red
CMAP = "RdBu_r"

# Plot width and height in inches
WIDTH, HEIGHT = 6, 10

# --- all definitions above the line, all code below the line ---

import argparse
import os

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns


def log(msg=""):
    print(f"# {msg}", file=sys.stderr)


# Command-line options override the file paths defined at the top.
parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
parser.add_argument("--design", default=DESIGN_FILE, help="design table (CSV)")
parser.add_argument("--counts", default=COUNT_FILE, help="count matrix (CSV)")
parser.add_argument("--plot", default=HEATMAP_PLOT, help="output plot (PDF)")
parser.add_argument("--table", default=HEATMAP_TABLE, help="output table (CSV)")
args = parser.parse_args()
DESIGN_FILE, COUNT_FILE, HEATMAP_PLOT, HEATMAP_TABLE = args.design, args.counts, args.plot, args.table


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
raw = pd.read_csv(COUNT_FILE, index_col=0)
missing = [s for s in samples if s not in raw.columns]
if missing:
    sys.exit(f"# ERROR: samples missing from the count file: {', '.join(missing)}")
names = raw["name"] if "name" in raw.columns else pd.Series(raw.index, index=raw.index)
counts = raw[samples]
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

# Z-score each gene across samples.
log(f"Scaling: z-score per gene, clipped to +/-{ZMAX}")
z = top.sub(top.mean(axis=1), axis=0).div(top.std(axis=1), axis=0)
z = z.clip(-ZMAX, ZMAX)

# Row labels: gene name, plus the id when the name is just the locus tag or is repeated.
labels = []
dup = names.loc[z.index].duplicated(keep=False)
for gid in z.index:
    nm = names.loc[gid]
    labels.append(gid if nm == gid else (f"{nm} ({gid})" if dup.loc[gid] else nm))
z.index = labels

# Cluster and draw.
log(f"Method: hierarchical clustering, {LINKAGE} linkage, {METRIC} distance")
col_colors = pd.Series(design["color"].values, index=samples, name="group")
grid = sns.clustermap(
    z,
    method=LINKAGE,
    metric=METRIC,
    col_cluster=CLUSTER_SAMPLES,
    cmap=CMAP,
    vmin=-ZMAX,
    vmax=ZMAX,
    col_colors=col_colors,
    figsize=(WIDTH, HEIGHT),
    yticklabels=True,
    xticklabels=True,
    dendrogram_ratio=(0.15, 0.08),
    cbar_kws={"label": "z-score"},
)
grid.ax_heatmap.set_xlabel("")
grid.ax_heatmap.set_ylabel("")
grid.ax_heatmap.tick_params(axis="y", labelsize=6)
grid.ax_heatmap.tick_params(axis="x", labelsize=8, rotation=0)

# Legend for the group color bar.
handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in design.drop_duplicates("group")["color"]]
grid.ax_col_dendrogram.legend(handles, design["group"].unique(), title="Group",
                              loc="center left", bbox_to_anchor=(1.02, 0.5),
                              frameon=False, fontsize=8, title_fontsize=8)
grid.figure.suptitle(f"Top {n_top} most variable genes", y=1.0)

# Save the values in plotted order.
os.makedirs(os.path.dirname(HEATMAP_TABLE) or ".", exist_ok=True)
rows = grid.dendrogram_row.reordered_ind
cols = grid.dendrogram_col.reordered_ind if CLUSTER_SAMPLES else range(len(samples))
z.iloc[rows, list(cols)].round(3).to_csv(HEATMAP_TABLE, index_label="gene")
log(f"Saving heatmap values to: {HEATMAP_TABLE}")

os.makedirs(os.path.dirname(HEATMAP_PLOT) or ".", exist_ok=True)
grid.savefig(HEATMAP_PLOT)
log(f"Saving heatmap to: {HEATMAP_PLOT}")
