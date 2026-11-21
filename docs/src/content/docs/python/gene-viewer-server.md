---
title: GeneViewerServer
description: Serve saved gene visualizations to the web component.
sidebar:
  order: 2
---

The `GeneViewerServer` reads visualizations created with [`GeneViewer.save`](/python/gene-viewer#savedir) and returns them in the form the [`<gene-viewer />`](/web-component/gene-viewer) web component expects. It is framework independent, so it can be used with Flask, FastAPI, Django, etc. See the [Server Deployment guide](/guides/server-quick-guide) for a full example.

## Usage

```py
from gene_viewer import GeneViewerServer

server = GeneViewerServer("storage")   # the directory passed to GeneViewer.save()

server.serve("homo_sapiens", "AARS1")
```

### `GeneViewerServer(dir_path)`

- `dir_path: str`: The storage directory that visualizations were saved to.

### `serve(viewer_id, gene_id)`

Returns a `dict` that can be sent to the browser as JSON:

| Request | Response |
| --- | --- |
| `gene_id` is a gene ID | `{"geneId": ..., "gene": {...}}` |
| `gene_id` is empty (`""` or `None`) | `{"geneList": [...], "geneId": ..., "gene": {...}}` with the first gene of the list |
| viewer or gene not found | `{"error": "..."}` |

`gene` follows the [Gene JSON format](/json/gene). The web component first sends a request without `gene_id` to get the list of genes, and then one request per displayed gene.

`serve` also records when each visualization and cache entry was last requested. [`GeneViewer.retention`](/python/gene-viewer#managing-storage) uses this to delete unused files.
