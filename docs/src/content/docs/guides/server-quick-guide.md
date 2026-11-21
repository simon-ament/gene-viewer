---
title: Server Deployment
description: Pre-compute visualizations in Python and embed them in a web application.
sidebar:
  order: 2
---

To show genes in your own web application, the work is split into three steps:

1. **Generate** visualization files once, using a [`GeneViewer`](/python/gene-viewer) in Python.
2. **Serve** these files from your backend, using a [`GeneViewerServer`](/python/gene-viewer-server).
3. **Display** them in the browser, using the [`<gene-viewer />`](/web-component/gene-viewer) web component.

## Installation

```bash
pip install gene_viewer    # backend
npm install gene-viewer    # frontend
```

## 1. Generate visualizations

```py
# generate.py
from gene_viewer import GeneViewer

viewer = GeneViewer("homo_sapiens", species="Homo sapiens", source="NCBI")

viewer.load_regions_GTF("data/annotation.gtf")
viewer.load_sequences_Fasta("data/genome.fna")
for gene_id, probeset_id, probe in my_probes:   # your own probe data
    viewer.add_probe(gene_id, probeset_id, probe)

viewer.save("storage")
```

This writes one entry per gene into `storage/`. The `viewer_id` (here `"homo_sapiens"`) is what the frontend uses to request these genes later. By default, only genes that have probes are saved. See [`genes_without_probes`](/python/gene-viewer#creating-a-geneviewer) to change this.

## 2. Serve them

The web component sends requests of the form `GET <viewerServer>?viewer_id=<id>&gene_id=<id>`. Pass both query parameters to `GeneViewerServer.serve` and return its result as JSON. An example using [Flask](https://flask.palletsprojects.com/):

```py
# server.py
from flask import Flask, request
from gene_viewer import GeneViewerServer

app = Flask(__name__)
gene_viewer_server = GeneViewerServer("storage")   # same directory as in viewer.save()

@app.route("/api/visualization")
def visualization():
    viewer_id = request.args.get("viewer_id", type=str)
    gene_id = request.args.get("gene_id", default="", type=str)
    data = gene_viewer_server.serve(viewer_id, gene_id)
    return data, 404 if "error" in data else 200
```

## 3. Display them

```html
<gene-viewer
    viewerServer="/api/visualization"
    viewerId="homo_sapiens"
></gene-viewer>

<script type="module">
    import 'gene-viewer';
</script>
```

The component loads the list of available genes and shows the first one. Users can switch genes with the built-in search field. Your application can also switch genes and react to user interactions, see [`<gene-viewer />`](/web-component/gene-viewer). The [embedding examples](/web-component/embedding-examples) show the same setup in React, Vue, and Svelte.

## Cleaning up storage

Files that are no longer requested can be removed regularly, for example in a nightly job:

```py
GeneViewer().retention("storage", keep_period_days=30)
```
