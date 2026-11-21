---
title: SequencesLoader
description: Write your own loader for reference sequences.
sidebar:
  order: 4
---

A sequences loader provides the reference DNA sequence of each gene. The built-in loaders cover genome Fasta and ODT Fasta files (see [Loading data](/python/gene-viewer#sequences)). For other sources, write a subclass of `SequencesLoader`.

It follows the same structure as every loader (`cache_id`, `_lazy_init`, `load_gene`), described on the [RegionsLoader](/python/regions-loader#what-every-loader-needs) page.

## Sequences-specific parts

- `self._gene_locations`: Set by the `GeneViewer` before loading, as `{seq_id: [GeneLocation, ...]}` sorted by start. Gene locations come from the [regions loaders](/python/regions-loader), so a sequences source does not need to know where genes are.
- `load_gene(gene)` returns a list of `{"start": int, "sequence": str}` (see [Sequences](/json/sequences)). Several pieces are allowed, e.g. one per exon.

Sequences are positioned in plus-strand coordinates (`start` is the leftmost base). For genes on the minus strand, the built-in loaders return the complementary bases at the same positions, i.e. the bases of the gene's own strand.

## Example

A loader that reads sequences from a Python dict of whole chromosomes:

```py
import hashlib

from Bio.Seq import Seq

from gene_viewer.loader.sequences_loader import SequencesLoader
from gene_viewer.types import GeneLocation


class SequencesLoaderDict(SequencesLoader):
    def __init__(self, chromosomes: dict[str, str]):
        super().__init__()
        self._chromosomes = chromosomes

    @property
    def cache_id(self):
        h = hashlib.sha256()
        for seq_id in sorted(self._chromosomes):
            h.update(seq_id.encode() + self._chromosomes[seq_id].encode())
        return h.hexdigest()

    def load_gene(self, gene: GeneLocation):
        super().load_gene(gene)
        chromosome = self._chromosomes.get(gene.seq_id)
        if chromosome is None:
            return []
        sequence = chromosome[gene.start - 1 : gene.end]   # 1-based, inclusive
        if gene.strand == "-":
            sequence = str(Seq(sequence).complement())
        return [{"start": gene.start, "sequence": sequence}]


viewer.add_sequences_loader(SequencesLoaderDict({"chr1": "ACGT..."}))
```
