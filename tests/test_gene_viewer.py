"""End-to-end tests: configure a GeneViewer, save it, and serve the result."""

import json

import pytest
from conftest import SEQ_A

from gene_viewer import GeneViewer, GeneViewerServer

# Top-level keys of the `Gene` interface in web-component/src/visualization/types.ts
GENE_KEYS = {
    "id",
    "seq_id",
    "start",
    "end",
    "strand",
    "species",
    "source",
    "probes",
    "regions",
    "sequences",
    "tracks",
}

PROBE = {
    "id": "probe1",
    "start": 12,
    "end": 19,
    "transcript_ids": ["tA1"],
    "locations": None,
}


def _make_viewer(fixture_path, **kwargs):
    viewer = GeneViewer(viewer_id="test-viewer", species="test", **kwargs)
    viewer.load_regions_GTF(fixture_path("annotation.gtf"))
    viewer.load_sequences_Fasta(fixture_path("genome.fna"))
    viewer.load_track_BED(fixture_path("track.bed"), track_name="bed")
    viewer.add_probe("geneA", "set1", PROBE)
    return viewer


def _read_json(path):
    with open(path) as f:
        return json.load(f)


def test_save_raw_writes_gene_data_for_web_component(fixture_path, tmp_path):
    viewer_dir = _make_viewer(fixture_path).save_raw(tmp_path)

    # only genes with probes are visualized by default
    assert _read_json(viewer_dir / "_metadata.json")["gene_list"] == ["geneA"]

    gene = _read_json(viewer_dir / "geneA.json")
    assert set(gene) == GENE_KEYS
    assert (gene["seq_id"], gene["start"], gene["end"], gene["strand"]) == (
        "chr1",
        11,
        40,
        "+",
    )
    assert gene["probes"] == {"set1": [PROBE]}
    # start_codon is not a default region type
    assert [(r["start"], r["end"], r["type"]) for r in gene["regions"]["tA1"]] == [
        (11, 20, "exon"),
        (31, 40, "exon"),
    ]
    assert gene["sequences"] == [{"start": 11, "sequence": SEQ_A}]
    assert [(f["start"], f["end"]) for f in gene["tracks"]["bed"]] == [(15, 25)]
    assert gene["tracks"]["bed"][0]["item_rgb"] == "#0080ff"


def test_save_and_serve_match_save_raw(fixture_path, tmp_path):
    """Cached output, served via GeneViewerServer, must equal the raw output."""
    raw_dir = _make_viewer(fixture_path).save_raw(tmp_path / "raw")
    expected = _read_json(raw_dir / "geneA.json")

    _make_viewer(fixture_path).save(tmp_path / "cached")
    server = GeneViewerServer(tmp_path / "cached")

    response = server.serve("test-viewer", "geneA")
    assert response["geneId"] == "geneA"
    assert response["gene"] == expected

    # an empty gene ID returns the gene list together with the first gene
    first = server.serve("test-viewer", "")
    assert first["geneList"] == ["geneA"]
    assert first["gene"] == expected

    assert "error" in server.serve("unknown-viewer", "")
    assert "error" in server.serve("test-viewer", "geneB")


def test_save_reuses_existing_cache(fixture_path, tmp_path):
    _make_viewer(fixture_path).save(tmp_path)
    viewer = _make_viewer(fixture_path, genes_without_probes="visualize")
    viewer_dir = viewer.save(tmp_path)

    gene_list = _read_json(viewer_dir / "_metadata.json")["gene_list"]
    assert sorted(gene_list) == ["geneA", "geneB", "geneC"]
    for gene_id in gene_list:
        response = GeneViewerServer(tmp_path).serve("test-viewer", gene_id)
        assert set(response["gene"]) == GENE_KEYS


def test_processors_run_during_save(fixture_path, tmp_path):
    viewer = _make_viewer(fixture_path).fill_gaps_with_introns()
    viewer.restrict_to_exon_sequences()
    viewer.save(tmp_path)

    gene = GeneViewerServer(tmp_path).serve("test-viewer", "geneA")["gene"]
    region_types = [r["type"] for r in gene["regions"]["tA1"]]
    assert region_types.count("intron") == 1
    assert [s["start"] for s in gene["sequences"]] == [11, 31]


def test_odt_fasta_loaders(fixture_path, tmp_path):
    viewer = GeneViewer(viewer_id="odt", genes_without_probes="visualize")
    viewer.load_regions_ODTFasta(fixture_path("regions_odt.fna"))
    viewer.load_sequences_ODTFasta(fixture_path("regions_odt.fna"))
    viewer_dir = viewer.save_raw(tmp_path)

    gene = _read_json(viewer_dir / "geneA.json")
    assert set(gene["regions"]) == {"tA1", "tA2"}
    assert gene["sequences"] == [
        {"start": 11, "sequence": "CCCCCGGGGG"},
        {"start": 31, "sequence": "ACGTACGTAC"},
    ]


def test_plot_and_save_cannot_be_mixed(fixture_path, tmp_path):
    viewer = _make_viewer(fixture_path)
    viewer.save_raw(tmp_path)
    with pytest.raises(ValueError):
        viewer.plot("geneA")

    viewer.reset()
    assert viewer._state == "initialized"


def test_clear_storage_removes_saved_data(fixture_path, tmp_path):
    viewer = _make_viewer(fixture_path)
    viewer.save(tmp_path)
    viewer.clear_storage(tmp_path)
    assert not (tmp_path / "visualizations" / "test-viewer").exists()
