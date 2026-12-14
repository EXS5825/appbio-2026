#
# Airway RNA-seq: differential expression + functional enrichment.
#
# Outputs are sorted by file format: tables go to csv/, plots go to pdf/.
#
# Usage:
#   make install   # create the pixi environment (once)
#   make           # run the whole analysis (same as: make all)
#   make de        # differential expression only -> csv/deseq2*.csv, pdf/volcano.pdf
#   make enrich    # enrichment (runs de first if needed) -> csv/enrichment.csv, pdf/enrichment.pdf
#   make clean     # remove the outputs of this workflow (other files in csv/ and pdf/ are kept)
#

# Input design file
DESIGN = csv/design.csv

# Input count matrix
COUNTS = csv/count-matrix.csv

# Output folder for tables
CSV = csv

# Output folder for plots
PDF = pdf

# Command that runs the Python scripts inside the pixi environment
RUN = pixi run python

# --- all definitions above the line, all code below the line ---

SHELL := bash
.DELETE_ON_ERROR:
.PHONY: all install de enrich clean

all: de enrich

install:
	pixi install

# Differential expression (also writes deseq2_significant.csv and volcano.pdf).
$(CSV)/deseq2.csv: $(COUNTS) $(DESIGN) src/deseq2.py
	$(RUN) src/deseq2.py

de: $(CSV)/deseq2.csv

# Functional enrichment (needs internet access to g:Profiler; also writes enrichment.csv).
$(PDF)/enrichment.pdf: $(CSV)/deseq2.csv src/enrichment.py
	$(RUN) src/enrichment.py

enrich: $(PDF)/enrichment.pdf

clean:
	rm -f $(CSV)/deseq2.csv $(CSV)/deseq2_significant.csv $(CSV)/enrichment.csv
	rm -f $(PDF)/volcano.pdf $(PDF)/enrichment.pdf