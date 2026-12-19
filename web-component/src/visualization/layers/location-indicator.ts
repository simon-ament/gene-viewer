import * as d3 from 'd3';
import type {
  GroupSelection,
  Layer,
  VisualizationContext,
} from '../context.js';
import { columnWidth, showsBases } from '../scale.js';

// Formats a position with thousands separators, e.g. 12,345
const formatPosition = (position: number) =>
  position.toString().replace(/\B(?=(\d{3})+(?!\d))/g, ',');

// Vertical bar following the mouse, labeled with its genomic position.
// Only shown when zoomed in far enough to see single bases.
export const createLocationIndicator = (
  context: VisualizationContext,
  indicatorGroup: GroupSelection, // below the other layers
) => {
  const { plot, layout } = context;

  const indicator = indicatorGroup
    .append('rect')
    .attr('id', 'location-indicator')
    .attr('x', 0)
    .attr('y', 0)
    .attr('height', layout.axisY)
    .attr('fill', 'contrast-color(var(--background-color))')
    .attr('opacity', 0)
    .attr('visibility', 'hidden')
    .attr('pointer-events', 'none');

  // appended to the plot last, so that it is drawn above the other layers
  const label = plot
    .append('g')
    .attr('id', 'position-label-group')
    .attr('opacity', 0)
    .attr('visibility', 'hidden')
    .attr('pointer-events', 'none');
  const labelBackground = label
    .append('rect')
    .attr('fill', 'var(--background-color)')
    .attr('opacity', 1)
    .attr('pointer-events', 'none');
  const labelText = label
    .append('text')
    .attr('id', 'position-label')
    .attr('class', 'select-none')
    .attr('y', layout.positionLabelY)
    .attr('text-anchor', 'start')
    .attr('font-size', 9)
    .attr('fill', 'var(--text-color)');

  let zx = context.xScale;
  let pointerX = 0; // last known mouse position in px

  const follow = (event: MouseEvent) => {
    [pointerX] = d3.pointer(event, plot.node());
  };

  const render = () => {
    const position = Math.round(zx.invert(pointerX)); // snap to the closest base
    const x = zx(position - 0.5);
    indicator.attr('x', x);
    labelText
      .attr('x', x + 1.3 * columnWidth(zx))
      .text(formatPosition(position));

    const { x: textX, y: textY, width, height } = labelText.node()!.getBBox();
    labelBackground
      .attr('x', textX - 2)
      .attr('y', textY - 5)
      .attr('width', width + 6)
      .attr('height', height + 10);
  };

  const setVisible = (visible: boolean) => {
    indicator.attr('visibility', visible ? 'visible' : 'hidden');
    label.attr('visibility', visible ? 'visible' : 'hidden');
  };

  plot
    .on('mouseenter.location', event => {
      setVisible(true);
      follow(event);
      render();
    })
    .on('mousemove.location', event => {
      follow(event);
      render();
    })
    .on('mouseleave.location', () => {
      setVisible(false);
      pointerX = 0;
    });

  const layer: Layer & { follow: typeof follow } = {
    // updates the mouse position without rendering, e.g. before rescaling
    follow,
    rescale: newZx => {
      zx = newZx;
      render();
      indicator.attr('width', columnWidth(zx));

      const visible = showsBases(zx, layout.scaleFactor);
      indicator.attr('opacity', visible ? 0.25 : 0);
      label.attr('opacity', visible ? 1 : 0);
    },
  };
  return layer;
};
