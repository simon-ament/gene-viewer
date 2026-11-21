---
title: Sequences
description: The JSON format for reference sequences.
sidebar:
  order: 3
---

Sequences contain the reference bases of a gene. They are shown once the user zooms in far enough. The sequence may be split into several pieces, e.g. one per exon, and gaps are allowed.

## Schema

```ts
type Sequences = Sequence[];

interface Sequence {
    start: number;     // position of the first base
    sequence: string;  // one character per base
}
```

A piece covers the positions `start` to `start + sequence.length - 1`. Bases are always listed from left to right (increasing position). For genes on the minus strand, they are usually the bases of the minus strand, i.e. the complement of the reference genome.

## Example

```json
[
    { "start": 70289421, "sequence": "GAGAGGATCCCAGCGGCAGGGGTCGAGGAGG" },
    { "start": 70270263, "sequence": "TGTCTATGGTCAGCAAGGTCCGGGTAGG" }
]
```
