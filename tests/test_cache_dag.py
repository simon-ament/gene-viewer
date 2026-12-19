"""BlobWriter should write gene data that reads back per gene, however it is batched."""

import pytest
import zstandard as zstd

from gene_viewer.cache_dag import BlobWriter

DATA = {f"gene{i}": f'{{"sequence": "{"ACGT" * i}"}}'.encode() for i in range(10)}


def _write(blob_path, data):
    writer = BlobWriter(blob_path)
    for gene_id, gene_data in data.items():
        writer.add(gene_id, gene_data)
    return writer.close()


def _read_back(blob_path, index):
    blob = blob_path.read_bytes()
    decompressor = zstd.ZstdDecompressor()
    return {
        gene_id: decompressor.decompress(
            blob[entry["offset"] : entry["offset"] + entry["length"]]
        )
        for gene_id, entry in index.items()
    }


@pytest.mark.parametrize(
    ("max_items", "max_bytes"),
    [(1, 2**30), (3, 2**30), (1024, 50), (1024, 2**30)],
    ids=["batches of 1", "batches of 3", "small byte limit", "one batch"],
)
def test_blob_writer_round_trips_across_batches(
    tmp_path, monkeypatch, max_items, max_bytes
):
    monkeypatch.setattr(BlobWriter, "MAX_BATCH_ITEMS", max_items)
    monkeypatch.setattr(BlobWriter, "MAX_BATCH_BYTES", max_bytes)
    blob_path = tmp_path / "data.blob"
    assert _read_back(blob_path, _write(blob_path, DATA)) == DATA


def test_blob_writer_appends_to_an_existing_blob(tmp_path):
    blob_path = tmp_path / "data.blob"
    first = {"gene0": DATA["gene0"]}
    second = {"gene1": DATA["gene1"]}
    first_index = _write(blob_path, first)
    second_index = _write(blob_path, second)

    assert second_index["gene1"]["offset"] == first_index["gene0"]["length"]
    assert _read_back(blob_path, first_index | second_index) == first | second


def test_blob_writer_works_without_the_c_backend(tmp_path, monkeypatch):
    monkeypatch.setattr(zstd, "backend", "cffi")  # no batch API, compress one by one
    blob_path = tmp_path / "data.blob"
    assert _read_back(blob_path, _write(blob_path, DATA)) == DATA
