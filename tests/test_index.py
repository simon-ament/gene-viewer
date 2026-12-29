"""Each file index should find the fixture genes and return their data."""

import shutil

from conftest import GENE_A, GENE_B, GENE_C, SEQ_A, SEQ_B, SEQ_C

from gene_viewer.index import (
    BEDFileIndex,
    FastaFileIndex,
    GenbankFileIndex,
    GFF3FileIndex,
    GTFFileIndex,
    ODTFastaFileIndex,
)


def _flatten(gene_locations):
    return {
        location.id: location
        for locations in gene_locations.values()
        for location in locations
    }


def test_fasta_index_returns_sequence_ranges(fixture_path, tmp_path):
    # a copy, so that the .fai index is not written into tests/fixtures
    fasta_path = tmp_path / "genome.fna"
    shutil.copy(fixture_path("genome.fna"), fasta_path)

    index = FastaFileIndex(str(fasta_path))
    assert sorted(index.keys()) == ["chr1", "chr2"]
    assert index.get("chr1", GENE_A.start, GENE_A.end) == SEQ_A
    assert index.get("chr1", GENE_B.start, GENE_B.end) == SEQ_B  # spans a line break
    assert index.get("chr2", GENE_C.start, GENE_C.end) == SEQ_C  # on a second record
    assert index.get("chr2", 5, 100) == "GGGG"  # end is clamped to the sequence
    assert index.get("unknown", 1, 10) is None


def test_bed_index_assigns_overlapping_features(fixture_path, gene_locations):
    index = BEDFileIndex(fixture_path("track.bed"), gene_locations=gene_locations)
    assert sorted(index.keys()) == ["geneA", "geneB", "geneC"]
    assert [f["name"] for f in index.get("geneA")] == ["featA"]
    assert [f["name"] for f in index.get("geneB")] == ["featB"]
    assert [f["name"] for f in index.get("geneC")] == ["featC"]


def test_gtf_index_groups_features_and_collects_locations(fixture_path):
    index = GTFFileIndex(
        fixture_path("annotation.gtf"), "gene_id", collect_gene_locations=True
    )
    assert sorted(index.keys()) == ["geneA", "geneB", "geneC"]
    assert len(index.get("geneA")) == 5
    assert {f["feature"] for f in index.get("geneB")} == {"exon"}

    # geneA has an explicit gene line, geneB and geneC are inferred from exons
    assert _flatten(index.gene_locations) == {
        "geneA": GENE_A,
        "geneB": GENE_B,
        "geneC": GENE_C,
    }


def test_gtf_index_filters_feature_types_but_keeps_gene_locations(fixture_path):
    index = GTFFileIndex(
        fixture_path("annotation.gtf"),
        "gene_id",
        feature_types=["transcript"],
        collect_gene_locations=True,
    )
    assert index.keys() == ["geneA"]  # only geneA has a transcript line
    assert [f["feature"] for f in index.get("geneA")] == ["transcript"]
    # genes without features of the requested types are still located
    assert _flatten(index.gene_locations) == {
        "geneA": GENE_A,
        "geneB": GENE_B,
        "geneC": GENE_C,
    }


def test_gtf_index_respects_gene_list(fixture_path):
    index = GTFFileIndex(fixture_path("annotation.gtf"), "gene_id", gene_list=["geneB"])
    assert index.keys() == ["geneB"]


def test_gff3_index_resolves_features_to_genes(fixture_path):
    index = GFF3FileIndex(fixture_path("annotation.gff3"), collect_gene_locations=True)
    assert sorted(index.keys()) == ["geneA", "geneB"]
    # like the GTF index, the gene's own line is part of its features
    assert [f["type"] for f in index.get("geneA")] == ["gene", "mRNA", "exon", "exon"]
    assert [f["type"] for f in index.get("geneB")] == ["gene", "mRNA", "exon"]

    locations = _flatten(index.gene_locations)
    assert locations["geneA"] == GENE_A
    assert locations["geneB"] == GENE_B


def test_gff3_index_respects_gene_list(fixture_path):
    index = GFF3FileIndex(
        fixture_path("annotation.gff3"),
        gene_list=["geneB"],
        collect_gene_locations=True,
    )
    assert index.keys() == ["geneB"]
    assert list(_flatten(index.gene_locations)) == ["geneB"]


def test_gff3_index_handles_real_world_layouts(tmp_path):
    rows = [
        "##gff-version 3",
        "chr1\tt\tncRNA_gene\t1\t100\t.\t+\t.\tID=g1",
        "",
        "chr1\tt\tmRNA\t1\t100\t.\t+\t.\tID=t1;Parent=g1",
        "chr1\tt\tmRNA\t1\t100\t.\t+\t.\tID=t2;Parent=g1",
        "chr1\tt\texon\t1\t50\t.\t+\t.\tParent=t1,t2",  # no ID, shared by transcripts
        "chr1\tt\texon\t60\t70\t.\t+\t.\tParent=missing",  # unknown parent
        "chr1\tt\tmRNA\t1\t100\t.\t+\t.\tID=a;Parent=b",  # Parent cycle
        "chr1\tt\tmRNA\t1\t100\t.\t+\t.\tID=b;Parent=a",
        "##FASTA",
        ">chr1",
        "ACGT",
    ]
    path = tmp_path / "layouts.gff3"
    path.write_text("\n".join(rows) + "\n")

    index = GFF3FileIndex(str(path))
    assert index.keys() == ["g1"]
    # the shared exon is listed once, the orphans and the cycle are dropped
    types = [f["type"] for f in index.get("g1")]
    assert types == ["ncRNA_gene", "mRNA", "mRNA", "exon"]


def test_odt_fasta_index_returns_regions_and_locations(fixture_path):
    index = ODTFastaFileIndex(
        fixture_path("regions_odt.fna"), collect_gene_locations=True
    )
    assert sorted(index.keys()) == ["geneA", "geneB"]

    entries = index.get("geneA")
    assert len(entries) == 2
    assert [sequence for _, sequence in entries] == ["CCCCCGGGGG", "ACGTACGTAC"]

    locations = _flatten(index.gene_locations)
    assert (locations["geneA"].start, locations["geneA"].end) == (11, 40)
    assert locations["geneB"].strand == "-"


def test_odt_fasta_index_filters_region_types_but_keeps_gene_locations(
    fixture_path,
):
    index = ODTFastaFileIndex(
        fixture_path("regions_odt.fna"),
        feature_types=["exonexonjunction"],
        collect_gene_locations=True,
    )
    assert index.keys() == []  # the fixture has exons only
    assert sorted(_flatten(index.gene_locations)) == ["geneA", "geneB"]


def test_genbank_index_returns_features_and_sequences(fixture_path):
    index = GenbankFileIndex(fixture_path("sequence.gb"), collect_gene_locations=True)
    assert sorted(index.keys()) == ["geneA", "geneB"]

    sequence, features = index.get("geneA")
    assert [f.type for f in features] == ["gene", "CDS"]
    assert sequence == SEQ_A
    # minus-strand genes return the forward strand too, like the FASTA index
    assert index.get("geneB")[0] == SEQ_B

    locations = _flatten(index.gene_locations)
    for expected in (GENE_A, GENE_B):
        location = locations[expected.id]
        assert (location.start, location.end, location.strand) == (
            expected.start,
            expected.end,
            expected.strand,
        )
