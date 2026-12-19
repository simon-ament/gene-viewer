import type { Layer, VisualizationContext } from '../context.js';
import {
  getSelectedProbes,
  regionTooltipHTML,
  transcriptTooltipHTML,
} from '../helpers.js';
import { TRANSCRIPT_HEIGHT, TRANSCRIPT_MARKER_WIDTH } from '../layout.js';
import { drawRowLabels } from '../row-labels.js';
import { span } from '../scale.js';
import { attachTooltip } from '../tooltip.js';
import type { Region } from '../types.js';
import { drawStrandArrows } from './strand-arrows.js';

// Exons etc. are drawn as thick bars, introns as thin lines.
const regionHeight = (d: Region) =>
  d.type === 'intron' ? TRANSCRIPT_HEIGHT / 10 : TRANSCRIPT_HEIGHT / 2;

// Genomic regions (exons, introns, ...), one row per transcript
export const createTranscriptsLayer = (
  context: VisualizationContext,
): Layer => {
  const { gene, layout, xScale, regionMap } = context;
  const group = context.plot.append('g').attr('class', 'genomic-regions');
  const transcriptNames = Object.keys(gene.regions);

  transcriptNames.forEach((transcriptName, index) => {
    const transcriptGroup = group
      .append('g')
      .attr('class', 'transcript')
      .attr('transform', `translate(0, ${layout.transcriptY(index)})`);

    const regions = transcriptGroup
      .selectAll('g')
      .data(gene.regions[transcriptName])
      .join('g')
      .attr('class', 'genomic-region')
      .attr('transform', d => `translate(${span(xScale, d).x}, 0)`)
      .call(attachTooltip, context, (d: Region) =>
        regionTooltipHTML(d, transcriptName, context),
      );

    regions
      .append('rect')
      .attr('class', 'region-rect')
      .attr('width', d => span(xScale, d).width)
      .attr('height', regionHeight)
      .attr('x', 0)
      .attr('y', d => (TRANSCRIPT_HEIGHT - regionHeight(d)) / 2)
      .attr('fill', d => regionMap[d.type || 'unknown'].color || 'lightgray');

    // Taller transparent rect, so that thin introns are easy to hover
    regions
      .append('rect')
      .attr('class', 'region-hover-pad')
      .attr('width', d => span(xScale, d).width)
      .attr('height', TRANSCRIPT_HEIGHT / 2)
      .attr('x', 0)
      .attr('y', TRANSCRIPT_HEIGHT / 4)
      .attr('fill', 'transparent');

    regions.append('g').attr('class', 'strand-arrows');

    // Marks whether the transcript is covered by the selected probes
    if (transcriptName !== 'unknown') {
      transcriptGroup
        .append('rect')
        .datum(transcriptName)
        .attr('class', 'transcript-marker')
        .attr('x', 0)
        .attr('y', TRANSCRIPT_HEIGHT * 0.05)
        .attr('width', TRANSCRIPT_MARKER_WIDTH)
        .attr('height', TRANSCRIPT_HEIGHT * 0.9)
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
        y: layout.transcriptY(index) + TRANSCRIPT_HEIGHT / 2,
      }))
      .filter(row => row.name !== 'unknown'),
  );

  const regions = group.selectAll<SVGGElement, Region>('.genomic-region');
  const regionRects = group.selectAll<SVGRectElement, Region>(
    '.region-rect, .region-hover-pad',
  );
  const markers = group.selectAll<SVGRectElement, string>('.transcript-marker');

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

    rescale: zx => {
      regions.attr('transform', d => `translate(${span(zx, d).x}, 0)`);
      regionRects.attr('width', d => span(zx, d).width);
      drawStrandArrows(regions, zx, layout.scaleFactor);
    },
  };
};
