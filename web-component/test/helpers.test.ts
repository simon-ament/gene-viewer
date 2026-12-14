import { expect } from '@open-wc/testing';
import {
  calculateArrowSpacing,
  centeredMinWidthRect,
  collectProbeBases,
  collectProbeComponents,
  collectReferenceBases,
  reverseComplement,
  transcriptTooltipHTML,
} from '../src/visualization/helpers.js';
import { makeGene } from './fixtures.js';

describe('visualization helpers', () => {
  it('computes the reverse complement', () => {
    expect(reverseComplement('AACGTN')).to.equal('NACGTT');
  });

  it('spaces arrows further apart when zoomed out', () => {
    expect(calculateArrowSpacing(100)).to.be.lessThan(
      calculateArrowSpacing(10000),
    );
  });

  it('enforces a minimum rect width around the center', () => {
    expect(centeredMinWidthRect(0, 10, 2)).to.deep.equal({ x: 0, width: 10 });
    expect(centeredMinWidthRect(10, 10, 2)).to.deep.equal({ x: 9, width: 2 });
  });

  it('collects reference bases within a range', () => {
    const bases = collectReferenceBases(makeGene(), 11, 15);
    expect(bases.map(b => b.char).join('')).to.equal('CCCCC');
    expect(bases.map(b => b.position)).to.deep.equal([11, 12, 13, 14, 15]);
  });

  it('collects complementary probe bases', () => {
    const gene = makeGene();
    const reference = collectReferenceBases(gene, 11, 40);
    const bases = collectProbeBases(gene.probes.set1, reference, 15, 17);
    expect(bases.map(b => b.char).join('')).to.equal('GCC');
  });

  it('splits probes into their components', () => {
    const { set1, set2 } = makeGene().probes;
    expect(collectProbeComponents(set1)).to.have.length(1);
    expect(
      collectProbeComponents(set2).map(c => [c.start, c.end]),
    ).to.deep.equal([
      [31, 33],
      [36, 38],
    ]);
  });

  it('lists probes covering a transcript', () => {
    const html = transcriptTooltipHTML('tA2', makeGene().probes);
    expect(html).to.contain('tA2');
    expect(html).to.contain('probe2');
    expect(html).not.to.contain('probe1');
  });
});
