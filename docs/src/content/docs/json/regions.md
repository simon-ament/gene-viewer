---
title: Regions
description: The JSON format for exons, introns, and other genomic regions.
sidebar:
  order: 2
---

Regions describe the structure of a gene, such as exons, introns, and UTRs. They are grouped by transcript, and each transcript is shown as one row.

## Schema

```ts
interface Regions {
    [transcript_id: string]: Region[];
}

interface Region {
    start: number;
    end: number;
    type: string;          // e.g. "exon", "intron", "CDS"
    strand?: "+" | "-";
    exon_number?: number;  // shown on hover
    description?: string;  // shown on hover
}
```

`type` decides the color and legend label of a region. Introns are drawn as thin lines, all other types as boxes. Unknown types are shown in gray, and colors can be changed with [`regionMap`](/web-component/gene-viewer#properties).

Use the transcript ID `"unknown"` for regions that do not belong to a known transcript. That row is shown without a label.

## Example

```json
{
    "NM_001605.3": [
        { "start": 70289421, "end": 70289506, "type": "exon", "strand": "-", "exon_number": 1 },
        { "start": 70287001, "end": 70289420, "type": "intron", "strand": "-" }
    ]
}
```
