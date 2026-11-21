---
title: Tracks
description: The JSON format for custom tracks.
sidebar:
  order: 5
---

Tracks are additional rows below the transcripts. Each track has a name and a list of features, e.g. restriction sites, SNPs, or conservation scores.

## Schema

```ts
interface Tracks {
    [track_name: string]: Track;
}

type Track = Feature[];

interface Feature {
    start: number;
    end: number;
    opacity?: number;      // 0 to 1, default 1
    item_rgb?: string;     // any CSS color, default black
    description?: string;  // shown on hover
}
```

## Example

```json
{
    "Restriction sites": [
        {
            "start": 70270263,
            "end": 70270268,
            "item_rgb": "crimson",
            "description": "EcoRI"
        }
    ],
    "Conservation": [
        { "start": 70270100, "end": 70270400, "opacity": 0.8 }
    ]
}
```
