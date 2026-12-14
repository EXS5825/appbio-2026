# Week 14: PCA plot and heatmap for RNA-seq study
#
# Quick start (you already have csv/design.csv and csv/gene_counts.csv):
#   make plots
#
# Full run from the raw data (download reads + genome, align, count, plot):
#   make all
#
# Change any setting in the definitions below, or on the command line:
#   make plots PDF_DIR=figures
#   make all N=1000000
#
# Tools needed for the full run: sra-tools (fasterq-dump), ncbi datasets,
# bowtie2, samtools, subread (featureCounts), python3 with pandas, numpy,
# matplotlib, seaborn, scipy.
#

# Folder for tables (design, counts and result tables).
CSV_DIR = csv

# Folder for plots.
PDF_DIR = pdf

# Design table.
DESIGN = $(CSV_DIR)/design.csv

# Count matrix (the plotting scripts read this file).
COUNTS = $(CSV_DIR)/count-matrix.csv

# Reference genome: S. aureus USA300_FPR3757 (RefSeq, SAUSA300_RS locus tags).
ACC = GCF_000013465.1

# Number of reads to download per sample (empty = all reads).
N =

# Threads for alignment and counting.
NCPU = 4

# Folders.
REF_DIR = refs
READ_DIR = reads
BAM_DIR = bam

# Reference files.
REF = $(REF_DIR)/genome.fa
GFF = $(REF_DIR)/genome.gff
IDX = $(REF_DIR)/idx/genome

# Plotting scripts.
PCA_SCRIPT = src/pca.py
HEAT_SCRIPT = src/heatmap.py

# PCA plot and table of PCA coordinates.
PCA_PLOT = $(PDF_DIR)/pca.pdf
PCA_TABLE = $(CSV_DIR)/pca.csv

# Heatmap and table of the plotted z-scores.
HEAT_PLOT = $(PDF_DIR)/heatmap.pdf
HEAT_TABLE = $(CSV_DIR)/heatmap.csv

# --- all definitions above the line, all code below the line ---

# Sample accessions, read from the design (first column, skipping the header).
SRRS = $(shell tail -n +2 $(DESIGN) 2>/dev/null | cut -d, -f1)

# fastq-dump option for the number of reads.
ifneq ($(N),)
  NOPT = -X $(N)
endif

.PHONY: help all genome index reads align counts plots pca heatmap clean clean-all
.DELETE_ON_ERROR:

help:
	@echo "#"
	@echo "# make genome   - download the $(ACC) genome and annotation"
	@echo "# make reads    - download reads for every SRR in $(DESIGN)"
	@echo "# make align    - align reads with bowtie2"
	@echo "# make counts   - count reads per gene into $(COUNTS)"
	@echo "# make plots    - draw $(PCA_PLOT) and $(HEAT_PLOT)"
	@echo "# make all      - every step above, in order"
	@echo "# make clean    - delete the plots and their tables"
	@echo "# make clean-all - also delete genome, reads and alignments"
	@echo "#"

all: genome index reads align counts plots

# --- Design ------------------------------------------------------------------

# The design is an input you provide; stop with a clear message if it is missing.
$(DESIGN):
	$(error Design file not found: $(DESIGN). Put it there or run with DESIGN=path/to/design.csv)

# --- Reference ---------------------------------------------------------------

genome: $(REF) $(GFF)

$(REF) $(GFF) &:
	@echo "# Downloading genome and annotation for: $(ACC)"
	mkdir -p $(REF_DIR)
	datasets download genome accession $(ACC) --include genome,gff3 --filename $(REF_DIR)/ncbi.zip
	unzip -o -q $(REF_DIR)/ncbi.zip -d $(REF_DIR)/ncbi
	cat $(REF_DIR)/ncbi/ncbi_dataset/data/$(ACC)/*.fna > $(REF)
	cp $(REF_DIR)/ncbi/ncbi_dataset/data/$(ACC)/genomic.gff $(GFF)
	@echo "# Genome: $(REF)"
	@echo "# Annotation: $(GFF)"

index: $(IDX).1.bt2

$(IDX).1.bt2: $(REF)
	@echo "# Building bowtie2 index: $(IDX)"
	mkdir -p $(dir $(IDX))
	bowtie2-build -q $(REF) $(IDX)

# --- Reads -------------------------------------------------------------------

READS = $(foreach s,$(SRRS),$(READ_DIR)/$(s).fastq)

reads: $(DESIGN)
	@$(MAKE) --no-print-directory $(READS)

$(READ_DIR)/%.fastq:
	@echo "# Downloading reads for: $* $(if $(N),(first $(N) reads),(all reads))"
	mkdir -p $(READ_DIR)
ifeq ($(N),)
	fasterq-dump $* --concatenate-reads --skip-technical -O $(READ_DIR) -o $*.fastq
else
	fastq-dump $* $(NOPT) --skip-technical -O $(READ_DIR)
endif

# --- Alignment ---------------------------------------------------------------

BAMS = $(foreach s,$(SRRS),$(BAM_DIR)/$(s).bam)

align: $(DESIGN)
	@$(MAKE) --no-print-directory $(BAMS)

$(BAM_DIR)/%.bam: $(READ_DIR)/%.fastq $(IDX).1.bt2
	@echo "# Aligning $* to: $(IDX)"
	mkdir -p $(BAM_DIR)
	bowtie2 -p $(NCPU) -x $(IDX) -U $< 2> $(BAM_DIR)/$*.log | samtools sort -@ $(NCPU) -o $@ -
	samtools index $@
	@echo "# Alignment rate for $*: $$(tail -1 $(BAM_DIR)/$*.log)"

# --- Counting ----------------------------------------------------------------

counts: $(DESIGN)
	@$(MAKE) --no-print-directory $(BAMS) $(GFF)
	@echo "# Counting reads per gene with featureCounts"
	featureCounts -T $(NCPU) -t gene -g locus_tag -F GFF -s 0 \
	  -a $(GFF) -o $(BAM_DIR)/counts.txt $(BAMS)
	@echo "# Writing count matrix to: $(COUNTS)"
	python3 -c "import pandas as pd; \
	d = pd.read_csv('$(DESIGN)'); \
	c = pd.read_csv('$(BAM_DIR)/counts.txt', sep='\t', comment='#', index_col=0); \
	c = c.iloc[:, 5:]; \
	c.columns = [x.split('/')[-1].replace('.bam', '') for x in c.columns]; \
	c = c[d['srr']]; c.columns = d['sample']; \
	g = pd.read_csv('$(GFF)', sep='\t', comment='#', header=None); \
	g = g[g[2] == 'gene'][8]; \
	tag = g.str.extract(r'locus_tag=([^;]+)')[0]; \
	nm = g.str.extract(r'Name=([^;]+)')[0].fillna(tag); \
	names = pd.Series(nm.values, index=tag.values); \
	names = names[~names.index.duplicated()]; \
	c.insert(0, 'name', names.reindex(c.index).fillna(pd.Series(c.index, index=c.index))); \
	c.to_csv('$(COUNTS)', index_label='id')"

# --- Plots -------------------------------------------------------------------

plots: pca heatmap

pca: $(PCA_PLOT)

heatmap: $(HEAT_PLOT)

$(PCA_PLOT): $(PCA_SCRIPT) $(DESIGN) $(COUNTS)
	python3 $(PCA_SCRIPT) --design $(DESIGN) --counts $(COUNTS) \
	  --plot $(PCA_PLOT) --table $(PCA_TABLE)

$(HEAT_PLOT): $(HEAT_SCRIPT) $(DESIGN) $(COUNTS)
	python3 $(HEAT_SCRIPT) --design $(DESIGN) --counts $(COUNTS) \
	  --plot $(HEAT_PLOT) --table $(HEAT_TABLE)

# --- Cleanup -----------------------------------------------------------------

clean:
	rm -f $(PCA_PLOT) $(PCA_TABLE) $(HEAT_PLOT) $(HEAT_TABLE)

clean-all: clean
	rm -rf $(REF_DIR) $(READ_DIR) $(BAM_DIR)
