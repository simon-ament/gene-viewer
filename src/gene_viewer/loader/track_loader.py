from gene_viewer.helpers import _hash_file, _region_types_key
from gene_viewer.index import BEDFileIndex, GTFFileIndex, GFF3FileIndex
from gene_viewer.parser import _get_GTF_attribute, _get_GFF3_attribute
from gene_viewer.types import GeneLocation

from .loader import Loader


class TrackLoader(Loader):
    def __init__(self):
        super().__init__()
        self._gene_locations: dict[str, list[GeneLocation]] | None = None

    def set_gene_locations(self, gene_locations: dict[str, list[GeneLocation]]):
        self._gene_locations = gene_locations


class TrackLoaderBED(TrackLoader):
    def __init__(
        self,
        bed_file_path: str,
        opacity_from_score: bool,
        max_score: float,
    ):
        super().__init__()
        self._bed_file_path = bed_file_path
        self._bed_file_index = None  # will be initialized lazily
        self._opacity_from_score = opacity_from_score
        self._max_score = max_score
        self._cache_id_str = None

    @property
    def cache_id(self):
        if self._cache_id_str is None:
            self._cache_id_str = f"{_hash_file(self._bed_file_path)}_{self._opacity_from_score}_{self._max_score}"
        return self._cache_id_str

    def _lazy_init(self):
        if not self._gene_locations:
            raise ValueError("Gene locations must be set before loading tracks.")
        index_key = f"{self._bed_file_path}_{self._opacity_from_score}_{self._max_score}"
        self._bed_file_index = self._get_index(index_key, lambda: BEDFileIndex(
            self._bed_file_path, gene_locations=self._gene_locations
        ))

    def rgb_to_hex(self, rgb_string: str) -> str:
        """Convert an RGB string to a hex color code."""
        rgb_values = [int(x) for x in rgb_string.split(",")]
        return "#{:02x}{:02x}{:02x}".format(*rgb_values)

    def load_gene(self, gene: GeneLocation):
        super().load_gene(gene)
        track = []
        for feature in self._bed_file_index.get(gene.id, default=[]):
            start = feature["chromStart"] + 1  # 0-based -> 1-based start position
            end = feature["chromEnd"]  # 1-based end position
            track.append(
                {
                    "start": start,
                    "end": end,
                    "type": feature["name"] if feature["name"] else "feature",
                    "opacity": feature["score"] / self._max_score
                    if self._opacity_from_score and feature["score"] is not None
                    else 1.0,
                    "item_rgb": self.rgb_to_hex(feature["itemRgb"])
                    if feature["itemRgb"]
                    else None,
                }
            )
        return track


class TrackLoaderGTF(TrackLoader):
    def __init__(
        self,
        gtf_file_path: str,
        feature_types: list[str] | None,
        opacity_from_score: bool,
        max_score: float,
        gene_id_attribute: str,
    ):
        super().__init__()
        self._gtf_file_path = gtf_file_path
        self._gtf_file_index = None  # will be initialized lazily
        self._feature_types = feature_types
        self._opacity_from_score = opacity_from_score
        self._max_score = max_score
        self._gene_id_attribute = gene_id_attribute
        self._cache_id_str = None

    @property
    def cache_id(self):
        if self._cache_id_str is None:
            self._cache_id_str = f"{_hash_file(self._gtf_file_path)}_{self._opacity_from_score}_{self._max_score}_{self._gene_id_attribute}_{self._feature_types}"
        return self._cache_id_str

    def _lazy_init(self):
        if not self._gene_locations:
            raise ValueError("Gene locations must be set before loading tracks.")
        gene_list = [
            gene.id for genes in self._gene_locations.values() for gene in genes
        ]
        index_key = f"{self._gtf_file_path}_{self._gene_id_attribute}_{_region_types_key(self._feature_types)}"
        self._gtf_file_index = self._get_index(index_key, lambda: GTFFileIndex(
            self._gtf_file_path,
            self._gene_id_attribute,
            feature_types=self._feature_types,  # filter features by type if specified
            gene_list=set(gene_list),
        ))

    def load_gene(self, gene: GeneLocation):
        super().load_gene(gene)
        track = []
        for feature in self._gtf_file_index.get(gene.id, default=[]):
            start = feature["start"]  # 1-based start position
            end = feature["end"]  # 1-based end position
            score = feature["score"] or 1.0
            track.append(
                {
                    "start": start,
                    "end": end,
                    "type": feature["feature"],
                    "opacity": score / self._max_score
                    if self._opacity_from_score
                    else 1.0,
                    "item_rgb": _get_GTF_attribute(feature["attributes"], "item_rgb"),
                }
            )
        return track

class TrackLoaderGFF3(TrackLoader):
    def __init__(
        self,
        gff3_file_path: str,
        feature_types: list[str] | None,
        opacity_from_score: bool,
        max_score: float,
        gene_id_attribute: str,
    ):
        super().__init__()
        self._gff3_file_path = gff3_file_path
        self._gff3_file_index = None  # will be initialized lazily
        self._feature_types = feature_types
        self._opacity_from_score = opacity_from_score
        self._max_score = max_score
        self._gene_id_attribute = gene_id_attribute
        self._cache_id_str = None

    @property
    def cache_id(self):
        if self._cache_id_str is None:
            self._cache_id_str = f"{_hash_file(self._gff3_file_path)}_{self._opacity_from_score}_{self._max_score}_{self._gene_id_attribute}_{self._feature_types}"
        return self._cache_id_str

    def _lazy_init(self):
        if not self._gene_locations:
            raise ValueError("Gene locations must be set before loading tracks.")
        gene_list = [
            gene.id for genes in self._gene_locations.values() for gene in genes
        ]
        index_key = f"{self._gff3_file_path}_{self._gene_id_attribute}_{_region_types_key(self._feature_types)}"
        self._gff3_file_index = self._get_index(index_key, lambda: GFF3FileIndex(
            self._gff3_file_path,
            self._gene_id_attribute,
            feature_types=self._feature_types,  # filter features by type if specified
            gene_list=set(gene_list),
        ))

    def load_gene(self, gene: GeneLocation):
        super().load_gene(gene)
        track = []
        for feature in self._gff3_file_index.get(gene.id, default=[]):
            start = feature["start"]  # 1-based start position
            end = feature["end"]  # 1-based end position
            score = feature["score"] or 1.0
            track.append(
                {
                    "start": start,
                    "end": end,
                    "type": feature["feature"],
                    "opacity": score / self._max_score
                    if self._opacity_from_score
                    else 1.0,
                    "item_rgb": _get_GFF3_attribute(feature["attributes"], "item_rgb"),
                }
            )
        return track
