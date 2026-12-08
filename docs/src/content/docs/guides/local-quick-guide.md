---
title: Local Exploration
description: Plot genes directly inside a Jupyter notebook.
sidebar:
  order: 1
---

The quickest way to look at a gene is to plot it inside a [Jupyter](https://jupyter.org/) notebook. No web server is required, and the plot also works offline.

## Installation

```bash
pip install gene_viewer ipython
```

## Plotting a gene

1. Create a [`GeneViewer`](/python/gene-viewer).
2. Add a **regions** source (GTF or Oligo Designer Toolsuite Fasta). It tells the viewer where each gene is located and which exons and introns it has.
3. Optionally add sequences, probes, custom tracks, and processors.
4. Call `plot` with a gene ID.

```py
from gene_viewer import GeneViewer

viewer = GeneViewer(species="Homo sapiens", source="NCBI")

(
    viewer.load_regions_GTF("data/annotation.gtf")  # exons and introns per transcript
    .load_sequences_Fasta("data/genome.fna")  # reference sequence
    .load_track_BED("data/sites.bed", track_name="Restriction sites")
    .add_probe(
        "AARS1",
        "Probe set 1",
        {
            "id": "AARS1::1",
            "start": 70270263,
            "end": 70270290,
            "transcript_ids": ["NM_001605.3"],
            "locations": None,
        },
    )
)

viewer.plot("AARS1")
```

Every `load_*`, `add_*`, and processor method returns the viewer itself, so calls can be chained as shown above.

## Interacting with the plot

- **Zoom and pan** with the mouse wheel and by dragging. Once zoomed in far enough, individual bases are shown.
- **Hover** over regions, transcripts, probes, and track features to see details.
- **Click** a probe to select it and zoom in on it. Click a probe set label to select all of its probes. Click empty space to clear the selection.
- **Export** the current view as an SVG file with the button in the top right.

:::note
A `GeneViewer` that has been used for plotting cannot be used for [saving](/python/gene-viewer#saving-visualizations), and the reverse is also true. Call `viewer.reset()` in between, or create a separate `GeneViewer`.
:::
