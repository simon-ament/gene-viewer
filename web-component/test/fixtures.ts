import type { Gene } from '../src/index.js';

/**
 * A small gene in the shape the Python package writes it (see
 * tests/test_gene_viewer.py): two transcripts, two probe sets, one track.
 */
export const makeGene = (id = 'geneA'): Gene => ({
  id,
  seq_id: 'chr1',
  start: 11,
  end: 40,
  strand: '+',
  species: 'test',
  source: null,
  probes: {
    set1: [
      {
        id: 'probe1',
        start: 12,
        end: 19,
        transcript_ids: ['tA1'],
        locations: null,
      },
    ],
    set2: [
      {
        id: 'probe2',
        start: 31,
        end: 38,
        transcript_ids: ['tA1', 'tA2'],
        locations: [
          { start: 31, end: 33 },
          { start: 36, end: 38 },
        ],
      },
    ],
  },
  regions: {
    tA1: [
      { start: 11, end: 20, type: 'exon', strand: '+', exon_number: 1 },
      { start: 31, end: 40, type: 'exon', strand: '+', exon_number: 2 },
    ],
    tA2: [{ start: 11, end: 20, type: 'exon', strand: '+', exon_number: 1 }],
  },
  sequences: [{ start: 11, sequence: 'CCCCCGGGGGTTTTTTTTTTACGTACGTAC' }],
  tracks: {
    bed: [{ start: 15, end: 25, opacity: 1.0, item_rgb: '#0080ff' }],
  },
});
