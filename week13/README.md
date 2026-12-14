# Homework Assignment 13: RNA-Seq Count Simulations
Generated simulated RNA-Seq counts from the realistic dataset given in the Biostar Handbook, and ran a differential expression analysis on the simulated data. 

## Validating the results
Worked with Claude to write code that compares the known simulation ground truth with the differential expression results obtained from the simulated data (evaluate.r). Activate the project environment (week13), run the preexisting pipeline with edger and DESeq2, then run the comparison: 
```
pixi run evaluate
```

The output will show a results summary and a table:
```
# Method   Gene set       Genes    TP    FP     TN    FN   Sens   Prec  Obs.FDR
# edgeR    all            3423    49     1   3256   117  0.295  0.980  0.020
# edgeR    pass_filter    2842    49     1   2700    92  0.348  0.980  0.020
# DESeq2   all            3423    64    16   3241   102  0.386  0.800  0.200
# DESeq2   pass_filter    2842    64    16   2685    77  0.454  0.800  0.200
# 
# Comparing edgeR and DESeq2 calls
# Significant in both: 50
# Significant in edgeR only: 0
# Significant in DESeq2 only: 30
# True positives found by both: 49
# True positives found by edgeR only: 0
# True positives found by DESeq2 only: 15
# Changed genes missed by both: 102
# False positives shared by both: 1
```

Summary was saved to: evaluation_summary.csv
Per-gene calls were saved to: evaluation_genes.csv

## Analysis
How many genes edgeR classified into each of the following categories:

TP: True positives - genes that were changed and have an FDR < 0.05
FP: False positives - genes that were unchanged yet have FDR < 0.05
TN: True negatives - genes that were unchanged and have FDR >= 0.05
FN: False negatives - genes that were changed yet have FDR >= 0.05

#### Obtaining counts for edger:
```
pixi run R

truth  <- read.csv("simulated_counts.csv")
truth  <- truth[rowSums(truth[, c("A1","A2","A3","B1","B2","B3")]) > 0, ]  # genes with data
res    <- read.csv("edger.csv")
fdr    <- res$FDR[match(truth$id, res$id)]   # NA if edgeR filtered the gene out
sig    <- !is.na(fdr) & fdr < 0.05
change <- truth$status == "changed"
table(changed = change, significant = sig)
       significant
```
Output:
```
changed FALSE TRUE
  FALSE  3256    1
  TRUE    117   49
````

Obtaining TP/FP/TN/FN values:
```
TP <- sum(change & sig)
FP <- sum(!change & sig)
TN <- sum(!change & !sig)
FN <- sum(change & !sig)
c(TP = TP, FP = FP, TN = TN, FN = FN)
```
Output:
```
  TP   FP   TN   FN 
  49    1 3256  117

```

#### Same thing for DESeq2:
(in R):
```
res <- read.csv("deseq2.csv")
fdr <- res$FDR[match(truth$id, res$id)]
sig <- !is.na(fdr) & fdr < 0.05
c(TP = sum(change & sig), FP = sum(!change & sig),
  TN = sum(!change & !sig), FN = sum(change & !sig))
```

Comparison table: 
| metric | edgeR | DESeq2 |
|---|---:|---:|
|Significant calls | 50	| 80
| TP | 49 | 64 |
| FP | 1 | 16 |
| TN | 3256 | 3241 |
| FN | 117 | 102 |
| sensitivity (share of real changes found) | 0.295 | 0.386 |
| precision (share of calls that are real) | 0.98 | 0.8 |
| observed_FDR | 0.02 | 0.2 |

## Comparison summary
* edgeR is more cautious than DESeq2. Almost every gene it calls is a real change, but it finds less than a third of them. Also, its hits are a subset of DESeq2's. All 50 edgeR genes were also called by DESeq2. 
* DESeq2 adds 30 more changes, but only 15 more real changes. One in five of its calls is wrong, four times than what is supposed to be allowed from FDR < 0.05.
* Both methods miss most of the changes. 102 of the 166 changed genes were found by neither. Of those 166, 25 never had a chance, because their coverage was too low to pass the filter. The rest changed too little to show up with only 3 replicates against the background noise.
