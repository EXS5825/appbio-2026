import itertools

# Looks like ordinary sequence data...
secret = "AGAAGAAGCTAAACATTAAGTAGCTTCACGACCTTAAGATTTATTAGCATGAGT"

# Standard genetic code, built from the TCAG codon ordering
B = "TCAG"
AA = "FFLLSSSSYY**CC*WLLLLPPPPHHQQRRRRIIIMTTTTNNKKSSRRVVVVAAAADDEEGGGG"
codons = {"".join(c): a for c, a in zip(itertools.product(B, repeat=3), AA)}

# Reverse complement, then translate codon by codon
strand = secret[::-1].translate(str.maketrans("ACGT", "TGCA"))
protein = "".join(codons[strand[i:i+3]] for i in range(0, len(strand), 3))

print("🧬 " + protein.replace("*", " ") + "! 🧬")
