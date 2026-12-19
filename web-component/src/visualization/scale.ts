import * as d3 from 'd3';
import { centeredMinWidthRect } from './helpers.js';

type Interval = { start: number; end: number };
export type XScale = d3.ScaleLinear<number, number>;

// Pixel position of a genomic interval (1-based, inclusive).
export const span = (scale: XScale, d: Interval, minWidth = 0) =>
  centeredMinWidthRect(scale(d.start - 0.5), scale(d.end + 0.5), minWidth);

// Width of a single base in px.
export const columnWidth = (scale: XScale) => scale(1) - scale(0);

// Sets x and width of rects to the span of their interval.
export const placeSpan = <
  E extends d3.BaseType,
  D extends Interval,
  P extends d3.BaseType,
  PD,
>(
  rects: d3.Selection<E, D, P, PD>,
  scale: XScale,
  minWidth = 0,
) =>
  rects
    .attr('x', d => span(scale, d, minWidth).x)
    .attr('width', d => span(scale, d, minWidth).width);

// Number of bases visible at the given zoom.
export const visibleRange = (zx: XScale) => {
  const [start, end] = zx.domain();
  return end - start;
};

// Single bases are shown when at most 120 bases (at scale factor 1) are visible.
export const showsBases = (zx: XScale, scaleFactor: number) =>
  visibleRange(zx) <= 120 / scaleFactor;

// Stretches content drawn with the base scale to the zoomed scale (x only).
// Only for content without strokes or text, as those would be stretched, too.
export const stretchX = ({ x, k }: d3.ZoomTransform) =>
  `translate(${x}, 0) scale(${k}, 1)`;
