import type { Layer, VisualizationContext } from '../context.js';
import { featureTooltipHTML } from '../helpers.js';
import { TRACK_HEIGHT } from '../layout.js';
import { drawRowLabels } from '../row-labels.js';
import { placeSpan, stretchX } from '../scale.js';
import { attachTooltip } from '../tooltip.js';
import type { Feature } from '../types.js';

// Custom tracks (e.g. from BED files), one row per track below the transcripts.
// Features are drawn once and stretched when zooming.
export const createTracksLayer = (context: VisualizationContext): Layer => {
  const { gene, layout, xScale } = context;
  const group = context.plot.append('g').attr('class', 'tracks');
  const trackNames = Object.keys(gene.tracks);

  trackNames.forEach((trackName, index) => {
    group
      .append('g')
      .attr('class', 'track')
      .attr('transform', `translate(0, ${layout.trackY(index)})`)
      .selectAll('rect')
      .data(gene.tracks[trackName])
      .join('rect')
      .attr('class', 'track-feature')
      .call(placeSpan, xScale)
      .attr('fill', d => d.item_rgb || 'black')
      .attr('opacity', d => d.opacity ?? 1)
      .attr('height', TRACK_HEIGHT - 2)
      .call(attachTooltip, context, (d: Feature) =>
        featureTooltipHTML(d, trackName),
      );
  });

  drawRowLabels(
    context.svg,
    'y-axis-label',
    trackNames.map((name, index) => ({
      name,
      y: layout.trackY(index) + TRACK_HEIGHT / 2,
    })),
  );

  return {
    rescale: (_, transform) => {
      group.attr('transform', stretchX(transform));
    },
  };
};
