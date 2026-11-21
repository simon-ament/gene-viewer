---
title: <gene-viewer-custom />
description: Display gene data that you provide yourself, without a server.
sidebar:
  order: 2
---

`<gene-viewer-custom />` shows a single gene from data you pass in directly, instead of fetching it from a [`GeneViewerServer`](/python/gene-viewer-server). Use it when you load or generate the data yourself, e.g. from files created with [`save_raw`](/python/gene-viewer#save_rawdir) or from your own API. It is also what [`GeneViewer.plot`](/python/gene-viewer#plotting-in-jupyter) uses in Jupyter.

## Usage

```html
<gene-viewer-custom parallelProbesets="2"></gene-viewer-custom>

<script type="module">
    import 'gene-viewer';

    const response = await fetch('/visualizations/homo_sapiens/AARS1.json');
    const gene = await response.json();

    const geneViewer = document.querySelector('gene-viewer-custom');
    geneViewer.setGene(gene);
</script>
```

- `setGene(gene)`: Shows a gene. `gene` must follow the [Gene JSON format](/json/gene). Call it again to show another gene.

## Differences to `<gene-viewer />`

`<gene-viewer-custom />` supports the same [properties](/web-component/gene-viewer#properties) (except `viewerServer` and `viewerId`), [interactions](/web-component/gene-viewer#interaction), [methods](/web-component/gene-viewer#methods) (except `showGene`), [events](/web-component/gene-viewer#events) (except `geneViewerReady`), and [styling](/web-component/gene-viewer#styling) as [`<gene-viewer />`](/web-component/gene-viewer).

It has no gene search field, since it does not know which other genes exist. Build your own gene selection and call `setGene` instead.
