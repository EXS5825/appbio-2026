#!/usr/bin/env python3
"""
Functional enrichment of differentially expressed genes with g:Profiler.

Reads the DESeq2 results table, splits the significant genes into up- and
down-regulated lists, and sends both to the g:Profiler g:GOSt web service
(https://biit.cs.ut.ee/gprofiler) as one multi-query. All genes that were
tested for differential expression are used as the background (statistical
domain), which avoids bias toward genes that are simply expressed in these
cells. Writes the significant terms to a CSV file and plots the top terms
for each direction as a dot plot.

Needs an internet connection to reach g:Profiler.
"""

import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import requests  # noqa: E402

# Input DESeq2 results (all tested genes, with padj and log2FoldChange)
RESULT_FILE = "csv/deseq2.csv"

# Adjusted p-value threshold for selecting DE genes (match deseq2.py)
FDR = 0.05

# Minimum absolute log2 fold change for selecting DE genes (match deseq2.py)
MIN_LFC = 1.0

# Organism code used by g:Profiler
ORGANISM = "hsapiens"

# Annotation sources to test (GO:BP, GO:MF, GO:CC, KEGG, REAC, WP, TF, MIRNA, HP...)
SOURCES = ["GO:BP", "GO:MF", "GO:CC", "KEGG", "REAC"]

# Multiple-testing correction used by g:Profiler (g_SCS, fdr or bonferroni)
CORRECTION = "g_SCS"

# Significance threshold for enriched terms
TERM_PVAL = 0.05

# Ignore terms with more genes than this (very broad terms tell you little)
MAX_TERM_SIZE = 1000

# Number of top terms per direction to show in the plot
TOP_N = 12

# g:Profiler API endpoint
GPROFILER_URL = "https://biit.cs.ut.ee/gprofiler/api/gost/profile/"

# Output: table of enriched terms
ENRICH_FILE = "csv/enrichment.csv"

# Output: enrichment dot plot
ENRICH_PLOT = "pdf/enrichment.pdf"

# --- all definitions above the line, all code below the line ---


def msg(text):
    print(f"# {text}", file=sys.stderr)


import os  # noqa: E402

for path in [ENRICH_FILE, ENRICH_PLOT]:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)


msg(f"Loading DESeq2 results from: {RESULT_FILE}")
res = pd.read_csv(RESULT_FILE, index_col=0)
res = res.dropna(subset=["padj"])
res.index = [g.split(".")[0] for g in res.index]  # drop Ensembl version suffix
background = list(res.index)
symbol = res["gene"].to_dict() if "gene" in res.columns else {}
msg(f"Tested genes (background): {len(background)}")

sig = res[(res["padj"] < FDR) & (res["log2FoldChange"].abs() >= MIN_LFC)]
up = list(sig.index[sig["log2FoldChange"] > 0])
down = list(sig.index[sig["log2FoldChange"] < 0])
msg(f"DE genes (FDR < {FDR}, |log2FC| >= {MIN_LFC}): {len(sig)}")
msg(f"  Up: {len(up)}")
msg(f"  Down: {len(down)}")

msg(f"Method: g:Profiler g:GOSt, organism {ORGANISM}")
msg(f"Sources: {', '.join(SOURCES)}")
msg(f"Correction: {CORRECTION}, term threshold: {TERM_PVAL}, custom background")
msg(f"Sending query to: {GPROFILER_URL}")

payload = {
    "organism": ORGANISM,
    "query": {"up": up, "down": down},
    "sources": SOURCES,
    "user_threshold": TERM_PVAL,
    "significance_threshold_method": CORRECTION,
    "domain_scope": "custom",
    "background": background,
    "no_evidences": False,
    "all_results": False,
}
try:
    resp = requests.post(GPROFILER_URL, json=payload, timeout=300)
    resp.raise_for_status()
except requests.RequestException as exc:
    sys.exit(f"# ERROR: g:Profiler request failed: {exc}")

data = resp.json()
version = data.get("meta", {}).get("version", "unknown")
msg(f"g:Profiler data version: {version}")

terms = pd.DataFrame(data.get("result", []))
if terms.empty:
    msg("No enriched terms found")
    terms = pd.DataFrame(columns=["direction", "source", "native", "name", "p_value"])
else:
    # Map intersecting gene IDs back to the genes of each query.
    ids = data.get("meta", {}).get("genes_metadata", {}).get("query", {})

    def hits(row):
        q = ids.get(row["query"], {}).get("ensgs", [])
        hit = [g for g, ev in zip(q, row.get("intersections", [])) if ev]
        return ";".join(str(symbol.get(g, g)) for g in hit)

    if "intersections" in terms:
        terms["genes"] = terms.apply(hits, axis=1)
    terms = terms.rename(columns={"query": "direction"})
    total = len(terms)
    terms = terms[terms["term_size"] <= MAX_TERM_SIZE]
    msg(f"Enriched terms: {total}, after removing terms larger than {MAX_TERM_SIZE} genes: {len(terms)}")
    for d in ["up", "down"]:
        sub = terms[terms["direction"] == d]
        msg(f"  {d}: {len(sub)} terms")
        for _, r in sub.sort_values("p_value").head(5).iterrows():
            msg(f"    {r['source']:6} {r['p_value']:.2e}  {r['name']}")

    keep = ["direction", "source", "native", "name", "p_value", "term_size",
            "query_size", "intersection_size", "precision", "recall", "genes"]
    terms = terms[[c for c in keep if c in terms.columns]].sort_values(["direction", "p_value"])

msg(f"Saving enrichment table to: {ENRICH_FILE}")
terms.to_csv(ENRICH_FILE, index=False)

# Dot plot: top terms per direction.
panels = [d for d in ["up", "down"] if (terms["direction"] == d).any()]
if not panels:
    msg("Nothing to plot")
    sys.exit(0)

fig, axes = plt.subplots(len(panels), 1, figsize=(8, 0.35 * TOP_N * len(panels) + 1.5), squeeze=False)
cmaps = {"up": "Reds", "down": "Blues"}
for ax, d in zip(axes[:, 0], panels):
    top = terms[terms["direction"] == d].nsmallest(TOP_N, "p_value").iloc[::-1]
    ratio = top["intersection_size"] / top["query_size"]
    label = top["name"].str.slice(0, 55) + " (" + top["source"] + ")"
    x = -np.log10(top["p_value"])
    sc = ax.scatter(x, range(len(top)), s=top["intersection_size"] * 6,
                    c=ratio, cmap=cmaps[d], edgecolors="black", linewidths=0.4)
    ax.set_yticks(range(len(top)))
    ax.set_yticklabels(label, fontsize=8)
    ax.set_xlabel("-log10 adjusted p-value")
    ax.set_title(f"{'Up' if d == 'up' else 'Down'}-regulated genes with dexamethasone", fontsize=10)
    ax.set_xlim(left=0, right=x.max() * 1.15)
    cb = fig.colorbar(sc, ax=ax, pad=0.01)
    cb.set_label("Gene ratio", fontsize=8)
    for n in sorted({top["intersection_size"].min(), top["intersection_size"].max()}):
        ax.scatter([], [], s=n * 6, c="white", edgecolors="black", linewidths=0.4, label=f"{n} genes")
    ax.legend(frameon=False, fontsize=7, loc="lower right")
fig.tight_layout()
msg(f"Saving enrichment plot to: {ENRICH_PLOT}")
fig.savefig(ENRICH_PLOT)
