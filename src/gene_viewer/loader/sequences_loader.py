from gene_viewer.parser import _parse_ODT_fasta_header
from Bio.Seq import Seq

from gene_viewer.helpers import _hash_file, _region_types_key
from gene_viewer.index import FastaFileIndex, ODTFastaFileIndex, GenbankFileIndex
from gene_viewer.types import GeneLocation

from .loader import Loader


class SequencesLoader(Loader):
    def __init__(self):
        super().__init__()
        self._gene_locations = None

    def set_gene_locations(self, gene_locations: dict[str, list[GeneLocation]]):
        self._gene_locations = gene_locations


class SequencesLoaderFasta(SequencesLoader):
    def __init__(self, fasta_file_path: str):
        super().__init__()
        self._fasta_file_path = fasta_file_path
        self._fasta_file_index = None  # will be initialized lazily
        self._cache_id_str = None

    @property
    def cache_id(self):
        if self._cache_id_str is None:
            self._cache_id_str = f"{_hash_file(self._fasta_file_path)}"
        return self._cache_id_str

    def _lazy_init(self):
        index_key = f"{self._fasta_file_path}"
        self._fasta_file_index = self._get_index(index_key, lambda: FastaFileIndex(self._fasta_file_path))

    def load_gene(self, gene: GeneLocation):
        super().load_gene(gene)
        sequences = []
        sequence = self._fasta_file_index.get(gene.seq_id, gene.start, gene.end)
        if not sequence:
            return sequences
        if gene.strand == "-":
            sequence = str(Seq(sequence).complement())
        if sequence:
            start = gene.start  # 1-based start position
            sequences.append({"start": start, "sequence": sequence})

        return sequences


class SequencesLoaderODTFasta(SequencesLoader):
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
        if not self._gene_locations:
            raise ValueError("Gene locations must be set before loading sequences.")
        gene_list = [
            gene.id for genes in self._gene_locations.values() for gene in genes
        ]
        index_key = f"{self._odt_fasta_file_path}_{_region_types_key(self._region_types)}"
        self._odt_fasta_file_index = self._get_index(index_key, lambda: ODTFastaFileIndex(
            self._odt_fasta_file_path,
            feature_types=self._region_types or None,  # [] keeps all types
            gene_list=set(gene_list),
        ))

    def load_gene(self, gene: GeneLocation):
        super().load_gene(gene)
        sequences = []
        for header, sequence in self._odt_fasta_file_index.get(gene.id, default=[]):
            _, _, coordinates = _parse_ODT_fasta_header(header)
            if gene.strand == "-":
                sequence = sequence[
                    ::-1
                ]  # is reverse complement already, just reverse it
            start = coordinates["start"][0]  # 1-based start position
            sequences.append({"start": start, "sequence": sequence})
        return deduplicate_sequences(sequences)


def deduplicate_sequences(sequences):
    # deduplicate sequences by removing sequences fully contained within other sequences and merging overlapping sequences
    sorted_sequences = sorted(sequences, key=lambda x: (x["start"], len(x["sequence"])))
    deduplicated_sequences = []
    last_end = -1
    for seq in sorted_sequences:
        seq_start = seq["start"]
        seq_end = seq_start + len(seq["sequence"]) - 1
        if seq_start > last_end:
            deduplicated_sequences.append(seq)
            last_end = seq_end
        elif seq_end > last_end:
            # merge overlapping sequences
            merged_sequence = (
                deduplicated_sequences[-1]["sequence"]
                + seq["sequence"][last_end - seq_start + 1 :]
            )
            deduplicated_sequences[-1]["sequence"] = merged_sequence
            last_end = seq_end
        # else: fully contained sequence, skip it

    return deduplicated_sequences

class SequencesLoaderGenbank(SequencesLoader):
    def __init__(self, genbank_file_path: str, region_types: list[str] | None):
        super().__init__()
        self._genbank_file_path = genbank_file_path
        self._region_types = region_types
        self._cache_id_str = None

    @property
    def cache_id(self):
        if self._cache_id_str is None:
            self._cache_id_str = f"{_hash_file(self._genbank_file_path)}"
        return self._cache_id_str

    def _lazy_init(self):
        if not self._gene_locations:
            raise ValueError("Gene locations must be set before loading sequences.")
        index_key = f"{self._genbank_file_path}_{_region_types_key(self._region_types)}"
        self._genbank_file_index = self._get_index(index_key, lambda: GenbankFileIndex(
            self._genbank_file_path,
            region_types=self._region_types,
            gene_list=set(
                gene.id for genes in self._gene_locations.values() for gene in genes
            ),
        ))

    def load_gene(self, gene: GeneLocation):
        super().load_gene(gene)
        sequence, _ = self._genbank_file_index.get(gene.id, default=(None, []))
        if not sequence:
            return []
        if gene.strand == "-":
            sequence = str(Seq(sequence).complement())
        start = gene.start  # 1-based start position
        return [{"start": start, "sequence": sequence}]
