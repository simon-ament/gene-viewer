---
title: <gene-viewer />
description: Embed gene visualizations served by a GeneViewerServer.
sidebar:
  order: 1
---

The `<gene-viewer />` [web component](https://developer.mozilla.org/en-US/docs/Web/API/Web_components) displays gene visualizations in any web page. It loads them from your backend, which uses a [`GeneViewerServer`](/python/gene-viewer-server). To pass gene data in directly instead, use [`<gene-viewer-custom />`](/web-component/gene-viewer-custom).

## Embedding

```bash
npm install gene-viewer
```

```html
<gene-viewer
    viewerServer="/api/visualization"
    viewerId="homo_sapiens"
    parallelProbesets="2"
    scaleFactor="0.9"
></gene-viewer>

<script type="module">
    import 'gene-viewer';
</script>
```

It works like a regular HTML element, in plain HTML and in [most JavaScript frameworks](https://custom-elements-everywhere.com/). See the [embedding examples](/web-component/embedding-examples) for React, Vue, and Svelte.

On load, the component requests the list of available genes and shows the first one. Users can pick other genes with the built-in search field.

## Properties

| Property | Default | Description |
| --- | --- | --- |
| `viewerServer: string` | required | URL of your backend route. The component requests `<viewerServer>?viewer_id=<viewerId>&gene_id=<geneId>`. |
| `viewerId: string` | required | Must match the `viewer_id` of the [`GeneViewer`](/python/gene-viewer) that saved the visualizations. |
| `parallelProbesets: number` | `1` | Number of probe sets shown at the same time. Users choose which ones with drop-down menus. |
| `scaleFactor: number` | `1` | Scales text and elements relative to the width. Values between `0.5` and `1.5` work best. |
| `regionMap: object` | see below | Colors and legend labels per region type. |

`regionMap` maps a region `type` to a color and label. Your entries are added to (or replace) the defaults, which cover common types like `exon`, `intron`, `CDS`, `five_prime_UTR`, `three_prime_UTR`, `start_codon`, `stop_codon`, `promoter`, and `enhancer`.

```js
geneViewer.regionMap = {
    exon: { color: '#1f77b4', label: 'Exon' },
    my_region: { color: 'gold', label: 'My region' },
};
```

## Interaction

- **Zoom and pan** with the mouse wheel and by dragging. Bases are shown once zoomed in far enough.
- **Hover** over regions, transcripts, probes, and track features for details.
- **Click** a probe to select it and zoom in on it. Click a probe set label to select all of its probes. Click empty space to clear the selection.
- **Export** the current view as SVG with the button in the top right.

## Methods

Your application can control the component with these methods. Wait for the [`geneViewerReady`](#events) event before calling them.

- `showGene(geneId: string)`: Shows another gene.
- `showProbesets(probesetIds: string[])`: Sets which probe sets are shown. Should contain at most `parallelProbesets` IDs.
- `selectProbe(probeId: string | null, zoomIntoProbes = false)`: Selects a probe, or clears the selection with `null`. With `zoomIntoProbes`, the view zooms in on the probe.
- `selectProbeset(probesetId: string)`: Selects all probes of a probe set. It also highlights identical probes in other probe sets, if any exist.

```js
const geneViewer = document.querySelector('gene-viewer');

geneViewer.addEventListener('geneViewerReady', () => {
    geneViewer.showGene('AARS1');
}, { once: true });
```

## Events

The component dispatches events whenever its state changes, whether by user interaction or by a [method call](#methods). Use them to keep your application in sync, for example to highlight the selected probe in a table. The data is available in `event.detail`.

| Event | `event.detail` | Dispatched when |
| --- | --- | --- |
| `geneViewerReady` | `geneViewer`, `geneList` | The list of genes has been loaded. |
| `geneChanged` | `previousGeneId`, `newGeneId`, `gene` | A new gene is shown. `gene` contains its location, `species`, `source`, `probesetIds`, `probeIds`, and all `probes` including metadata. |
| `probesetsChanged` | `previousProbesetIds`, `newProbesetIds` | The shown probe sets change. |
| `probesSelected` | `previousProbeIds`, `newProbeIds` | The selected probes change. |
| `probesetSelected` | `previousProbesetId`, `newProbesetId` | The selected probe set changes. |

```js
geneViewer.addEventListener('probesSelected', (event) => {
    const { newProbeIds } = event.detail;
    highlightRows(newProbeIds);
});
```

TypeScript types for all events (`GeneChangedEvent`, `ProbesSelectedEvent`, …) are exported by the package.

## Styling

Colors can be changed with [CSS custom properties](https://developer.mozilla.org/en-US/docs/Web/CSS/Using_CSS_custom_properties):

| Property | Default | Applies to |
| --- | --- | --- |
| `--gene-viewer-background-color` | `#fff` | Background, also in SVG exports |
| `--gene-viewer-text-color` | `#000` | All text |
| `--gene-viewer-border-color` | `#888` | Borders and axes |
| `--gene-viewer-controls-background-color` | background color | Buttons and drop-down menus |

```css
gene-viewer {
    --gene-viewer-background-color: #d6f6c6;
    --gene-viewer-text-color: #000;
    --gene-viewer-border-color: #888;
    --gene-viewer-controls-background-color: #fff;
}
```
