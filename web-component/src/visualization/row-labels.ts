import type { VisualizationContext } from './context.js';
import { PADDING_LEFT, PADDING_TOP } from './layout.js';

export type RowLabel = { name: string; y: number };

// Shortens long row names to fit left of the plot.
const truncate = (name: string) =>
  name.length > 8 ? `${name.slice(0, 8)}...` : name;

// Draws labels left of the plot, vertically centered on their row (y in plot coordinates).
export const drawRowLabels = (
  svg: VisualizationContext['svg'],
  className: string,
  rows: RowLabel[],
) => {
  const labels = svg
    .selectAll(null)
    .data(rows)
    .join('text')
    .attr('class', `${className} select-none`)
    .attr('x', PADDING_LEFT - 10)
    .attr('y', d => PADDING_TOP + d.y)
    .attr('text-anchor', 'end')
    .attr('dominant-baseline', 'middle')
    .attr('font-size', 10)
    .attr('fill', 'var(--text-color)')
    .text(d => truncate(d.name));
  labels.append('title').text(d => d.name); // full name on hover
  return labels;
};
