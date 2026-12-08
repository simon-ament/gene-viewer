---
title: RegionsLoader
description: Write your own loader for genomic regions.
sidebar:
  order: 3
---

A regions loader provides two things for each gene: its **location** on the genome and its **regions** (exons, introns, …) grouped by transcript. The built-in loaders cover GTF and ODT Fasta files (see [Loading data](/python/gene-viewer#regions)). For other formats, write a subclass of `RegionsLoader`.

## What every loader needs

All loaders (regions, [sequences](/python/sequences-loader), and [tracks](/python/track-loader)) share the same basic structure:

- `cache_id` (property): A string that identifies the loaded data. It must change whenever the output would change, e.g. a hash of the input file plus all settings. [`save`](/python/gene-viewer#savedir) uses it to reuse cached data, so two loaders with the same `cache_id` must return the same data.
- `_lazy_init()` (optional): Expensive setup such as reading or indexing a file. It runs once, right before the first gene is loaded.
- `load_gene(gene)`: Returns the data for one gene. Call `super().load_gene(gene)` first, so `_lazy_init` runs.

`gene` is a `GeneLocation` with the fields `id`, `seq_id` (e.g. chromosome), `start`, `end` (1-based, inclusive), and `strand` (`"+"` or `"-"`).

## Regions-specific parts

- `gene_locations` (property): Returns `{seq_id: [GeneLocation, ...]}` with the genes of each sequence **sorted by start position**. Call `super().gene_locations()` first.
- `self._gene_list`: Set by the `GeneViewer` before loading. If it is not `None`, only these genes are needed, and you can skip all others to save time.
- `load_gene(gene)` returns `{transcript_id: [region, ...]}`, where each region is a `dict` in the [Region format](/json/regions).

## Example

A loader for a simple tab-separated file with the columns `gene  transcript  chrom  start  end  strand  type`:

```py
import csv
import hashlib
from collections import defaultdict

from gene_viewer import GeneViewer
from gene_viewer.loader.regions_loader import RegionsLoader
from gene_viewer.types import GeneLocation


class RegionsLoaderTSV(RegionsLoader):
    def __init__(self, path: str):
        super().__init__()
        self._path = path

    @property
    def cache_id(self):
        with open(self._path, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()

    def _lazy_init(self):
        self._regions = defaultdict(lambda: defaultdict(list))
        self._locations = {}
        with open(self._path) as f:
            for gene, transcript, chrom, start, end, strand, type_ in csv.reader(
                f, delimiter="\t"
            ):
                if self._gene_list is not None and gene not in self._gene_list:
                    continue
                start, end = int(start), int(end)
                self._regions[gene][transcript].append(
                    {"start": start, "end": end, "type": type_, "strand": strand}
                )
                old = self._locations.get(gene)
                self._locations[gene] = GeneLocation(
                    gene,
                    chrom,
                    min(start, old.start) if old else start,
                    max(end, old.end) if old else end,
                    strand,
                )

    @property
    def gene_locations(self):
        super().gene_locations()
        by_seq = defaultdict(list)
        for location in self._locations.values():
            by_seq[location.seq_id].append(location)
        return {
            seq_id: sorted(genes, key=lambda g: g.start)
            for seq_id, genes in by_seq.items()
        }

    def load_gene(self, gene: GeneLocation):
        super().load_gene(gene)
        return self._regions.get(gene.id, {})


viewer = GeneViewer().add_regions_loader(RegionsLoaderTSV("regions.tsv"))
```
