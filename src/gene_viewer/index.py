from abc import ABC, abstractmethod
from array import array
from collections import defaultdict
from pysam import FastaFile

from gene_viewer.helpers import _binary_search_gene_locations, _merge_gene_locations
from gene_viewer.parser import (
    _decode_optional,
    _get_GFF3_attribute_bytes,
    _get_GTF_attribute_bytes,
    _parse_BED_line,
    _parse_genbank_features,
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
    def __init__(
        self,
        file_path,
        gene_id_attribute: str,
        feature_types: list[str] | None = None,
        gene_list: set[str] | None = None,
        collect_gene_locations: bool = False,
    ):
        super().__init__(file_path, gene_list, collect_gene_locations)
        # bytes, so the type column can be compared without decoding it
        self._feature_types = (
            None if feature_types is None else {t.encode() for t in feature_types}
        )
        self._gene_id_attribute = gene_id_attribute

    def _build_index(self):
        index = {}
        gene_id_attribute = self._gene_id_attribute.encode()
        inferred_gene_locations = {}
        explicit_gene_locations = {}
        for offset, line in _lines_with_offsets(self._file):
            if line.startswith((b"#", b"track", b"browser")):
                continue
            fields = _split_feature_line(line, "GTF")
            raw_gene_id = _get_GTF_attribute_bytes(fields[8], gene_id_attribute)
            if not raw_gene_id:
                continue
            gene_id = raw_gene_id.decode()
            if self._gene_list is not None and gene_id not in self._gene_list:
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
            strand = _decode_optional(fields[6])

            if fields[2] == b"gene":
                explicit_gene_locations[gene_id] = GeneLocation(
                    id=gene_id,
                    seq_id=seq_id,
                    start=start,
                    end=end,
                    strand=strand,
                )
                continue

            # non-gene feature, use to infer gene locations (newest will override older ones)
            gene_location = inferred_gene_locations.setdefault(
                gene_id,
                {
                    "seq_id": seq_id,
                    "start": start,
                    "end": end,
                    "strand": strand or "+",  # could be intron without a strand
                },
            )
            gene_location["seq_id"] = seq_id
            gene_location["start"] = min(gene_location["start"], start)
            gene_location["end"] = max(gene_location["end"], end)
            if strand is not None:
                gene_location["strand"] = strand

        if self._collect_gene_locations:
            self._gene_locations = _merge_gene_locations(
                explicit_gene_locations, inferred_gene_locations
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
        inferred_gene_locations = {}
        explicit_gene_locations = {}
        for offset, line in _lines_with_offsets(self._file):
            if not line.startswith(b">"):
                continue  # sequence lines are not needed for the index
            region_name, additional_info, coordinates = _parse_ODT_fasta_header(
                line.decode().strip()
            )
            gene_id = region_name.lstrip(">")
            if not gene_id or (
                self._gene_list is not None and gene_id not in self._gene_list
            ):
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
                explicit_gene_locations[gene_id] = GeneLocation(
                    id=gene_id,
                    seq_id=seq_id,
                    start=start,
                    end=end,
                    strand=strand,
                )
                continue

            # non-gene feature, use to infer gene locations
            gene_location = inferred_gene_locations.setdefault(
                gene_id,
                {
                    "seq_id": seq_id,
                    "start": start,
                    "end": end,
                    "strand": strand
                    if strand not in (None, ".")
                    else "+",  # could be intron without a strand
                },
            )
            gene_location["seq_id"] = seq_id
            gene_location["start"] = min(gene_location["start"], start)
            gene_location["end"] = max(gene_location["end"], end)
            if strand not in (None, "."):
                gene_location["strand"] = strand

        if self._collect_gene_locations:
            self._gene_locations = _merge_gene_locations(
                explicit_gene_locations, inferred_gene_locations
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
                line = _read_line(self._file)
                if not line or line.startswith(">"):
                    break
                sequence_lines.append(line.strip())
            sequences.append((header, "".join(sequence_lines)))
        return sequences


# key: gene ID, return: list of features
class GFF3FileIndex(GeneAwareFileIndex):
    # feature types that are the root of a gene's feature hierarchy
    GENE_TYPES = {"gene", "ncRNA_gene", "pseudogene"}

    def _build_index(self):
        def _is_wanted(gene_id):
            return self._gene_list is None or gene_id in self._gene_list

        # 1. Read the GFF3 file line by line, record offset, ID and parents
        records = []  # (offset, ID or None, parent IDs) per feature line
        parents_by_id = defaultdict(set)  # an ID may span several lines, e.g. CDS
        gene_ids = set()
        for offset, line in _lines_with_offsets(self._file):
            if line.startswith(b"##FASTA"):
                break  # the rest of the file is sequence data
            if line.startswith(b"#") or not line.strip():
                continue

            fields = _split_feature_line(line, "GFF3")
            raw_id = _get_GFF3_attribute_bytes(fields[8], b"ID")
            id = raw_id.decode() if raw_id is not None else None
            parents = _get_GFF3_attribute_bytes(fields[8], b"Parent")
            parent_ids = parents.decode().split(",") if parents else []
            records.append((offset, id, parent_ids))

            # features without an ID cannot be referenced, so they are leaves
            if id is None:
                continue
            parents_by_id[id].update(parent_ids)

            if fields[2].decode() in self.GENE_TYPES:
                gene_ids.add(id)
                if self._collect_gene_locations and _is_wanted(id):
                    self._gene_locations[id].append(
                        GeneLocation(
                            id=id,
                            seq_id=fields[0].decode(),
                            start=int(fields[3]),
                            end=int(fields[4]),
                            strand=_decode_optional(fields[6]),
                        )
                    )

        # 2. Resolve every record to the genes above it, memoizing results per ID
        gene_ids_by_id = {}

        def _find_gene_ids(id):
            if id in gene_ids:
                return {id}
            if id not in gene_ids_by_id:
                gene_ids_by_id[id] = set()  # placeholder, breaks Parent cycles
                gene_ids_by_id[id] = _find_gene_ids_of_parents(
                    parents_by_id.get(id, ())
                )
            return gene_ids_by_id[id]

        def _find_gene_ids_of_parents(parent_ids):
            return set().union(*(_find_gene_ids(parent) for parent in parent_ids))

        index = defaultdict(list)
        for offset, id, parent_ids in records:
            if id is None:
                record_gene_ids = _find_gene_ids_of_parents(parent_ids)
            else:
                record_gene_ids = _find_gene_ids(id)
            for gene_id in record_gene_ids:
                if _is_wanted(gene_id):
                    index[gene_id].append(offset)

        return dict(index)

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


# key: gene ID, return: (sequence, list of features)
class GenBankFileIndex(GeneAwareFileIndex):
    def _build_index(self):
        index = {}

        for feature, sequence, sequence_id in _parse_genbank_features(self._file_path):
            gene_id = feature.qualifiers.get("gene", [None])[0]
            if not gene_id or (
                self._gene_list is not None and gene_id not in self._gene_list
            ):
                continue
            if gene_id not in index:
                index[gene_id] = ([], None)  # (features, sequence)
            index[gene_id][0].append(feature)  # append feature to the list of features
            if sequence:
                # TODO: use gene_locations to determine sequence boundaries and extract the correct sequence for the gene
                index[gene_id] = (
                    index[gene_id][0],
                    sequence,
                )  # set the sequence

            if feature.type == "gene" and self._collect_gene_locations:
                start = int(feature.location.start) + 1  # convert to 1-based
                end = int(feature.location.end)
                strand = "+" if feature.location.strand == 1 else "-"
                self._gene_locations[gene_id].append(
                    GeneLocation(
                        id=gene_id,
                        seq_id=sequence_id,
                        start=start,
                        end=end,
                        strand=strand,
                    )
                )

        return index

    def get(self, key, default=None):
        super().get(key)  # Ensure the index is built
        if key not in self._index:
            return default
        features, sequence = self._index[key]
        return features, sequence


def _lines_with_offsets(file):
    """Yields (byte offset, undecoded line) for every line of a binary file."""
    offset = 0
    for line in file:
        yield offset, line
        offset += len(line)


def _read_line_at(file, offset):
    """Reads a line from a binary file at a given byte offset."""
    file.seek(offset)
    raw_line = file.readline()
    return raw_line.decode("utf-8")


def _read_line(file):
    """Reads a line from a binary file at the current position."""
    raw_line = file.readline()
    return raw_line.decode("utf-8")
