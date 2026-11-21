---
title: ProbesLoader
description: How probes are added to a GeneViewer.
sidebar:
  order: 6
---

Probes are added one by one with [`add_probe`](/python/gene-viewer#probes). Internally, every `GeneViewer` collects them in a built-in `ProbesLoader`. Custom probe loaders are currently not supported.

```py
for row in my_probe_table:
    viewer.add_probe(
        gene_id=row["gene"],
        probeset_id=row["set"],
        probe={
            "id": row["id"],
            "start": row["start"],
            "end": row["end"],
            "transcript_ids": row["transcripts"],
            "locations": None,
            "metadata": {"Tm": str(row["tm"])},
        },
    )
```

- `gene_id`: Must match a gene ID from the [regions loaders](/python/regions-loader).
- `probeset_id`: Name of the probe set. Probes with the same name form one set, and users can choose which sets to display.
- `probe`: A `dict` in the [Probe format](/json/probes).

Probes also decide **which genes are saved**: by default, [`save`](/python/gene-viewer#savedir) only includes genes that have at least one probe. See [`genes_without_probes`](/python/gene-viewer#creating-a-geneviewer).
