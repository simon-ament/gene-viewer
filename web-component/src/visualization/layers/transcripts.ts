import type { Layer, VisualizationContext } from '../context.js';
import {
  getSelectedProbes,
  regionTooltipHTML,
  transcriptTooltipHTML,
} from '../helpers.js';
import { Layout, TRANSCRIPT_MARKER_WIDTH } from '../layout.js';
import { drawRowLabels } from '../row-labels.js';
import { placeSpan, stretchX } from '../scale.js';
import { attachTooltip } from '../tooltip.js';
import type { Region } from '../types.js';
import { drawStrandArrows } from './strand-arrows.js';

// Exons etc. are drawn as thick bars, introns as thin lines.
const regionHeight = (d: Region, layout: Layout) =>
  d.type === 'intron'
    ? layout.transcriptInnerHeight / 5
    : layout.transcriptInnerHeight;

// Genomic regions (exons, introns, ...), one row per transcript
export const createTranscriptsLayer = (
  context: VisualizationContext,
): Layer => {
  const { gene, layout, xScale, regionMap } = context;
  const transcriptNames = Object.keys(gene.regions);
  const rowY = (index: number) => `translate(0, ${layout.transcriptY(index)})`;

  // Regions are drawn once and stretched when zooming,
  // strand arrows and markers are drawn on top without stretching.
  const regionsGroup = context.plot
    .append('g')
    .attr('class', 'genomic-regions');
  const overlaysGroup = context.plot
    .append('g')
    .attr('class', 'transcript-overlays');

  transcriptNames.forEach((transcriptName, index) => {
    const regions = gene.regions[transcriptName];
    const tooltipHTML = (d: Region) =>
      regionTooltipHTML(d, transcriptName, context);

    const row = regionsGroup
      .append('g')
      .attr('class', 'transcript')
      .attr('transform', rowY(index));

    row
      .selectAll('rect.region-rect')
      .data(regions)
      .join('rect')
      .attr('class', 'region-rect')
      .call(placeSpan, xScale)
      .attr(
        'y',
        d => (layout.transcriptOuterHeight - regionHeight(d, layout)) / 2,
      )
      .attr('height', d => regionHeight(d, layout))
      .attr('fill', d => regionMap[d.type || 'unknown'].color || 'lightgray')
      .call(attachTooltip, context, tooltipHTML);

    // Taller transparent rects, so that thin introns are easy to hover
    row
      .selectAll('rect.region-hover-pad')
      .data(regions.filter(d => d.type === 'intron'))
      .join('rect')
      .attr('class', 'region-hover-pad')
      .call(placeSpan, xScale)
      .attr('y', layout.transcriptOuterHeight / 4)
      .attr('height', layout.transcriptOuterHeight / 2)
      .attr('fill', 'transparent')
      .call(attachTooltip, context, tooltipHTML);

    const overlay = overlaysGroup
      .append('g')
      .attr('class', 'transcript-overlay')
      .attr('transform', rowY(index));

    overlay
      .append('path')
      .datum(regions)
      .attr('class', 'strand-arrows')
      .attr('transform', `translate(0, ${layout.transcriptOuterHeight / 2})`)
      .attr('stroke', 'white')
      .attr('fill', 'none')
      .attr('pointer-events', 'none'); // let the regions below show their tooltip

    // Marks whether the transcript is covered by the selected probes
    if (transcriptName !== 'unknown') {
      overlay
        .append('rect')
        .datum(transcriptName)
        .attr('class', 'transcript-marker')
        .attr('x', 0)
        .attr('y', layout.transcriptOuterHeight * 0.05)
        .attr('width', TRANSCRIPT_MARKER_WIDTH)
        .attr('height', layout.transcriptOuterHeight * 0.9)
        .attr('fill', 'transparent')
        .call(attachTooltip, context, (d: string) =>
          transcriptTooltipHTML(d, gene.probes),
        );
    }
  });

  drawRowLabels(
    context.svg,
    'y-axis-label',
    transcriptNames
      .map((name, index) => ({
        name,
        y: layout.transcriptY(index) + layout.transcriptOuterHeight / 2,
      }))
      .filter(row => row.name !== 'unknown'),
  );

  const arrows = overlaysGroup.selectAll<SVGPathElement, Region[]>(
    '.strand-arrows',
  );
  const markers = overlaysGroup.selectAll<SVGRectElement, string>(
    '.transcript-marker',
  );

  return {
    select: ({ selection }) => {
      const selectedProbes = getSelectedProbes(gene.probes, selection);
      markers
        .attr('fill', transcriptId => {
          if (selectedProbes.length === 0) {
            return 'transparent';
          }
          const covered = selectedProbes.some(probe =>
            probe.transcript_ids.includes(transcriptId),
          );
          return covered ? '#22bd28' : '#b0b0b0';
        })
        .attr('display', selection.probeIds.length > 0 ? 'block' : 'none');
    },

    rescale: (zx, transform) => {
      regionsGroup.attr('transform', stretchX(transform));
      drawStrandArrows(arrows, zx, layout.scaleFactor);
    },
  };
};
