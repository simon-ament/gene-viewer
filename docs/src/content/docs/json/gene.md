---
title: Gene
description: The JSON format describing one gene visualization.
sidebar:
  order: 1
---

Each gene visualization is a single JSON object. It is what [`GeneViewerServer.serve`](/python/gene-viewer-server) returns as `gene`, what [`save_raw`](/python/gene-viewer#save_rawdir) writes to `<dir>/visualizations/<viewer_id>/<gene_id>.json`, and what [`<gene-viewer-custom />`](/web-component/gene-viewer-custom) accepts.

You only need this format if you create or read the files yourself. The [`GeneViewer`](/python/gene-viewer) creates it for you.

## Coordinates

All positions (`start`, `end`) are **1-based and inclusive**, as in GTF files and genome browsers: a region with `start: 10` and `end: 12` covers three bases. Positions always refer to the plus strand, also for genes on the minus strand.

## Schema

```ts
interface Gene {
    id: string;              // gene ID, e.g. "AARS1"
    seq_id: string;          // sequence the gene is on, e.g. a chromosome
    start: number;
    end: number;
    strand: "+" | "-";

    species: string | null;
    source: string | null;   // e.g. annotation release

    regions: Regions;        // exons, introns, … per transcript
    sequences: Sequences;    // reference sequence
    probes: Probes;          // probes per probe set
    tracks: Tracks;          // custom tracks
}
```

See [Regions](/json/regions), [Sequences](/json/sequences), [Probes](/json/probes), and [Tracks](/json/tracks) for the nested formats. All four must be present, but may be empty (`{}` or `[]`).

## Example

```json
{
    "id": "AARS1",
    "seq_id": "NC_000016.10",
    "start": 70252358,
    "end": 70289506,
    "strand": "-",
    "species": "Homo sapiens",
    "source": "NCBI",
    "regions": { "NM_001605.3": [ ... ] },
    "sequences": [ ... ],
    "probes": { "Probe set 1": [ ... ] },
    "tracks": { "Restriction sites": [ ... ] }
}
```
