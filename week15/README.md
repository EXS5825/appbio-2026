1. Inspect and run forfun.py: 
```
cat forfun.py
python forfun.py
# Or if that doesn't work
python3 forfun.py

```

# Homework Assignment 15: Perform a functional enrichment analysis
* Using the instructions from the Biostar Handbook, ran a differential expression analysis using the count matrix from the human airway cells. 
* Worked with Claude (including my customized coding rules) to write code to perform a functional enrichment analysis and plot the enrichment results. 

Code to run the analysis: 
* `deseq2.py`            # DE results for every tested gene
* `enrichment.py`        # enriched GO, KEGG and Reactome terms for the up- and down-regulated genes
* `Makefile`             # automates the analysis

Inputs: 
* `design.csv`           # design file
* `count-matrix.csv`     # raw read counts: one row per gene, one column per sample

Outputs:
* `deseq2.csv`, `enrichment.csv`   # tables for differential expression and enrichment
* `volcano.pdf`          # differential expression volcano plot
* `enrichment.pdf`       # enrichment plot


## Running the code
The code prints what is happening as it runs. Output of running the `Makefile`: 
```
pixi run python src/deseq2.py
# Loading count matrix from: csv/count-matrix.csv
# Count matrix: 78733 genes x 9 columns
# Loading design from: csv/design.csv
# Matching samples on design column: sample
# Samples used: 8
#   group = Ctrl: 4 samples
#   group = Dex: 4 samples
# Filtering genes with fewer than 10 total reads
# Genes before: 78733, after: 18985, removed: 59748
# Method: PyDESeq2, design ~ celltype + group
# Contrast: Dex vs Ctrl
/Users/exs5825/Desktop/BMMB_852/week15/appbio-2026/week15/.pixi/envs/default/lib/python3.13/site-packages/pydeseq2/dds.py:488: UserWarning: As the residual degrees of freedom is less than 3, the distribution of log dispersions is especially asymmetric and likely to be poorly estimated by the MAD.
  self.fit_dispersion_prior()
# Significant genes (FDR < 0.05, |log2FC| >= 1.0): 665 (3.5%)
#   Up in Dex: 391
#   Down in Dex: 274
# Saving results to: csv/deseq2.csv
# Saving significant genes to: csv/deseq2_significant.csv
# Saving volcano plot to: pdf/volcano.pdf
pixi run python src/enrichment.py
# Loading DESeq2 results from: csv/deseq2.csv
# Tested genes (background): 15672
# DE genes (FDR < 0.05, |log2FC| >= 1.0): 665
#   Up: 391
#   Down: 274
# Method: g:Profiler g:GOSt, organism hsapiens
# Sources: GO:BP, GO:MF, GO:CC, KEGG, REAC
# Correction: g_SCS, term threshold: 0.05, custom background
# Sending query to: https://biit.cs.ut.ee/gprofiler/api/gost/profile/
# g:Profiler data version: e114_eg62_p19_9dc92ac8
# Enriched terms: 179, after removing terms larger than 1000 genes: 109
#   up: 36 terms
#     GO:BP  7.49e-07  cell adhesion
#     GO:BP  5.80e-05  locomotion
#     KEGG   1.03e-04  Cytoskeleton in muscle cells
#     GO:BP  3.02e-04  regulation of cell adhesion
#     GO:BP  3.13e-04  regulation of cell migration
#   down: 73 terms
#     GO:BP  4.83e-10  regulation of multicellular organismal development
#     GO:BP  1.17e-09  positive regulation of developmental process
#     GO:BP  4.39e-07  generation of neurons
#     GO:BP  2.18e-06  neuron differentiation
#     GO:BP  1.49e-05  plasma membrane bounded cell projection morphogenesis
# Saving enrichment table to: csv/enrichment.csv
# Saving enrichment plot to: pdf/enrichment.pdf
```

## Plots
Volcano plot: 
<img width="1524" height="1264" alt="image" src="https://github.com/user-attachments/assets/54073ecf-b649-4860-a661-7024ff80151a" />

There is a relatively even distribution of p-values on the up- and down-regulation sides. 
* 391 genes shown as significantly upregulated
* 274 genes shown as significantly downregulated

Enrichment plot: 
<img width="1422" height="1744" alt="image" src="https://github.com/user-attachments/assets/a15ccae1-8c9c-4f56-9e9d-d9cf2d53bb42" />


## Reproducibility
(bioinfo environment activated)
```
# 1. Clone only the week15 folder from the course repo
git clone --filter=blob:none --no-checkout https://github.com/EXS5825/appbio-2026  # Clone without downloading files
cd appbio-2026                                                                      # cd into the cloned repo
git sparse-checkout set --cone week15                                               # Turn on cone mode & choose week15
git checkout main                                                                   # Check out the branch (downloads only week15 + root files)
cd week15                                                                           # cd into the week15 folder 

# 2. Add packages
pixi add --manifest-path ~/edu/bioinfo/pixi.toml --pypi "pydeseq2>=0.7,<0.8"
pixi add --pypi genescape       # optional

# 3. Inspect the Makefile
make -h                         # shows full list of commands
make -n                         # dry-run

# 4. Run the full workflow
make all 

# 5. View the plots
open pdf/volcano.pdf 
open pdf/enrichment.pdf

# 6. Clean up
make clean
```
