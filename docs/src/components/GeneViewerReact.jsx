import 'gene-viewer'
import { useEffect, useRef, useState } from 'react';
import exampleGenes from '../data/example-genes.json';

export default function GeneViewerReact() {
    const geneViewerRef = useRef(null);
    const [selectedProbeIds, setSelectedProbeIds] = useState([]);

    useEffect(() => {
        const geneViewer = geneViewerRef.current;
        const onProbesSelected = (event) => setSelectedProbeIds(event.detail.newProbeIds);

        geneViewer.addEventListener('probesSelected', onProbesSelected);
        geneViewer.setGene(exampleGenes["AARS1"]);

        return () => geneViewer.removeEventListener('probesSelected', onProbesSelected);
    }, []);

    return (
        <>
            <div
                className="viewer-react"
                style={{
                    border: '1px solid var(--sl-color-gray-5)',
                    padding: '2rem',
                }}
            >
                <gene-viewer-custom
                    ref={geneViewerRef}
                    parallelProbesets="2"
                    scaleFactor="1.2"
                    style={{
                        '--gene-viewer-background-color': 'var(--sl-color-black)',
                        '--gene-viewer-text-color': 'var(--sl-color-white)',
                        '--gene-viewer-border-color': 'var(--sl-color-gray-5)',
                    }}
                ></gene-viewer-custom>
            </div>
            <pre><code>Selected probes: {selectedProbeIds.join(', ') || 'none'}</code></pre>
        </>
    );
}
