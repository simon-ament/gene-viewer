from gene_viewer.processor import (
    ProcessorExonJunctions,
    ProcessorExonSequencesOnly,
    ProcessorIntronGaps,
)


def _exon(start, end, **extra):
    return {"start": start, "end": end, "type": "exon", **extra}


def test_intron_gaps_are_filled_between_exons():
    data = {"regions": {"t1": [_exon(30, 40), _exon(10, 20)]}}
    result = ProcessorIntronGaps().process(data)
    introns = [r for r in result["regions"]["t1"] if r["type"] == "intron"]
    assert introns == [{"start": 21, "end": 29, "type": "intron"}]


def test_exon_junctions_with_same_exon_number_are_merged():
    junction = {"type": "exonexonjunction"}
    data = {
        "regions": {
            "t1": [
                {**junction, "start": 10, "end": 15, "exon_number": 1},
                {**junction, "start": 12, "end": 20, "exon_number": 1},
                {**junction, "start": 30, "end": 35, "exon_number": 2},
            ]
        }
    }
    regions = ProcessorExonJunctions().process(data)["regions"]["t1"]
    assert len(regions) == 2
    assert {"start": 10, "end": 20, "type": "exon", "exon_number": 1} in regions


def test_sequences_are_restricted_to_exons():
    data = {
        "regions": {"t1": [_exon(3, 5), _exon(8, 9)]},
        "sequences": [{"start": 1, "sequence": "ABCDEFGHIJ"}],
    }
    result = ProcessorExonSequencesOnly().process(data)
    assert result["sequences"] == [
        {"start": 3, "sequence": "CDE"},
        {"start": 8, "sequence": "HI"},
    ]
