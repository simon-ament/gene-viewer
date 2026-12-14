from pathlib import Path

import pytest

from gene_viewer.types import GeneLocation

FIXTURES = Path(__file__).parent / "fixtures"

# Genes contained in the fixture files (1-based, inclusive coordinates).
GENE_A = GeneLocation(id="geneA", seq_id="chr1", start=11, end=40, strand="+")
GENE_B = GeneLocation(id="geneB", seq_id="chr1", start=55, end=90, strand="-")
GENE_C = GeneLocation(id="geneC", seq_id="chr2", start=3, end=6, strand="+")

# Sequences of the genes above, as they appear in genome.fna (forward strand).
SEQ_A = "CCCCCGGGGGTTTTTTTTTTACGTACGTAC"
SEQ_B = "AAAAAAGGGGGTTTTTAAAAAAAAAACCCCCAAAAA"
SEQ_C = "TTGG"


@pytest.fixture
def fixture_path():
    """Returns the absolute path of a file in tests/fixtures as a string."""
    return lambda name: str(FIXTURES / name)


@pytest.fixture
def gene_locations():
    """Gene locations grouped by sequence ID and sorted by start, as indexes expect them."""
    return {"chr1": [GENE_A, GENE_B], "chr2": [GENE_C]}
