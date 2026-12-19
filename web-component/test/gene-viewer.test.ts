import { expect, fixture, html, oneEvent, waitUntil } from '@open-wc/testing';
import '../src/gene-viewer.js';
import type {
  GeneChangedEvent,
  GeneViewer,
  GeneViewerCustom,
  GeneViewerReadyEvent,
  ProbesetsChangedEvent,
} from '../src/index.js';
import { makeGene } from './fixtures.js';

const count = (el: Element, selector: string) =>
  el.shadowRoot!.querySelectorAll(selector).length;

describe('<gene-viewer-custom>', () => {
  it('draws regions, probes and tracks of a gene', async () => {
    const el = await fixture<GeneViewerCustom>(
      html`<gene-viewer-custom></gene-viewer-custom>`,
    );
    const geneChanged = oneEvent(
      el,
      'geneChanged',
    ) as Promise<GeneChangedEvent>;
    el.setGene(makeGene());

    const { detail } = await geneChanged;
    expect(detail.newGeneId).to.equal('geneA');
    expect(detail.gene!.probesetIds).to.deep.equal(['set1', 'set2']);

    await el.updateComplete;
    expect(count(el, '.transcript')).to.equal(2);
    expect(count(el, '.region-rect')).to.equal(3);
    expect(count(el, '.track')).to.equal(1);
    expect(count(el, '.probeset-track')).to.equal(1); // parallelProbesets = 1
    expect(count(el, 'select option')).to.equal(2);
  });

  it('switches the visible probe set', async () => {
    const el = await fixture<GeneViewerCustom>(
      html`<gene-viewer-custom></gene-viewer-custom>`,
    );
    el.setGene(makeGene());
    await el.updateComplete;

    const changed = oneEvent(
      el,
      'probesetsChanged',
    ) as Promise<ProbesetsChangedEvent>;
    el.showProbesets(['set2']);
    const { detail } = await changed;
    expect(detail.newProbesetIds).to.deep.equal(['set2']);
  });

  it('can show several probe sets in parallel', async () => {
    const el = await fixture<GeneViewerCustom>(
      html`<gene-viewer-custom .parallelProbesets=${2}></gene-viewer-custom>`,
    );
    el.setGene(makeGene());
    await el.updateComplete;
    expect(count(el, '.probeset-track')).to.equal(2);
  });

  it('shows the bases of the visible or selected probes', async () => {
    const el = await fixture<GeneViewerCustom>(
      html`<gene-viewer-custom .parallelProbesets=${2}></gene-viewer-custom>`,
    );
    el.setGene(makeGene()); // small enough to show single bases
    await el.updateComplete;
    // probe1 (12-19) and probe2 (31-38)
    expect(count(el, '.probe-bases text')).to.equal(16);
    expect(count(el, '.binding')).to.equal(16);

    el.selectProbe('probe2');
    await el.updateComplete;
    expect(count(el, '.probe-bases text')).to.equal(8);

    el.showProbesets(['set1']);
    await el.updateComplete;
    expect(count(el, '.probe-bases text')).to.equal(8);
    expect(count(el, '.reference-bases text')).to.be.greaterThan(0);
  });

  it('shows a tooltip when hovering a region', async () => {
    const el = await fixture<GeneViewerCustom>(
      html`<gene-viewer-custom></gene-viewer-custom>`,
    );
    el.setGene(makeGene());
    await el.updateComplete;

    const root = el.shadowRoot!;
    const tooltip = root.querySelector<HTMLElement>('#region-tooltip')!;
    root
      .querySelector('.region-rect')!
      .dispatchEvent(new MouseEvent('mouseover', { bubbles: true }));
    expect(tooltip.style.opacity).to.equal('1');
    expect(tooltip.innerHTML).to.equal('Exon 1<br>Transcript: tA1');
  });

  it('draws strand arrows only near the view, without blocking hover', async () => {
    const el = await fixture<GeneViewerCustom>(
      html`<gene-viewer-custom></gene-viewer-custom>`,
    );
    const gene = makeGene();
    gene.regions.tA1[1] = { start: 31, end: 100000, type: 'exon', strand: '+' };
    el.setGene(gene);
    await el.updateComplete;

    const root = el.shadowRoot!;
    const plot = root.querySelector('#plot-background')!;
    const width = Number(plot.getAttribute('width'));
    const arrows = root.querySelector('.strand-arrows')!;
    expect(arrows.hasAttribute('d')).to.equal(false); // zoomed out

    // zoom into the long exon, running frames by hand
    const frames: ((time: number) => void)[] = [];
    const originalRequestAnimationFrame = window.requestAnimationFrame;
    window.requestAnimationFrame = callback => frames.push(callback);
    try {
      const box = plot.getBoundingClientRect();
      plot.dispatchEvent(
        new WheelEvent('wheel', {
          deltaY: -5000,
          clientX: box.left + box.width / 2,
          clientY: box.top,
          bubbles: true,
        }),
      );
      frames.forEach(frame => frame(performance.now()));
    } finally {
      window.requestAnimationFrame = originalRequestAnimationFrame;
    }

    const xs = [...arrows.getAttribute('d')!.matchAll(/M([-\d.e]+),/g)].map(
      match => Number(match[1]),
    );
    expect(xs.length).to.be.greaterThan(0);
    xs.forEach(x => expect(x).to.be.within(-width, 2 * width));

    // a visible arrow lets the mouse through to the region below it
    const x = xs.find(arrowX => arrowX >= 0 && arrowX <= width - 5)!;
    const ctm = (arrows as SVGGraphicsElement).getScreenCTM()!;
    const point = new DOMPoint(x + 2, 0).matrixTransform(ctm);
    const hit = root.elementFromPoint(point.x, point.y);
    expect(hit?.getAttribute('class')).to.equal('region-rect');
  });

  it('rescales at most once per frame while zooming', async () => {
    const el = await fixture<GeneViewerCustom>(
      html`<gene-viewer-custom></gene-viewer-custom>`,
    );
    const gene = makeGene();
    gene.tracks.bed[0].end = 1000; // wide enough to zoom in
    el.setGene(gene);
    await el.updateComplete;

    const root = el.shadowRoot!;
    const plot = root.querySelector('#plot-background')!.parentElement!;
    const regions = root.querySelector('.genomic-regions')!;
    const initialTransform = regions.getAttribute('transform');

    // run frames by hand, as background tabs (parallel test files) get none
    const frames: ((time: number) => void)[] = [];
    const originalRequestAnimationFrame = window.requestAnimationFrame;
    window.requestAnimationFrame = callback => frames.push(callback);
    try {
      for (let i = 0; i < 3; i += 1) {
        plot.dispatchEvent(
          new WheelEvent('wheel', { deltaY: -100, bubbles: true }),
        );
      }
      expect(frames).to.have.length(1);
      expect(regions.getAttribute('transform')).to.equal(initialTransform);

      frames[0](performance.now());
      expect(regions.getAttribute('transform')).not.to.equal(initialTransform);
    } finally {
      window.requestAnimationFrame = originalRequestAnimationFrame;
    }
  });
});

describe('<gene-viewer>', () => {
  const originalFetch = window.fetch;
  let requests: string[];

  /** Replaces fetch with a fake GeneViewerServer (see gene_viewer_server.py). */
  const fakeServer = (respond: (geneId: string) => [number, object]) => {
    requests = [];
    window.fetch = async (input: string | URL | Request) => {
      const url = new URL(input.toString(), window.location.href);
      requests.push(url.search);
      const [status, body] = respond(url.searchParams.get('gene_id') ?? '');
      return new Response(JSON.stringify(body), { status });
    };
  };

  afterEach(() => {
    window.fetch = originalFetch;
  });

  it('loads the gene list and first gene from the server', async () => {
    fakeServer(geneId =>
      geneId === ''
        ? [200, { geneList: ['geneA', 'geneB'], gene: makeGene() }]
        : [200, { geneId, gene: makeGene(geneId) }],
    );

    const el = await fixture<GeneViewer>(html`
      <gene-viewer .viewerServer=${'/api'} .viewerId=${'viewer1'}></gene-viewer>
    `);
    const ready = (await oneEvent(
      el,
      'geneViewerReady',
    )) as GeneViewerReadyEvent;
    expect(ready.detail.geneList).to.deep.equal(['geneA', 'geneB']);
    expect(requests[0]).to.equal('?viewer_id=viewer1&gene_id=');

    await waitUntil(() => count(el, '.transcript') === 2);
    expect(count(el, 'gene-list-autocomplete')).to.equal(1);

    const shownGenes: (string | undefined)[] = [];
    el.addEventListener('geneChanged', e =>
      shownGenes.push((e as GeneChangedEvent).detail.newGeneId),
    );
    el.showGene('geneB');
    await waitUntil(() => shownGenes.includes('geneB'));
    expect(requests).to.include('?viewer_id=viewer1&gene_id=geneB');
  });

  it('shows the error returned by the server', async () => {
    fakeServer(() => [404, { error: 'Viewer with ID viewer1 not found' }]);

    const el = await fixture<GeneViewer>(html`
      <gene-viewer .viewerServer=${'/api'} .viewerId=${'viewer1'}></gene-viewer>
    `);
    await waitUntil(() =>
      el.shadowRoot!.textContent!.includes('Viewer with ID viewer1 not found'),
    );
  });
});

describe('<gene-list-autocomplete>', () => {
  it('filters genes and emits the selected one', async () => {
    const el = await fixture(html`
      <gene-list-autocomplete
        .geneList=${['BRCA1', 'BRCA2', 'TP53']}
      ></gene-list-autocomplete>
    `);
    const input = el.shadowRoot!.querySelector('input')!;
    input.value = 'brca';
    input.dispatchEvent(new Event('input'));
    await (el as any).updateComplete;

    const items = el.shadowRoot!.querySelectorAll<HTMLElement>('li');
    expect([...items].map(li => li.textContent!.trim())).to.deep.equal([
      'BRCA1',
      'BRCA2',
    ]);

    const selected = oneEvent(el, 'gene-selected');
    items[1].click();
    expect((await selected).detail.geneId).to.equal('BRCA2');
  });
});
