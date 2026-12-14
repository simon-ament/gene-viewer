import pytest

from gene_viewer.parser import (
    _get_GFF3_attribute,
    _get_GTF_attribute,
    _parse_BED_line,
    _parse_GFF3_line,
    _parse_GTF_line,
    _parse_ODT_fasta_header,
)


def test_parse_gtf_line():
    line = 'chr1\ttest\texon\t11\t20\t.\t+\t.\tgene_id "geneA"; transcript_id "tA1";\n'
    feature = _parse_GTF_line(line)
    assert feature["seqname"] == "chr1"
    assert feature["feature"] == "exon"
    assert (feature["start"], feature["end"]) == (11, 20)
    assert feature["strand"] == "+"
    assert feature["score"] is None
    assert _get_GTF_attribute(feature["attributes"], "transcript_id") == "tA1"
    assert _get_GTF_attribute(feature["attributes"], "missing") is None


def test_parse_gff3_line():
    line = "chr1\ttest\tmRNA\t11\t40\t.\t-\t.\tID=tA1;Parent=geneA\n"
    feature = _parse_GFF3_line(line)
    assert feature["type"] == "mRNA"
    assert (feature["start"], feature["end"], feature["strand"]) == (11, 40, "-")
    assert _get_GFF3_attribute(feature["attributes"], "ID") == "tA1"
    assert _get_GFF3_attribute(feature["attributes"], "Parent") == "geneA"


def test_get_gff3_attribute_matches_whole_keys_only():
    assert _get_GFF3_attribute("gene_ID=x;ID=tA1", "ID") == "tA1"
    assert _get_GFF3_attribute("gene_ID=x", "ID") is None
    assert _get_GFF3_attribute(None, "ID") is None  # "." attribute column


@pytest.mark.parametrize("parse", [_parse_GTF_line, _parse_GFF3_line])
def test_gtf_and_gff3_reject_malformed_lines(parse):
    with pytest.raises(ValueError):
        parse("chr1\ttest\texon\n")


def test_parse_bed_line_minimal_and_full():
    minimal = _parse_BED_line("chr2\t1\t4\n")
    assert (minimal["chrom"], minimal["chromStart"], minimal["chromEnd"]) == (
        "chr2",
        1,
        4,
    )
    assert minimal["name"] is None

    full = _parse_BED_line("chr1\t14\t25\tfeatA\t500\t+\t14\t25\t0,128,255\n")
    assert full["name"] == "featA"
    assert full["strand"] == "+"
    assert full["itemRgb"] == "0,128,255"

    with pytest.raises(ValueError):
        _parse_BED_line("chr1\t14\n")


def test_parse_odt_fasta_header():
    region, info, coordinates = _parse_ODT_fasta_header(
        ">geneB::regiontype=exonexonjunction;gene_id=geneB;exon_number=2__JUNC__1"
        "::chr1:61-70(-);chr1:81-90(-)"
    )
    assert region == ">geneB"
    assert info["regiontype"] == ["exonexonjunction"]
    assert coordinates == {
        "chromosome": ["chr1", "chr1"],
        "start": [61, 81],
        "end": [70, 90],
        "strand": ["-", "-"],
    }
