import type * as d3 from 'd3';
import type { RegionMap } from './constants.js';
import type { Layout } from './layout.js';
import type { XScale } from './scale.js';
import type { Gene, ProbeSelection } from './types.js';

export type GroupSelection = d3.Selection<SVGGElement, unknown, null, unknown>;

// Shared by all layers, fixed for the lifetime of a visualization
export type VisualizationContext = {
  container: HTMLElement;
  svg: d3.Selection<SVGElement, unknown, null, unknown>;
  plot: GroupSelection;
  tooltip: d3.Selection<HTMLDivElement, unknown, null, unknown>;
  gene: Gene;
  layout: Layout;
  xScale: XScale; // without zoom
  regionMap: RegionMap;
};

// Changed through the public API of the visualization
export type ViewState = {
  visibleProbesetIds: string[];
  selection: ProbeSelection;
};

// A part of the visualization. Static content is drawn when it is created.
export interface Layer {
  showProbesets?(state: ViewState): void; // visible probesets changed
  select?(state: ViewState): void; // selection changed
  // zoomed or panned: zx is the zoomed scale, transform the zoom itself
  rescale?(zx: XScale, transform: d3.ZoomTransform, state: ViewState): void;
}
