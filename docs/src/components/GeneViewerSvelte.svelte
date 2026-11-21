<script>
    import 'gene-viewer';
    import { onMount } from 'svelte';
    import exampleGenes from '../data/example-genes.json';

    let geneViewer;
    let selectedProbeIds = $state([]);

    onMount(() => {
        geneViewer.setGene(exampleGenes["AARS1"]);
    });
</script>

<div class="viewer-svelte">
    <gene-viewer-custom
        bind:this={geneViewer}
        onprobesSelected={(event) => (selectedProbeIds = event.detail.newProbeIds)}
        parallelProbesets="2"
        scaleFactor="1.2"
    ></gene-viewer-custom>
</div>
<pre><code>Selected probes: {selectedProbeIds.join(', ') || 'none'}</code></pre>

<style>
    .viewer-svelte {
        border: 1px solid var(--sl-color-gray-5);
        padding: 2rem;
    }

    gene-viewer-custom {
        --gene-viewer-background-color: var(--sl-color-black);
        --gene-viewer-text-color: var(--sl-color-white);
        --gene-viewer-border-color: var(--sl-color-gray-5);
    }
</style>
