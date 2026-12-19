import * as d3 from 'd3';
import type { VisualizationContext } from './context.js';

type TooltipContext = Pick<VisualizationContext, 'tooltip' | 'container'>;

// Shows a tooltip next to the cursor while hovering the selected elements.
export const attachTooltip = <
  E extends d3.BaseType,
  D,
  P extends d3.BaseType,
  PD,
>(
  elements: d3.Selection<E, D, P, PD>,
  { tooltip, container }: TooltipContext,
  html: (d: D) => string,
  placement: 'below' | 'above' = 'below',
) =>
  elements
    .on('mouseover', (_, d) => {
      tooltip.html(html(d)).style('opacity', 1);
    })
    // mousedrag is dispatched while dragging, as d3-zoom captures mousemove
    .on('mousemove mousedrag', event => {
      const [x, y] = d3.pointer(event, container);
      const { clientWidth, clientHeight } = container;
      const onRightHalf = x > clientWidth / 2;

      tooltip
        .style('left', onRightHalf ? '' : `${x + 20}px`)
        .style('right', onRightHalf ? `${clientWidth - x + 10}px` : '')
        .style('top', placement === 'below' ? `${y}px` : '')
        .style('bottom', placement === 'above' ? `${clientHeight - y}px` : '');
    })
    .on('mouseleave', () => {
      tooltip.style('opacity', 0);
    });
