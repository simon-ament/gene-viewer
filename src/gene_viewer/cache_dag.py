import hashlib
import json
from collections import defaultdict
from pathlib import Path

import zstandard as zstd

from gene_viewer.processor import Processor
from gene_viewer.types import GeneLocation


def hash(string: str) -> str:
    return hashlib.sha256(string.encode()).hexdigest()


class BlobWriter:
    """Writes serialized gene data to a blob file, compressing it in batches."""

    COMPRESSION_LEVEL = 1
    # a batch is compressed once either limit is reached; they bound memory use
    MAX_BATCH_ITEMS = 1024
    MAX_BATCH_BYTES = 64 * 1024 * 1024

    def __init__(self, blob_path: Path):
        self._blob_file = open(blob_path, "ab")
        self._compressor = zstd.ZstdCompressor(level=self.COMPRESSION_LEVEL)
        self._index: dict[str, dict[str, int]] = {}
        self._batch_gene_ids: list[str] = []
        self._batch_data: list[bytes] = []
        self._batch_bytes = 0

    def add(self, gene_id: str, data: bytes):
        """Queues the serialized data of a gene; it is written with its batch."""
        self._batch_gene_ids.append(gene_id)
        # Store an exact-size copy: some serializers (e.g. orjson) return bytes
        # whose memory block is many times their length, and a batch holds many of
        # them. bytes(data) would return the same object, so copy via memoryview.
        self._batch_data.append(memoryview(data).tobytes())
        self._batch_bytes += len(data)
        if (
            len(self._batch_data) >= self.MAX_BATCH_ITEMS
            or self._batch_bytes >= self.MAX_BATCH_BYTES
        ):
            self._write_batch()

    def close(self) -> dict[str, dict[str, int]]:
        """Writes the last batch and returns the offset and length of every gene added."""
        self._write_batch()
        self._blob_file.close()
        return self._index

    def _write_batch(self):
        for gene_id, compressed in zip(
            self._batch_gene_ids, self._compress(self._batch_data)
        ):
            offset = self._blob_file.tell()
            self._blob_file.write(compressed)
            self._index[gene_id] = {"offset": offset, "length": len(compressed)}
        self._batch_gene_ids.clear()
        self._batch_data.clear()
        self._batch_bytes = 0

    def _compress(self, batch: list[bytes]):
        if not batch:
            return []
        if zstd.backend == "cext":  # the batch API exists only in the C backend
            return self._compressor.multi_compress_to_buffer(batch, threads=-1)
        return [self._compressor.compress(data) for data in batch]


class ProcessorNode:
    # can process data from children
    _last_gene_id: str = None
    _last_gene_data: dict[str, any] = None

    def __init__(self, processor: Processor, children: list["DataNode | LoaderNode"]):
        self._processor = processor
        self._children = sorted(children, key=lambda x: x.type)

        self.computation_path = (
            self._processor.id
            + "("
            + ",".join([child.computation_path for child in self._children])
            + ")"
        )
        self.cache_id = hash(self.computation_path)

    def load_gene(self, gene: GeneLocation, loaders: dict[str, list]) -> dict[str, any]:
        if self._last_gene_id == gene.id:
            return self._last_gene_data
        # Load the gene data from the processor
        gene_data = {}
        for child in self._children:
            gene_data[child.type] = child.load_gene(gene, loaders)
        self._last_gene_id = gene.id
        self._last_gene_data = self._processor.process(gene_data)
        return self._last_gene_data


class CachedNode:
    cache_id: str = ""

    def __init__(self, dir_path: Path, type: str):
        self.dir_path = dir_path
        self.type = type
        # opened on the first cache read and kept for all following genes
        self._cache_index: dict[str, dict[str, int]] | None = None
        self._blob_file = None
        self._decompressor = zstd.ZstdDecompressor()

    @property
    def _cache_dir_path(self) -> Path:
        return self.dir_path / f"{self.type}_cache" / self.cache_id

    def _load_cached_gene_ids(self) -> set[str]:
        cache_metadata_path = self._cache_dir_path / "_metadata.json"
        if not cache_metadata_path.exists():
            return set()
        with open(cache_metadata_path, "rb") as f:
            metadata = json.load(f)
        return set(metadata.get("genes_cached", []))

    def _load_cached_gene_data(
        self, gene_id: str, return_ref: bool = False
    ) -> dict[str, any]:
        if return_ref:
            return {"_ref": self.cache_id}

        if self._blob_file is None:
            if not self._cache_dir_path.exists():
                return {}
            with open(self._cache_dir_path / "_index.json", "rb") as index_file:
                self._cache_index = json.load(index_file)
            self._blob_file = open(self._cache_dir_path / "data.blob", "rb")

        gene_info = self._cache_index[gene_id]
        self._blob_file.seek(gene_info["offset"])
        compressed_data = self._blob_file.read(gene_info["length"])
        return json.loads(self._decompressor.decompress(compressed_data))

    def __del__(self):
        if self._blob_file is not None:
            self._blob_file.close()


class DataNode(CachedNode):
    # can be cached, otheriwse loads data from a child processor node
    _last_gene_id: str = None
    _last_gene_data: any = None

    def __init__(self, type: str, dir_path: Path, child: ProcessorNode):
        super().__init__(dir_path, type)
        self._child = child

        self.computation_path = self.type + ":" + self._child.computation_path
        self.cache_id = hash(self.computation_path)

        # Load the cached gene IDs from the metadata file if it exists
        self._cached_gene_ids = self._load_cached_gene_ids()

    def load_gene(
        self, gene: GeneLocation, loaders: dict[str, list], return_ref: bool = False
    ) -> any:
        if self._last_gene_id == gene.id:
            return self._last_gene_data

        if gene.id in self._cached_gene_ids:
            # Load the gene data from the cache
            self._last_gene_data = self._load_cached_gene_data(gene.id, return_ref)
        else:
            # Load the gene data from the child processor node
            self._last_gene_data = self._child.load_gene(gene, loaders)[self.type]

        self._last_gene_id = gene.id
        return self._last_gene_data


class LoaderNode(CachedNode):
    # can be cached, otheriwse loads data from loaders
    _last_gene_id: str = None
    _last_gene_data: any = None

    def __init__(
        self,
        type: str,
        dir_path: Path,
        loader_cache_ids: list[str],
        region_loader_cache_ids: list[str],
    ):
        super().__init__(dir_path, type)
        self._loader_cache_ids = sorted(loader_cache_ids)
        self._region_loader_cache_ids = sorted(region_loader_cache_ids)

        self.computation_path = (
            self.type
            + "_loaders("
            + ",".join(self._loader_cache_ids)
            + "|"
            + ",".join(self._region_loader_cache_ids)
            + ")"
        )
        self.cache_id = hash(self.computation_path)

        # Load the cached gene IDs from the metadata file if it exists
        self._cached_gene_ids = self._load_cached_gene_ids()

    def load_gene(
        self, gene: GeneLocation, loaders: dict[str, list], return_ref: bool = False
    ) -> any:
        if self._last_gene_id == gene.id:
            return self._last_gene_data

        if gene.id in self._cached_gene_ids:
            # Load the gene data from the cache
            self._last_gene_id = gene.id
            self._last_gene_data = self._load_cached_gene_data(gene.id, return_ref)
            return self._last_gene_data

        # Load the gene data from the loaders
        if self.type == "sequences":
            gene_data = [
                item
                for loader in loaders["sequences"]
                for item in loader.load_gene(gene)
            ]
        elif self.type == "tracks":
            gene_data = defaultdict(list)
            for track_name, track_loaders in loaders["tracks"].items():
                for loader in track_loaders:
                    loaded_data = loader.load_gene(gene)
                    for item in loaded_data:
                        gene_data[track_name].append(item)
        else:
            gene_data = defaultdict(list)
            for loader in loaders[self.type]:
                loaded_data = loader.load_gene(gene)
                for key, value in loaded_data.items():
                    gene_data[key].extend(value)
        self._last_gene_id = gene.id
        self._last_gene_data = gene_data
        return self._last_gene_data
