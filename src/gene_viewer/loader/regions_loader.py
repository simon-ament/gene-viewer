from abc import abstractmethod
from collections import defaultdict

from gene_viewer.helpers import _hash_file, _region_types_key, _normalize_strand
from gene_viewer.index import GTFFileIndex, ODTFastaFileIndex, GenbankFileIndex, GFF3FileIndex
from gene_viewer.parser import _get_GTF_attribute, _parse_ODT_fasta_header, _get_GFF3_attribute
from gene_viewer.types import GeneLocation

from .loader import Loader


class RegionsLoader(Loader):
    def __init__(self):
        super().__init__()
        self._gene_list = None

    def limit_to_genes(self, gene_list: set[str]):
        self._gene_list = gene_list

    @abstractmethod
    def gene_locations(self) -> dict[str, list[GeneLocation]]:
        if not self._lazy_init_done:
            self._lazy_init()
            self._lazy_init_done = True


class RegionsLoaderGTF(RegionsLoader):
    def __init__(
        self,
        gtf_file_path: str,
        region_types: list[str] | None,
        gene_id_attribute: str | None = None,
    ):
        super().__init__()
        self._gtf_file_path = gtf_file_path
        self._gtf_file_index: GTFFileIndex | None = None  # will be inizialized lazily
        self._region_types = region_types
        self._gene_id_attribute = gene_id_attribute
        self._cache_id_str = None

    @property
    def cache_id(self):
        if self._cache_id_str is None:
            self._cache_id_str = (
                f"{_hash_file(self._gtf_file_path)}"
                f"_{_region_types_key(self._region_types)}"
                f"_{self._gene_id_attribute or GTFFileIndex.DEFAULT_GENE_ID_ATTRIBUTE}"
            )
        return self._cache_id_str

    def _lazy_init(self):
        index_key = f"{self._gtf_file_path}_{self._gene_id_attribute}_{_region_types_key(self._region_types)}"
        self._gtf_file_index = self._get_index(index_key, lambda: GTFFileIndex(
            self._gtf_file_path,
            gene_id_attribute=self._gene_id_attribute,
            feature_types=self._region_types or None,  # [] keeps all types
            gene_list=self._gene_list,
            collect_gene_locations=True,
        ))

    def load_gene(self, gene: GeneLocation):
        super().load_gene(gene)
        regions = defaultdict(list)  # {transcript_id: [(start, end, type), ...]}
        for feature in self._gtf_file_index.get(gene.id, default=[]):
            start = int(feature["start"])  # 1-based start position
            end = int(feature["end"])  # 1-based end position
            exon_number = _get_GTF_attribute(feature["attributes"], "exon_number")
            region = {
                "start": start,
                "end": end,
                "type": feature["feature"],
                "strand": feature["strand"],
            }
            if exon_number is not None:
                region["exon_number"] = int(exon_number)
            regions[_get_GTF_attribute(feature["attributes"], "transcript_id")].append(
                region
            )
        return regions

    @property
    def gene_locations(self):
        super().gene_locations()
        return self._gtf_file_index.gene_locations


class RegionsLoaderODTFasta(RegionsLoader):
    def __init__(self, odt_fasta_file_path: str, region_types: list[str] | None):
        super().__init__()
        self._odt_fasta_file_path = odt_fasta_file_path
        self._odt_fasta_file_index = None  # will be initialized lazily
        self._region_types = region_types
        self._cache_id_str = None

    @property
    def cache_id(self):
        if self._cache_id_str is None:
            self._cache_id_str = (
                f"{_hash_file(self._odt_fasta_file_path)}"
                f"_{_region_types_key(self._region_types)}"
            )
        return self._cache_id_str

    def _lazy_init(self):
        index_key = f"{self._odt_fasta_file_path}_{_region_types_key(self._region_types)}"
        self._odt_fasta_file_index = self._get_index(index_key, lambda: ODTFastaFileIndex(
            self._odt_fasta_file_path,
            feature_types=self._region_types or None,  # [] keeps all types
            gene_list=self._gene_list,
            collect_gene_locations=True,
        ))

    def load_gene(self, gene: GeneLocation):
        super().load_gene(gene)
        regions = defaultdict(list)  # {transcript_id: [(start, end, type), ...]}
        for header, sequence in self._odt_fasta_file_index.get(gene.id, default=[]):
            _, additional_info, coordinates = _parse_ODT_fasta_header(header)
            type = additional_info.get("regiontype", ["unknown"])[0]
            for transcript_index, transcript_id in enumerate(
                additional_info.get("transcript_id", ["unknown"])
            ):
                subregions_indices = [0, 1] if type == "exonexonjunction" else [0]
                for idx in subregions_indices:
                    region = {
                        "start": coordinates["start"][idx],
                        "end": coordinates["end"][idx],
                        "type": type,
                        "strand": coordinates["strand"][idx],
                    }
                    exon_number = additional_info.get("exon_number", [None])[
                        transcript_index
                    ]
                    if exon_number is not None and type != "exonexonjunction":
                        region["exon_number"] = int(exon_number)
                    if type == "exonexonjunction":
                        region["exon_number"] = int(exon_number.split("__JUNC__")[idx])
                    regions[transcript_id].append(region)
        return regions

    @property
    def gene_locations(self):
        super().gene_locations()
        return self._odt_fasta_file_index.gene_locations

class RegionsLoaderGenbank(RegionsLoader):
    def __init__(self, genbank_file_path: str, region_types: list[str] | None):
        super().__init__()
        self._genbank_file_path = genbank_file_path
        self._genbank_file_index = None  # will be initialized lazily
        self._region_types = region_types
        self._cache_id_str = None

    @property
    def cache_id(self):
        if self._cache_id_str is None:
            self._cache_id_str = (
                f"{_hash_file(self._genbank_file_path)}"
                f"_{_region_types_key(self._region_types)}"
            )
        return self._cache_id_str

    def _lazy_init(self):
        index_key = f"{self._genbank_file_path}_{_region_types_key(self._region_types)}"
        self._genbank_file_index = self._get_index(index_key, lambda: GenbankFileIndex(
            self._genbank_file_path,
            gene_list=self._gene_list,
            collect_gene_locations=True
        ))

    def _is_wanted_type(self, region_type: str) -> bool:
        return self._region_types is None or region_type in self._region_types

    def load_gene(self, gene: GeneLocation):
        super().load_gene(gene)
        regions = defaultdict(list)  # {transcript_id: [(start, end, type), ...]}
        _, features = self._genbank_file_index.get(gene.id, default=(None, []))

        # transcripts (mRNA, ncRNA, ...) are split into their exons
        transcripts = []  # (transcript ID, location)
        for position, feature in enumerate(features):
            if not feature.type.endswith("RNA"):
                continue
            transcript_id = feature.qualifiers.get(
                "transcript_id", [f"{gene.id}_{feature.type}_{position}"]
            )[0]
            transcripts.append((transcript_id, feature.location))
            if self._is_wanted_type("exon"):
                regions[transcript_id].extend(
                    _split_genbank_location(feature.location, "exon", number_parts=True)
                )

        used_transcript_ids = set()
        for feature in features:
            if feature.type.endswith("RNA") or feature.type == "gene":
                continue  # transcripts are handled above, the gene spans everything
            if not self._is_wanted_type(feature.type):
                continue
            if feature.type == "CDS":
                transcript_id = _find_cds_transcript(
                    feature.location, transcripts, used_transcript_ids
                )
                if transcript_id is None:  # no matching transcript, own row per protein
                    protein_id = feature.qualifiers.get("protein_id", ["CDS"])[0]
                    transcript_id = f"{gene.id}_{protein_id}"
                used_transcript_ids.add(transcript_id)
            else:
                transcript_id = f"{gene.id}_unknown_transcript"
            regions[transcript_id].extend(
                _split_genbank_location(feature.location, feature.type)
            )
        return regions

    @property
    def gene_locations(self):
        super().gene_locations()
        return self._genbank_file_index.gene_locations

def _split_genbank_location(location, region_type: str, number_parts: bool = False):
    """Returns one region per part of a (possibly joined) GenBank location."""
    regions = []
    # Biopython lists the parts in transcript order, also for complement(join(...))
    for number, part in enumerate(location.parts, start=1):
        region = {
            "start": int(part.start) + 1,  # 0-based -> 1-based start position
            "end": int(part.end),
            "type": region_type,
            "strand": {1: "+", -1: "-"}.get(part.strand, "+"),
        }
        if number_parts:
            region["exon_number"] = number
        regions.append(region)
    return regions


def _genbank_introns(location) -> set[tuple[int, int]]:
    """Returns the gaps between the parts of a GenBank location as (start, end) pairs."""
    parts = sorted(location.parts, key=lambda part: part.start)
    return {(int(a.end), int(b.start)) for a, b in zip(parts, parts[1:])}


def _find_cds_transcript(cds_location, transcripts, used_transcript_ids):
    """Finds the transcript whose exon structure contains the CDS, preferring unused ones.

    GenBank CDS features have no transcript_id, so a CDS matches a transcript that spans it
    and has exactly the CDS's introns within the CDS's span.

    Caution: When transcripts differ only by UTRs, the CDS matching can be ambiguous.
    """
    cds_start, cds_end = int(cds_location.start), int(cds_location.end)
    cds_introns = _genbank_introns(cds_location)
    candidates = [
        transcript_id
        for transcript_id, location in transcripts
        if int(location.start) <= cds_start
        and cds_end <= int(location.end)
        and {
            (start, end)
            for start, end in _genbank_introns(location)
            if cds_start < start and end < cds_end
        }
        == cds_introns
    ]
    for transcript_id in candidates:
        if transcript_id not in used_transcript_ids:
            return transcript_id
    return candidates[0] if candidates else None


class RegionsLoaderGFF3(RegionsLoader):
    def __init__(self, gff3_file_path: str, gene_id_attribute: str | None, region_types: list[str] | None):
        super().__init__()
        self._gff3_file_path = gff3_file_path
        self._gene_id_attribute = gene_id_attribute
        self._region_types = region_types
        self._cache_id_str = None

    @property
    def cache_id(self):
        if self._cache_id_str is None:
            self._cache_id_str = (
                f"{_hash_file(self._gff3_file_path)}"
                f"_{_region_types_key(self._region_types)}"
                f"_{self._gene_id_attribute or GFF3FileIndex.DEFAULT_GENE_ID_ATTRIBUTE}"
            )
        return self._cache_id_str

    def _lazy_init(self):
        index_key = f"{self._gff3_file_path}_{self._gene_id_attribute}_{_region_types_key(self._region_types)}"
        self._gff3_file_index = self._get_index(index_key, lambda: GFF3FileIndex(
            self._gff3_file_path,
            gene_id_attribute=self._gene_id_attribute,
            feature_types=self._region_types,
            gene_list=self._gene_list,
            collect_gene_locations=True # TODO: handle collect_gene_location in shared indexes
        ))

    def load_gene(self, gene: GeneLocation):
        super().load_gene(gene)
        regions = defaultdict(list)  # {transcript_id: [(start, end, type), ...]}
        for feature in self._gff3_file_index.get(gene.id, default=[]):
            start = feature["start"]  # 1-based start position
            end = feature["end"]  # 1-based end position
            region = {
                "start": start,
                "end": end,
                "type": feature["type"],
                "strand": feature["strand"],
            }
            transcript_id = _get_GFF3_attribute(feature["attributes"], "transcript_id")
            if transcript_id is None:
                transcript_id = f"{gene.id}_unknown_transcript"
            regions[transcript_id].append(region)
        return regions

    @property
    def gene_locations(self):
        super().gene_locations()
        return self._gff3_file_index.gene_locations
