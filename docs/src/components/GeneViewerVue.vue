<script setup>
import 'gene-viewer';
import { onMounted, ref } from 'vue';
import exampleGenes from '../data/example-genes.json';

const geneViewer = ref(null);
const selectedProbeIds = ref([]);

onMounted(() => {
    geneViewer.value.setGene(exampleGenes["AARS1"]);
});
</script>

<template>
    <div class="viewer-vue">
        <gene-viewer-custom
            ref="geneViewer"
            @probesSelected="selectedProbeIds = $event.detail.newProbeIds"
            parallelProbesets="2"
            scaleFactor="1.2"
        ></gene-viewer-custom>
    </div>
    <pre><code>Selected probes: {{ selectedProbeIds.join(', ') || 'none' }}</code></pre>
</template>

<style scoped>
.viewer-vue {
    border: 1px solid var(--sl-color-gray-5);
    padding: 2rem;
}

gene-viewer-custom {
    --gene-viewer-background-color: var(--sl-color-black);
    --gene-viewer-text-color: var(--sl-color-white);
    --gene-viewer-border-color: var(--sl-color-gray-5);
}
</style>
