import * as d3 from 'd3';
import { calculateArrowSpacing } from '../helpers.js';
import { TRANSCRIPT_HEIGHT } from '../layout.js';
import { columnWidth, visibleRange, type XScale } from '../scale.js';
import type { Region } from '../types.js';

// Arrows pointing right (forward strand) or left (reverse strand)
const FORWARD_ARROW = 'M0,-3 L5,0 L0,3';
const REVERSE_ARROW = 'M5,-3 L0,0 L5,3';

// Arrows are shown when at most 3000 bases (at scale factor 1) are visible.
const MAX_ARROWS_RANGE = 3000;

// Redraws the strand arrows inside the visible regions and clears all others.
export const drawStrandArrows = <P extends d3.BaseType>(
  regions: d3.Selection<SVGGElement, Region, P, unknown>,
  zx: XScale,
  scaleFactor: number,
) => {
  const arrowGroups = regions.select<SVGGElement>('.strand-arrows');
  arrowGroups.selectAll('*').remove();

  const range = visibleRange(zx);
  if (range > MAX_ARROWS_RANGE / scaleFactor) {
    return;
  }

  const [start, end] = zx.domain();
  const spacing = calculateArrowSpacing(range);
  const baseWidth = columnWidth(zx);

  arrowGroups
    .filter(d => d.end >= start && d.start <= end && d.strand !== undefined)
    .each(function drawArrows(d) {
      const arrowGroup = d3.select(this);
      // first multiple of spacing within the region, relative to its start
      const firstPos = Math.ceil(d.start / spacing) * spacing - d.start;

      for (let pos = firstPos; pos <= d.end - d.start; pos += spacing) {
        arrowGroup
          .append('path')
          .attr('d', d.strand === '+' ? FORWARD_ARROW : REVERSE_ARROW)
          .attr('stroke', 'white')
          .attr('fill', 'transparent')
          .attr(
            'transform',
            `translate(${pos * baseWidth}, ${TRANSCRIPT_HEIGHT / 2})`,
          );
      }
    });
};
