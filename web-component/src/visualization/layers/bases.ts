import type {
  GroupSelection,
  Layer,
  ViewState,
  VisualizationContext,
} from '../context.js';
import {
  collectProbeBases,
  collectReferenceBases,
  type Base,
} from '../helpers.js';
import { showsBases, type XScale } from '../scale.js';
import type { Probe } from '../types.js';

const drawBases = (
  parent: GroupSelection,
  bases: Base[],
  zx: XScale,
  y: number,
) =>
  parent
    .selectAll<SVGTextElement, Base>('text')
    .data(bases)
    .join('text')
    .attr('class', 'select-none')
    .attr('x', d => zx(d.position))
    .attr('y', y)
    .attr('font-size', 10)
    .attr('fill', 'var(--text-color)')
    .attr('text-anchor', 'middle')
    .text(d => d.char);

// Single bases of the reference and of the probes, and lines showing where the probes bind.
// Only drawn for the visible range when zoomed in.
export const createBasesLayer = (context: VisualizationContext): Layer => {
  const { gene, layout } = context;
  const group = context.plot.append('g').attr('class', 'bases');
  const referenceGroup = group.append('g').attr('class', 'reference-bases');
  const probeGroup = group.append('g').attr('class', 'probe-bases');
  const bindingGroup = group.append('g').attr('class', 'bindings');

  // Probes whose bases are shown: the selected ones, or all visible ones
  let probes: Probe[] = [];
  const updateProbes = ({ visibleProbesetIds, selection }: ViewState) => {
    const selected = new Set(selection.probeIds);
    probes = visibleProbesetIds
      .flatMap(probesetId => gene.probes[probesetId])
      .filter(probe => selected.size === 0 || selected.has(probe.id));
  };

  return {
    showProbesets: updateProbes,
    select: updateProbes,

    rescale: zx => {
      let referenceBases: Base[] = [];
      let probeBases: Base[] = [];
      if (showsBases(zx, layout.scaleFactor)) {
        const [start, end] = zx.domain();
        const from = Math.floor(start);
        const to = Math.ceil(end);
        referenceBases = collectReferenceBases(gene, from, to);
        probeBases = collectProbeBases(probes, referenceBases, from, to);
      }

      drawBases(referenceGroup, referenceBases, zx, layout.referenceBasesY);
      drawBases(probeGroup, probeBases, zx, layout.probeBasesY);

      bindingGroup
        .selectAll<SVGLineElement, Base>('line')
        .data(probeBases)
        .join('line')
        .attr('class', 'binding')
        .attr('x1', d => zx(d.position))
        .attr('x2', d => zx(d.position))
        .attr('y1', layout.bindingTop)
        .attr('y2', layout.bindingBottom)
        .attr('stroke', '#999')
        .attr('stroke-width', 1)
        .attr('pointer-events', 'none');
    },
  };
};
