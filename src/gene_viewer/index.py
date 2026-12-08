from abc import ABC, abstractmethod
from array import array
from collections import defaultdict

from gene_viewer.helpers import _binary_search_gene_locations, _merge_gene_locations
from gene_viewer.parser import (
    _get_GFF3_attribute,
    _get_GTF_attribute,
    _parse_BED_line,
    _parse_genbank_features,
    _parse_GFF3_line,
    _parse_GTF_line,
    _parse_ODT_Fasta_header,
)
from gene_viewer.types import GeneLocation


class FileIndex(ABC):
    def __init__(self, file_path, gene_locations: dict[str, list[GeneLocation]]):
        self._file_path = file_path
        self._file = open(file_path, "r")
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
        gene_list: list[str] | None = None,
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
    def _build_index(self):
        index = {}
        position = 0  # 0-based position of the first character in the file
        seq_len_counter = 0
        next_gene_index = 0
        for line in self._file:
            if line.startswith(">"):
                seq_id = (
                    line[1:].strip().split()[0]
                )  # Use the first word after '>' as the seq_id
                seq_len_counter = 0
                next_gene_index = 0
                sorted_genes = self._gene_locations.get(
                    seq_id, []
                )  # already sorted by start position
                next_gene = sorted_genes[next_gene_index] if sorted_genes else None
            else:
                while (
                    next_gene
                    and seq_len_counter + len(line.strip()) > next_gene.start - 1
                ):
                    index[next_gene.id] = (
                        position + (next_gene.start - 1 - seq_len_counter),
                        next_gene.end - next_gene.start + 1,
                    )  # position and length
                    next_gene_index += 1
                    next_gene = (
                        sorted_genes[next_gene_index]
                        if next_gene_index < len(sorted_genes)
                        else None
                    )
                seq_len_counter += len(line.strip())
            position += len(line)
        return index

    def get(self, key, default=None):
        super().get(key)  # Ensure the index is built
        if key not in self._index:
            return default
        (position, length) = self._index[key]
        self._file.seek(position)
        seq = ""
        # read the sequence line by line and ignore any newline characters
        while len(seq) < length:
            line = self._file.readline()
            if not line or line.startswith(">"):
                break
            line = line.strip()
            if len(seq) + len(line) > length:
                seq += line[: length - len(seq)]
            else:
                seq += line.strip()
        return seq


# key: gene ID, return: list of features
class BEDFileIndex(FileIndex):
    def _build_index(self):
        index = {}
        position = 0
        for line in self._file:
            if line.startswith(("#", "track", "browser")):
                position += len(line)
                continue

            feature = _parse_BED_line(line)
            start = feature["chromStart"] + 1  # 0-based -> 1-based start position
            end = feature["chromEnd"]
            # find genes from self._gene_locations that overlaps with the feature
            # use binary search to find the first gene that overlaps with the feature (self._gene_locations is sorted by start position)
            gene_locations = self._gene_locations.get(feature["chrom"], [])
            first_gene_index = _binary_search_gene_locations(gene_locations, start, end)
            if first_gene_index is not None:
                for gene_location in gene_locations[first_gene_index:]:
                    if gene_location.start > end:
                        break
                    if gene_location.end >= start:
                        if gene_location.id not in index:
                            index[gene_location.id] = []
                        index[gene_location.id].append(position)

            position += len(line)
        return index

    def get(self, key, default=None):
        super().get(key)  # Ensure the index is built
        if key not in self._index:
            return default
        positions = self._index[key]
        features = []
        for pos in positions:
            self._file.seek(pos)
            line = self._file.readline().strip()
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
        gene_list: list[str] | None = None,
        collect_gene_locations: bool = False,
    ):
        super().__init__(file_path, gene_list, collect_gene_locations)
        self._gene_id_attribute = gene_id_attribute

    def _build_index(self):
        index = {}
        position = 0
        inferred_gene_locations = {}
        explicit_gene_locations = {}
        for line in self._file:
            if line.startswith(("#", "track", "browser")):
                position += len(line)
                continue
            feature = _parse_GTF_line(line)
            gene_id = _get_GTF_attribute(feature["attributes"], self._gene_id_attribute)
            if not gene_id or (
                self._gene_list is not None and gene_id not in self._gene_list
            ):
                position += len(line)
                continue

            if gene_id not in index:
                index[gene_id] = array("Q")
            index[gene_id].append(position)
            position += len(line)

            if not self._collect_gene_locations:
                continue

            feature_type = feature["feature"]
            start = feature["start"]  # 1-based start position
            end = feature["end"]
            strand = feature["strand"]

            if feature_type == "gene":
                explicit_gene_locations[gene_id] = GeneLocation(
                    id=gene_id,
                    seq_id=feature["seqname"],
                    start=start,
                    end=end,
                    strand=strand,
                )
                continue

            # non-gene feature, use to infer gene locations (newest will override older ones)
            gene_location = inferred_gene_locations.setdefault(
                gene_id,
                {
                    "seq_id": feature["seqname"],
                    "start": start,
                    "end": end,
                    "strand": strand
                    if strand != "."
                    else "+",  # could be intron without a strand
                },
            )
            gene_location["seq_id"] = feature["seqname"]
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
        features = []
        for pos in positions:
            self._file.seek(pos)
            line = self._file.readline().strip()
            feature = _parse_GTF_line(line)
            features.append(feature)
        return features


# key: gene ID, return: list of (header, sequence)
class ODTFastaFileIndex(GeneAwareFileIndex):
    def _build_index(self):
        index = {}
        position = 0
        inferred_gene_locations = {}
        explicit_gene_locations = {}
        for line in self._file:
            if line.startswith(">"):
                region_name, additional_info, coordinates = _parse_ODT_Fasta_header(
                    line.strip()
                )
                gene_id = region_name.lstrip(">")
                if not gene_id or (
                    self._gene_list is not None and gene_id not in self._gene_list
                ):
                    position += len(line)
                    continue
                if gene_id not in index:
                    index[gene_id] = []
                index[gene_id].append(position)

                if not self._collect_gene_locations:
                    position += len(line)
                    continue

                seq_id = coordinates["chromosome"][0]
                start = int(coordinates["start"][0])
                end = int(coordinates["end"][0])
                strand = coordinates["strand"][0]
                region_type = additional_info.get("regiontype", ["unknown"])[0]

                if region_type == "gene":
                    explicit_gene_locations[gene_id] = GeneLocation(
                        id=gene_id,
                        seq_id=seq_id,
                        start=start,
                        end=end,
                        strand=strand,
                    )
                    position += len(line)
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
            position += len(line)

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
            self._file.seek(pos)
            header = self._file.readline().strip()
            sequence_lines = []
            while True:
                line = self._file.readline()
                if not line or line.startswith(">"):
                    break
                sequence_lines.append(line.strip())
            sequences.append((header, "".join(sequence_lines)))
        return sequences


# key: gene ID, return: list of features
class GFF3FileIndex(GeneAwareFileIndex):
    def _build_index(self):
        # Algorithm
        # 1. Read the GFF3 file line by line, record offset, ID and parents
        with open(self._file_path, "r") as f:
            position = 0
            records = []
            parent_by_id = defaultdict(set)
            types_by_id = {}

            for line in f:
                if line.startswith("#"):
                    position += len(line)
                    continue
                feature = _parse_GFF3_line(line)
                id = _get_GFF3_attribute(feature["attributes"], "ID")
                parent_id = _get_GFF3_attribute(feature["attributes"], "Parent")
                type = feature["type"]
                if parent_id:
                    parent_by_id[id].add(parent_id)
                types_by_id[id] = type
                records.append((position, id))
                position += len(line)

                if self._collect_gene_locations and type == "gene":
                    gene_id = id
                    seq_id = feature["seqid"]
                    start = feature["start"]
                    end = feature["end"]
                    strand = feature["strand"]
                    self._gene_locations[gene_id].append(
                        GeneLocation(
                            id=gene_id,
                            seq_id=seq_id,
                            start=start,
                            end=end,
                            strand=strand,
                        )
                    )

        # 2. For every record, find the gene ID by traversing the parent_by_id dictionary, shorten the paths for future lookups, and build the index
        def _find_gene_id(id):
            if id not in parent_by_id:
                return None
            if types_by_id[id] == "gene":
                return id
            parents = parent_by_id[id]
            for parent in parents:
                gene_id = _find_gene_id(parent)
                if gene_id:
                    # shorten the path for future lookups
                    parent_by_id[id] = {gene_id}
                    return gene_id
            return None

        gene_index = {}
        for offset, id in records:
            gene_id = _find_gene_id(id)
            if gene_id:
                if gene_id not in gene_index:
                    gene_index[gene_id] = []
                gene_index[gene_id].append(offset)

        return gene_index

    def get(self, key, default=None):
        super().get(key)  # Ensure the index is built
        if key not in self._index:
            return default
        positions = self._index[key]
        features = []
        for pos in positions:
            self._file.seek(pos)
            line = self._file.readline().strip()
            feature = _parse_GFF3_line(
                line
            )  # GFF3 is similar to GTF, so we can reuse the parser
            features.append(feature)
        return features


# key: gene ID, return: (sequence, list of features)
class GenBankFileIndex(GeneAwareFileIndex):
    def _build_index(self):
        index = {}

        for feature, sequence in _parse_genbank_features(self._file_path):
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
                seq_id = (
                    feature.location.parts[0].ref if feature.location.parts else None
                )
                start = int(feature.location.start) + 1  # convert to 1-based
                end = int(feature.location.end)
                strand = "+" if feature.location.strand == 1 else "-"
                self._gene_locations[gene_id].append(
                    GeneLocation(
                        id=gene_id,
                        seq_id=seq_id,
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
