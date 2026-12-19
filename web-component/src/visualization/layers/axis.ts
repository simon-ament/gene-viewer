import * as d3 from 'd3';
import type { Layer, VisualizationContext } from '../context.js';
import { PADDING_LEFT, PADDING_TOP } from '../layout.js';

// X axis with genomic positions, below the plot and clipped to its width
export const createAxisLayer = ({
  svg,
  layout,
}: VisualizationContext): Layer => {
  const axisGroup = svg
    .append('g')
    .attr('class', 'x-axis select-none')
    .attr(
      'transform',
      `translate(${PADDING_LEFT}, ${PADDING_TOP + layout.axisY})`,
    )
    .attr('clip-path', 'url(#plot-clip)')
    .style('font-family', 'inherit');

  return {
    rescale: zx => {
      axisGroup.call(d3.axisBottom(zx).ticks(8 / layout.scaleFactor));
    },
  };
};
