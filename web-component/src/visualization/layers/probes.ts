import type { Layer, VisualizationContext } from '../context.js';
import {
  collectProbeComponents,
  probeTooltipHTML,
  type ProbePosition,
} from '../helpers.js';
import { MIN_PROBE_WIDTH, PROBE_HEIGHT } from '../layout.js';
import { drawRowLabels, type RowLabel } from '../row-labels.js';
import { placeSpan } from '../scale.js';
import { attachTooltip } from '../tooltip.js';
import type { Probe, ProbeSelection, ProbeSetData } from '../types.js';

type SetSelection = (
  selection: ProbeSelection,
  zoomIntoProbes?: boolean,
) => void;

// Probes of the visible probesets, one row per probeset above the transcripts
export const createProbesLayer = (
  context: VisualizationContext,
  setSelection: SetSelection,
): Layer => {
  const { gene, layout, svg } = context;
  const group = context.plot.append('g').attr('class', 'probes');

  const tracks = () =>
    group.selectAll<SVGGElement, ProbeSetData>('g.probeset-track');
  // Each probe is drawn as a whole, and as its components (e.g. split by introns)
  const componentGroups = () =>
    tracks().selectAll<SVGGElement, ProbePosition>('g.components');
  const probeGroups = () => tracks().selectAll<SVGGElement, Probe>('g.probes');

  return {
    showProbesets: ({ visibleProbesetIds }) => {
      const probesets: ProbeSetData[] = visibleProbesetIds.map(probesetId => ({
        probesetId,
        probes: gene.probes[probesetId],
      }));

      const probesetTracks = tracks()
        .data(probesets, d => d.probesetId)
        .join('g')
        .attr('class', 'probeset-track')
        .attr('transform', (_, i) => `translate(0, ${layout.probesetY(i)})`);

      probesetTracks
        .selectAll('line.track-line')
        .data(d => [d])
        .join('line')
        .attr('class', 'track-line')
        .attr('x1', 0)
        .attr('x2', layout.scaledWidth)
        .attr('y1', PROBE_HEIGHT / 2 - 0.5)
        .attr('y2', PROBE_HEIGHT / 2 - 0.5)
        .attr('stroke-width', 1)
        .attr('opacity', 0.5);

      probesetTracks
        .selectAll('g.components')
        .data(d => collectProbeComponents(d.probes))
        .join('g')
        .attr('class', 'components')
        .selectAll('rect')
        .data(d => [d])
        .join('rect')
        .attr('y', 0)
        .attr('height', PROBE_HEIGHT - 2)
        .attr('pointer-events', 'none'); // let the probe rects below receive mouse events

      probesetTracks
        .selectAll('g.probes')
        .data(d => d.probes)
        .join('g')
        .attr('class', 'probes')
        .selectAll('rect')
        .data(d => [d])
        .join('rect')
        .attr('y', 0)
        .attr('height', PROBE_HEIGHT - 2)
        .attr('opacity', 0.5)
        .attr('cursor', 'pointer')
        .on('click', (event, probe) => {
          event.stopPropagation(); // the plot would deselect it
          setSelection({ probesetId: null, probeIds: [probe.id] }, true);
        })
        .call(
          attachTooltip,
          context,
          (d: Probe) => probeTooltipHTML(d, gene.regions),
          'above',
        );

      svg.selectAll('.y-axis-label-probeset').remove();
      drawRowLabels(
        svg,
        'y-axis-label-probeset',
        visibleProbesetIds.map((name, index) => ({
          name,
          y: layout.probesetY(index) + PROBE_HEIGHT / 2,
        })),
      )
        .attr('cursor', 'pointer')
        .on('click', (event, { name }) => {
          event.stopPropagation(); // the plot would deselect it
          const probeIds = gene.probes[name].map(probe => probe.id);
          setSelection({ probesetId: name, probeIds }, true);
        });
    },

    select: ({ selection }) => {
      const isSelected = (d: { id: string }) =>
        selection.probeIds.includes(d.id);
      const probeColor = (d: { id: string }) =>
        isSelected(d) ? 'orange' : 'steelblue';
      const probesetColor = (probesetId: string, defaultColor: string) =>
        selection.probesetId === probesetId ? 'orange' : defaultColor;

      componentGroups().select('rect').attr('fill', probeColor);
      probeGroups().select('rect').attr('fill', probeColor);
      // draw selected probes on top
      componentGroups().filter(isSelected).raise();
      probeGroups().filter(isSelected).raise();

      tracks()
        .select('line.track-line')
        .attr('stroke', d =>
          probesetColor(d.probesetId, 'var(--border-color)'),
        );
      svg
        .selectAll<SVGTextElement, RowLabel>('.y-axis-label-probeset')
        .attr('fill', d => probesetColor(d.name, 'var(--text-color)'));
    },

    rescale: zx => {
      componentGroups().select<SVGRectElement>('rect').call(placeSpan, zx);
      probeGroups()
        .select<SVGRectElement>('rect')
        .call(placeSpan, zx, MIN_PROBE_WIDTH);
    },
  };
};
