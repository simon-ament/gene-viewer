---
title: TrackLoader
description: Write your own loader for custom tracks.
sidebar:
  order: 5
---

A track loader provides the features of one custom track, such as restriction sites, SNPs, or conservation scores. The built-in loaders cover BED and GTF files (see [Loading data](/python/gene-viewer#tracks)). For other sources, write a subclass of `TrackLoader`.

It follows the same structure as every loader (`cache_id`, `_lazy_init`, `load_gene`), described on the [RegionsLoader](/python/regions-loader#what-every-loader-needs) page.

## Track-specific parts

- `self._gene_locations`: Set by the `GeneViewer` before loading, as `{seq_id: [GeneLocation, ...]}` sorted by start. Use it to find the features that overlap a gene.
- `load_gene(gene)` returns a list of features in the [Feature format](/json/tracks): `start`, `end`, and optionally `opacity` (0–1), `item_rgb` (any CSS color, e.g. `"red"` or `"rgb(255,0,0)"`), and `description` (shown on hover).

The track name is not part of the loader. It is given when adding the loader, so one loader class can be used for several tracks.

## Example

A track that marks every occurrence of a short motif in the gene's sequence:

```py
import hashlib
import re

from gene_viewer.loader.track_loader import TrackLoader
from gene_viewer.types import GeneLocation


class MotifTrackLoader(TrackLoader):
    def __init__(self, chromosomes: dict[str, str], motif: str):
        super().__init__()
        self._chromosomes = chromosomes
        self._motif = motif

    @property
    def cache_id(self):
        return hashlib.sha256(
            f"{self._motif}:{sorted(self._chromosomes)}".encode()
        ).hexdigest()

    def load_gene(self, gene: GeneLocation):
        super().load_gene(gene)
        sequence = self._chromosomes.get(gene.seq_id, "")[gene.start - 1 : gene.end]
        return [
            {
                "start": gene.start + match.start(),
                "end": gene.start + match.end() - 1,
                "item_rgb": "crimson",
                "description": f"Motif {self._motif}",
            }
            for match in re.finditer(self._motif, sequence)
        ]


viewer.add_track_loader(
    MotifTrackLoader(chromosomes, "GAATTC"), track_name="EcoRI sites"
)
```
