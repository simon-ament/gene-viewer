---
title: Probes
description: The JSON format for probes and probe sets.
sidebar:
  order: 4
---

Probes are short sequences that bind to a gene, such as oligonucleotides for FISH experiments. They are grouped into probe sets, e.g. the results of different probe design runs. Users can compare several probe sets side by side.

## Schema

```ts
interface Probes {
    [probeset_id: string]: Probe[];
}

interface Probe {
    id: string;                  // unique, used for selection
    start: number;
    end: number;
    transcript_ids: string[];    // transcripts the probe binds to
    locations: { start: number; end: number }[] | null;
    description?: string;
    metadata?: { [key: string]: string };
}
```

- `transcript_ids`: Hovering a probe lists these transcripts. Hovering a transcript lists the probes that bind to it.
- `locations`: The parts of the gene the probe actually binds to. Use this for probes that span an exon–exon junction and therefore bind to two separate pieces. Use `null` if the probe binds to the whole range from `start` to `end`.
- `metadata`: Any additional information, e.g. GC content or melting temperature. It is not shown in the visualization, but passed to your application in the [`geneChanged`](/web-component/gene-viewer#events) event.

## Example

```json
{
    "Probe set 1": [
        {
            "id": "AARS1::12425",
            "start": 70270263,
            "end": 70270290,
            "transcript_ids": ["NM_001605.3", "XM_047433666.1"],
            "locations": null,
            "metadata": {
                "GC_content": "57.14",
                "Tm": "67.46"
            }
        }
    ]
}
```
