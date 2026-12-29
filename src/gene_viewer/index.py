import mmap
from abc import ABC, abstractmethod
from array import array
from collections import defaultdict
from dataclasses import dataclass, field
from Bio.SeqFeature import Location
from pysam import FastaFile

from gene_viewer.helpers import (
    _binary_search_gene_locations,
    _extend_inferred_bounds,
    _normalize_strand,
    _merge_gene_locations, _lines_with_offsets, _read_line_at, _is_wanted,
)
from gene_viewer.parser import (
    _get_GFF3_attribute_bytes,
    _get_GTF_attribute_bytes,
    _parse_BED_line,
    GenbankSequenceLayout,
    _parse_genbank_feature,
    _read_genbank_sequence,
    _scan_genbank_records,
    _parse_GFF3_line,
    _parse_GTF_line,
    _parse_ODT_fasta_header,
    _split_feature_line,
)
from gene_viewer.types import GeneLocation


class FileIndex(ABC):
    def __init__(self, file_path, gene_locations: dict[str, list[GeneLocation]]):
        self._file_path = file_path
        self._file = open(
            file_path, "rb"
        )  # open in binary mode to avoid issues with offsets
        self._index = None
        self._gene_locations = gene_locations

    @abstractmethod
    def _build_index(self):
        # use self._gene_locations to build the index
        pass

    @abstractmethod
    def get(self, key):
        if self._index is None:
            self._index = self._build_index()

    def keys(self):
        if self._index is None:
            self._index = self._build_index()
        return list(self._index.keys())

    def __del__(self):
        self._file.close()


class GeneAwareFileIndex(FileIndex):
    def __init__(
        self,
        file_path,
        gene_list: set[str] | None = None,
        collect_gene_locations: bool = False,
    ):
        super().__init__(file_path, gene_locations=defaultdict(list))
        self._gene_list = gene_list
        self._collect_gene_locations = collect_gene_locations

    @abstractmethod
    def _build_index(self):
        # use self._gene_list to build the index
        # if self._collect_gene_locations is True, populate self._gene_locations
        pass

    @property
    def gene_locations(self):
        if self._index is None:
            self._index = self._build_index()
        if not self._collect_gene_locations:
            raise ValueError("Gene location collection is disabled.")
        return self._gene_locations


### Simple file indexes


# key: SeqID, return: sequence
class FastaFileIndex(FileIndex):
    def __init__(self, file_path):
        self._file_path = file_path
        self._fasta = None

    def _build_index(self):
        return FastaFile(self._file_path)

    def get(self, seq_id, start, end, default=None):
        if self._fasta is None:
            self._fasta = self._build_index()
        if seq_id not in self._fasta.references:
            return default
        # clamp end to the length of the sequence
        end = min(end, self._fasta.get_reference_length(seq_id))
        if start < 1 or end < 1 or start > end:
            return default
        # pysam uses 0-based coordinates
        return self._fasta.fetch(seq_id, start - 1, end)

    def keys(self):
        if self._fasta is None:
            self._fasta = self._build_index()
        return list(self._fasta.references)

    def __del__(self):
        if self._fasta is not None:
            self._fasta.close()


# key: gene ID, return: list of features
class BEDFileIndex(FileIndex):
    def _build_index(self):
        index = {}
        for offset, line in _lines_with_offsets(self._file):
            if line.startswith((b"#", b"track", b"browser")):
                continue

            # only the first three columns are needed for the index
            fields = line.strip().split(b"\t", 3)
            if len(fields) < 3:
                raise ValueError(
                    f"Invalid BED line: must have at least 3 fields: {line.strip()!r}"
                )
            start = int(fields[1]) + 1  # 0-based -> 1-based start position
            end = int(fields[2])
            # find genes from self._gene_locations that overlaps with the feature
            # use binary search to find the first gene that overlaps with the feature (self._gene_locations is sorted by start position)
            gene_locations = self._gene_locations.get(fields[0].decode(), [])
            first_gene_index = _binary_search_gene_locations(gene_locations, start, end)
            if first_gene_index is not None:
                for gene_location in gene_locations[first_gene_index:]:
                    if gene_location.start > end:
                        break
                    if gene_location.end >= start:
                        if gene_location.id not in index:
                            index[gene_location.id] = []
                        index[gene_location.id].append(offset)
        return index

    def get(self, key, default=None):
        super().get(key)  # Ensure the index is built
        if key not in self._index:
            return default
        positions = self._index[key]
        features = []
        for pos in positions:
            line = _read_line_at(self._file, pos)
            feature = _parse_BED_line(line)
            features.append(feature)
        return features


### Gene-aware file indexes


# key: gene ID, return: list of features
class GTFFileIndex(GeneAwareFileIndex):
    DEFAULT_GENE_ID_ATTRIBUTE = "gene_id"

    def __init__(
        self,
        file_path,
        gene_id_attribute: str | None = None,
        feature_types: list[str] | None = None,
        gene_list: set[str] | None = None,
        collect_gene_locations: bool = False,
    ):
        super().__init__(file_path, gene_list, collect_gene_locations)
        # bytes, so the type column can be compared without decoding it
        self._feature_types = (
            None if feature_types is None else {t.encode() for t in feature_types}
        )
        self._gene_id_attribute = gene_id_attribute or self.DEFAULT_GENE_ID_ATTRIBUTE

    def _build_index(self):
        index = {}
        gene_id_attribute = self._gene_id_attribute.encode()
        # seq ID -> gene ID -> GeneLocation, or [start, end, strand] while inferring
        explicit_gene_locations = defaultdict(dict)
        inferred_bounds = defaultdict(dict)
        for offset, line in _lines_with_offsets(self._file):
            if line.startswith((b"#", b"track", b"browser")):
                continue
            fields = _split_feature_line(line, "GTF")
            raw_gene_id = _get_GTF_attribute_bytes(fields[8], gene_id_attribute)
            if not raw_gene_id:
                continue
            gene_id = raw_gene_id.decode()
            if not _is_wanted(gene_id, self._gene_list):
                continue

            # filtered features are left out of the index, but still locate their gene
            if self._feature_types is None or fields[2] in self._feature_types:
                if gene_id not in index:
                    index[gene_id] = array("Q")
                index[gene_id].append(offset)

            if not self._collect_gene_locations:
                continue

            seq_id = fields[0].decode()
            start = int(fields[3])  # 1-based start position
            end = int(fields[4])
            strand = fields[6].decode()

            if fields[2] == b"gene":
                explicit_gene_locations[seq_id][gene_id] = GeneLocation(
                    id=gene_id,
                    seq_id=seq_id,
                    start=start,
                    end=end,
                    strand=_normalize_strand(strand, "+"),
                )
                continue

            # non-gene feature, use to infer gene locations
            bounds = inferred_bounds[seq_id]
            bounds[gene_id] = _extend_inferred_bounds(bounds.get(gene_id), start, end, strand)

        if self._collect_gene_locations:
            self._gene_locations = _merge_gene_locations(
                explicit_gene_locations, inferred_bounds
            )

        return index

    def get(self, key, default=None):
        super().get(key)  # Ensure the index is built
        if key not in self._index:
            return default
        positions = self._index[key]
        features = []
        for pos in positions:
            line = _read_line_at(self._file, pos)
            feature = _parse_GTF_line(line)
            features.append(feature)
        return features


# key: gene ID, return: list of (header, sequence)
class ODTFastaFileIndex(GeneAwareFileIndex):
    def __init__(
        self,
        file_path,
        feature_types: list[str] | None = None,
        gene_list: set[str] | None = None,
        collect_gene_locations: bool = False,
    ):
        super().__init__(file_path, gene_list, collect_gene_locations)
        self._feature_types = None if feature_types is None else set(feature_types)

    def _build_index(self):
        index = {}
        # seq ID -> gene ID -> GeneLocation, or [start, end, strand] while inferring
        explicit_gene_locations = defaultdict(dict)
        inferred_bounds = defaultdict(dict)
        for offset, line in _lines_with_offsets(self._file):
            if not line.startswith(b">"):
                continue  # sequence lines are not needed for the index
            region_name, additional_info, coordinates = _parse_ODT_fasta_header(
                line.decode().strip()
            )
            gene_id = region_name.lstrip(">")
            if not gene_id or not _is_wanted(gene_id, self._gene_list):
                continue

            # filtered regions are left out of the index, but still locate their gene
            region_type = additional_info.get("regiontype", ["unknown"])[0]
            if self._feature_types is None or region_type in self._feature_types:
                if gene_id not in index:
                    index[gene_id] = []
                index[gene_id].append(offset)

            if not self._collect_gene_locations:
                continue

            seq_id = coordinates["chromosome"][0]
            start = int(coordinates["start"][0])
            end = int(coordinates["end"][0])
            strand = coordinates["strand"][0]

            if region_type == "gene":
                explicit_gene_locations[seq_id][gene_id] = GeneLocation(
                    id=gene_id,
                    seq_id=seq_id,
                    start=start,
                    end=end,
                    strand=_normalize_strand(strand, "+"),
                )
                continue

            # non-gene feature, use to infer gene locations
            bounds = inferred_bounds[seq_id]
            bounds[gene_id] = _extend_inferred_bounds(bounds.get(gene_id), start, end, strand)

        if self._collect_gene_locations:
            self._gene_locations = _merge_gene_locations(
                explicit_gene_locations, inferred_bounds
            )

        return index

    def get(self, key, default=None):
        super().get(key)  # Ensure the index is built
        if key not in self._index:
            return default
        positions = self._index[key]
        sequences = []
        for pos in positions:
            line = _read_line_at(self._file, pos)
            header = line.strip()
            sequence_lines = []
            while True:
                line = _read_line_at(self._file, self._file.tell())
                if not line or line.startswith(">"):
                    break
                sequence_lines.append(line.strip())
            sequences.append((header, "".join(sequence_lines)))
        return sequences


def _find_gff3_gene_names(id, parents_by_id, gene_names_by_id):
    """Returns the names of the genes above a GFF3 ID, memoized in `gene_names_by_id`."""
    if id not in gene_names_by_id:
        gene_names_by_id[id] = set()  # placeholder, breaks Parent cycles
        gene_names_by_id[id] = _find_gff3_gene_names_of_parents(
            parents_by_id.get(id, ()), parents_by_id, gene_names_by_id
        )
    return gene_names_by_id[id]


def _find_gff3_gene_names_of_parents(parent_ids, parents_by_id, gene_names_by_id):
    """Returns the names of the genes above any of the given GFF3 parent IDs."""
    return set().union(
        *(_find_gff3_gene_names(parent, parents_by_id, gene_names_by_id) for parent in parent_ids)
    )


# key: gene ID, return: list of features
class GFF3FileIndex(GeneAwareFileIndex):
    # feature types that are the root of a gene's feature hierarchy
    GENE_TYPES = {b"gene", b"ncRNA_gene", b"pseudogene"}
    # feature types that are (almost) never a Parent, so their links are not stored
    LEAF_TYPES = {
        b"exon",
        b"CDS",
        b"intron",
        b"five_prime_UTR",
        b"three_prime_UTR",
        b"start_codon",
        b"stop_codon",
    }
    DEFAULT_GENE_ID_ATTRIBUTE = "gene"

    def __init__(
        self,
        file_path,
        gene_id_attribute: str | None = None,
        feature_types: list[str] | None = None,
        gene_list: set[str] | None = None,
        collect_gene_locations: bool = False,
    ):
        super().__init__(file_path, gene_list, collect_gene_locations)
        # bytes, so the type column can be compared without decoding it
        self._feature_types = (
            None if feature_types is None else {t.encode() for t in feature_types}
        )
        self._gene_id_attribute = gene_id_attribute or self.DEFAULT_GENE_ID_ATTRIBUTE

    def _build_index(self):
        gene_id_attribute = self._gene_id_attribute.encode()
        # IDs and parent IDs stay undecoded bytes, only gene names are decoded
        # 1. Read the GFF3 file line by line, group kept lines and record parent links
        offsets_by_id = defaultdict(lambda: array("Q"))  # kept lines that may be parents
        offsets_by_parents = defaultdict(lambda: array("Q"))  # other kept lines, by Parent
        parents_by_id = {}  # ID -> parent IDs, for lines that may be someone's parent
        gene_names_by_id = {}  # gene ID -> {gene name}, memoized for other IDs in step 2
        for offset, line in _lines_with_offsets(self._file):
            if line.startswith(b"##FASTA"):
                break  # the rest of the file is sequence data
            if line.startswith(b"#") or not line.strip():
                continue

            fields = _split_feature_line(line, "GFF3")
            type = fields[2]
            is_kept = self._feature_types is None or type in self._feature_types
            is_gene = type in self.GENE_TYPES
            is_leaf = type in self.LEAF_TYPES
            if not is_kept and not is_gene and is_leaf:
                continue  # neither indexed nor anyone's parent, e.g. filtered CDS

            attributes = fields[8]
            id = _get_GFF3_attribute_bytes(attributes, b"ID")
            parents = _get_GFF3_attribute_bytes(attributes, b"Parent")

            # features without an ID cannot be referenced, so they are leaves
            if id is None or is_leaf:
                if is_kept and parents:
                    # many lines share a Parent (e.g. exons), so it is stored once
                    offsets_by_parents[parents].append(offset)
                continue

            if is_kept:
                offsets_by_id[id].append(offset)
            # an ID may span several lines, so parents are accumulated
            parent_ids = parents.split(b",") if parents else []
            parents_by_id[id] = parents_by_id.get(id, []) + parent_ids

            if is_gene:
                # name genes by the configured attribute, fall back to their ID
                gene_name = _get_GFF3_attribute_bytes(attributes, gene_id_attribute)
                gene_name = (gene_name or id).decode()
                gene_names_by_id[id] = {gene_name}
                if self._collect_gene_locations and _is_wanted(gene_name, self._gene_list):
                    seq_id = fields[0].decode()
                    self._gene_locations[seq_id].append(
                        GeneLocation(
                            id=gene_name,
                            seq_id=seq_id,
                            start=int(fields[3]),
                            end=int(fields[4]),
                            strand=_normalize_strand(fields[6].decode(), "+"),
                        )
                    )

        if self._collect_gene_locations:
            for locations in self._gene_locations.values():
                locations.sort(key=lambda g: g.start)  # BED lookup binary-searches by start

        # 2. Resolve every group to the genes above it, memoizing results per ID
        index = defaultdict(lambda: array("Q"))

        def _add(gene_names, offsets):
            for gene_name in gene_names:
                if _is_wanted(gene_name, self._gene_list):
                    index[gene_name].extend(offsets)

        for id, offsets in offsets_by_id.items():
            _add(_find_gff3_gene_names(id, parents_by_id, gene_names_by_id), offsets)
        for parents, offsets in offsets_by_parents.items():
            gene_names = _find_gff3_gene_names_of_parents(
                parents.split(b","), parents_by_id, gene_names_by_id
            )
            _add(gene_names, offsets)

        # groups are merged per gene, so restore the file order of the lines
        return {gene_name: array("Q", sorted(offsets)) for gene_name, offsets in index.items()}

    def get(self, key, default=None):
        super().get(key)  # Ensure the index is built
        if key not in self._index:
            return default
        positions = self._index[key]
        features = []
        for pos in positions:
            line = _read_line_at(self._file, pos)
            feature = _parse_GFF3_line(
                line
            )  # GFF3 is similar to GTF, so we can reuse the parser
            features.append(feature)
        return features


_GENBANK_STRANDS = {1: "+", -1: "-"}  # Biopython strands, None or 0 are unknown


@dataclass
class _GenbankGene:
    feature_offsets: array = field(default_factory=lambda: array("Q"))
    # where the gene feature's sequence lies, read on demand in get()
    sequence_layout: GenbankSequenceLayout | None = None
    sequence_start: int = 0  # 0-based, end exclusive
    sequence_end: int = 0


# key: gene ID, return: (forward-strand sequence of the gene feature, list of features)
class GenbankFileIndex(GeneAwareFileIndex):
    def __init__(
        self,
        file_path,
        region_types: list[str] | None = None,
        gene_list: set[str] | None = None,
        collect_gene_locations: bool = False,
    ):
        super().__init__(file_path, gene_list, collect_gene_locations)
        self._region_types = region_types
        self._data = None  # memory-mapped file, features and sequences are read from it

    def _build_index(self):
        self._data = mmap.mmap(self._file.fileno(), 0, access=mmap.ACCESS_READ)
        index = {}
        for record in _scan_genbank_records(self._data):
            explicit_gene_locations = {}
            for feature in record.features:
                if feature.gene is None or not _is_wanted(feature.gene, self._gene_list):
                    continue
                gene = index.setdefault(feature.gene, _GenbankGene())
                if self._region_types is None or feature.type in self._region_types:
                    gene.feature_offsets.append(feature.offset)
                if feature.type == "gene":
                    location = Location.fromstring(feature.location)
                    gene.sequence_layout = record.sequence_layout
                    gene.sequence_start = int(location.start)
                    gene.sequence_end = int(location.end)
                    explicit_gene_locations[feature.gene] = _genbank_gene_location(
                        feature.gene, record.id, location
                    )

            if self._collect_gene_locations:
                inferred_bounds = self._infer_gene_locations(record, explicit_gene_locations)
                for seq_id, locations in _merge_gene_locations(
                    {record.id: explicit_gene_locations}, {record.id: inferred_bounds}
                ).items():
                    self._gene_locations[seq_id].extend(locations)

        return index

    def _infer_gene_locations(self, record, explicit_gene_locations):
        """Infers the bounds of a record's genes without a gene feature from their features."""
        inferred_bounds = {}
        for feature in record.features:
            gene_id = feature.gene
            if (
                gene_id is None
                or gene_id in explicit_gene_locations
                or not _is_wanted(gene_id, self._gene_list)
            ):
                continue
            location = Location.fromstring(feature.location)
            inferred_bounds[gene_id] = _extend_inferred_bounds(
                inferred_bounds.get(gene_id),
                int(location.start) + 1,  # 0-based -> 1-based
                int(location.end),
                _GENBANK_STRANDS.get(location.strand),  # unknown strands stay None
            )
        return inferred_bounds

    def get(self, key, default=None):
        super().get(key)  # Ensure the index is built
        if key not in self._index:
            return default
        gene = self._index[key]
        features = [_parse_genbank_feature(self._data, offset) for offset in gene.feature_offsets]
        sequence = None
        if gene.sequence_layout is not None:
            sequence = _read_genbank_sequence(
                self._data, gene.sequence_layout, gene.sequence_start, gene.sequence_end
            )
        return sequence, features

    def __del__(self):
        if self._data is not None:
            self._data.close()
        super().__del__()


def _genbank_gene_location(gene_id: str, seq_id: str, location) -> GeneLocation:
    """Converts a Biopython location (0-based, end exclusive) to a 1-based GeneLocation."""
    return GeneLocation(
        id=gene_id,
        seq_id=seq_id,
        start=int(location.start) + 1,
        end=int(location.end),
        strand=_normalize_strand(_GENBANK_STRANDS.get(location.strand), "+"),
    )
