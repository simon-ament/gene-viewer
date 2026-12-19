import type * as d3 from 'd3';
import { calculateArrowSpacing } from '../helpers.js';
import { visibleRange, type XScale } from '../scale.js';
import type { Region } from '../types.js';

// Arrows are shown when at most 3000 bases (at scale factor 1) are visible.
const MAX_ARROWS_RANGE = 3000;

// Path of an arrow (5 x 6 px) pointing right (forward strand) or left (reverse strand)
const arrowPath = (x: number, strand: string) =>
  strand === '+' ? `M${x},-3l5,3l-5,3` : `M${x + 5},-3l-5,3l5,3`;

// Arrows at the multiples of spacing within the region, limited to [from, to].
const regionArrows = (
  d: Region,
  zx: XScale,
  spacing: number,
  from: number,
  to: number,
) => {
  if (d.strand === undefined) {
    return '';
  }
  let path = '';
  const first = Math.ceil(Math.max(d.start, from) / spacing) * spacing;
  const last = Math.min(d.end, to);
  for (let pos = first; pos <= last; pos += spacing) {
    path += arrowPath(zx(pos - 0.5), d.strand);
  }
  return path;
};

// Updates the strand arrows of each transcript, one path per transcript.
// Only arrows within view are drawn, as the path is rebuilt on every zoom.
export const drawStrandArrows = <P extends d3.BaseType>(
  arrows: d3.Selection<SVGPathElement, Region[], P, unknown>,
  zx: XScale,
  scaleFactor: number,
) => {
  const range = visibleRange(zx);
  if (range > MAX_ARROWS_RANGE / scaleFactor) {
    arrows.attr('d', null);
    return;
  }

  const spacing = calculateArrowSpacing(range);
  // one spacing beyond the edges, to include arrows cut off by them
  const [start, end] = zx.domain();
  const from = start - spacing;
  const to = end + spacing;

  arrows.attr('d', regions =>
    regions.map(d => regionArrows(d, zx, spacing, from, to)).join(''),
  );
};
