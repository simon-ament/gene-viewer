import * as d3 from 'd3';
import type { Gene, Probe, ProbeSelection } from './types.js';
import type { Layer, ViewState, VisualizationContext } from './context.js';
import type { RegionMap } from './constants.js';
import { forwardMouseDrag } from './events.js';
import { exportSVG, getSelectedProbes } from './helpers.js';
import {
  createLayout,
  type Layout,
  PADDING_LEFT,
  PADDING_TOP,
} from './layout.js';
import { createAxisLayer } from './layers/axis.js';
import { createBasesLayer } from './layers/bases.js';
import { createLegendLayer } from './layers/legend.js';
import { createLocationIndicator } from './layers/location-indicator.js';
import { createProbesLayer } from './layers/probes.js';
import { createTracksLayer } from './layers/tracks.js';
import { createTranscriptsLayer } from './layers/transcripts.js';

type SetSelection = (
  selection: ProbeSelection,
  zoomIntoProbes?: boolean,
) => void;

// Max zoom shows 80 bases (at scale factor 1)
const MIN_VISIBLE_RANGE = 80;

// Range of all positions in the gene, plus 1% padding on each side
const xDomain = (gene: Gene): [number, number] => {
  const [min, max] = d3.extent([
    ...Object.values(gene.probes)
      .flat()
      .flatMap(d => [d.start, d.end]),
    ...Object.values(gene.regions)
      .flat()
      .flatMap(d => [d.start, d.end]),
    ...gene.sequences.flatMap(d => [d.start, d.start + d.sequence.length - 1]),
    ...Object.values(gene.tracks)
      .flat()
      .flatMap(d => [d.start, d.end]),
  ]) as [number, number];
  const padding = (max - min) * 0.01;
  return [min - padding, max + padding];
};

// Sets up the SVG and the plot area that the layers draw into.
const createContext = (
  container: HTMLElement,
  gene: Gene,
  layout: Layout,
  regionMap: RegionMap,
): VisualizationContext => {
  const svg = d3.select(container).select('svg') as VisualizationContext['svg'];
  svg
    .attr('viewBox', [0, 0, layout.svgWidth, layout.svgHeight])
    .attr('width', layout.svgWidth)
    .attr('height', layout.svgHeight)
    .style('width', '100%')
    .style('height', 'auto')
    .style('font-family', 'inherit');
  svg
    .append('rect')
    .attr('id', 'svg-background')
    .attr('width', '100%')
    .attr('height', '100%')
    .attr('fill', 'var(--background-color)');

  // Clips the plot and the x axis to the plot area
  svg
    .append('defs')
    .append('clipPath')
    .attr('id', 'plot-clip')
    .append('rect')
    .attr('width', layout.scaledWidth)
    .attr('height', layout.height);

  const plot = svg
    .append('g')
    .attr('transform', `translate(${PADDING_LEFT}, ${PADDING_TOP})`)
    .attr('clip-path', 'url(#plot-clip)');
  plot
    .append('rect')
    .attr('id', 'plot-background')
    .attr('width', layout.scaledWidth)
    .attr('height', layout.height)
    .attr('fill', 'var(--background-color)');

  const tooltip = d3
    .select(container)
    .append('div')
    .attr('id', 'region-tooltip');

  const xScale = d3
    .scaleLinear()
    .domain(xDomain(gene))
    .range([0.5, layout.scaledWidth - 0.5]);

  return { container, svg, plot, tooltip, gene, layout, xScale, regionMap };
};

/**
 * Main object for the GeneViewer visualization, containing methods to create, update, and destroy the visualization.
 */
class GeneViewerVisualization {
  private context: VisualizationContext;

  private state: ViewState;

  private setSelection: SetSelection;

  private layers: Layer[];

  private locationIndicator: ReturnType<typeof createLocationIndicator>;

  private zoomBehavior = d3.zoom<SVGGElement, unknown>();

  private transform = d3.zoomIdentity;

  private pendingFrame: number | null = null; // scheduled rescale

  /**
   * Creates a new GeneViewerVisualization instance and initializes the visualization.
   *
   * @param el The container element for the visualization.
   * @param gene The gene object containing probes and regions to be visualized.
   * @param visibleProbesets The list of probesets that should be visible in the visualization.
   * @param selection The current selection of probes and probeset.
   * @param setSelection A callback function to set the currently selected probes and probeset.
   * @param parallelProbesets The maximum number of probesets to display in parallel.
   * @param scaleFactor The scale factor for the visualization.
   * @param regionMap A mapping of region types to their display properties (color and label).
   */
  constructor(
    el: HTMLElement,
    gene: Gene,
    visibleProbesets: string[],
    selection: ProbeSelection,
    setSelection: SetSelection,
    parallelProbesets: number,
    scaleFactor: number,
    regionMap: RegionMap,
  ) {
    this.setSelection = setSelection;
    this.state = { visibleProbesetIds: [], selection };
    const layout = createLayout(
      gene,
      Math.min(parallelProbesets, Object.keys(gene.probes).length),
      scaleFactor,
    );
    this.context = createContext(el, gene, layout, regionMap);

    // Plot layers are drawn in the order they are created
    const indicatorGroup = this.context.plot.append('g');
    this.layers = [
      createProbesLayer(this.context, setSelection),
      createTracksLayer(this.context),
      createTranscriptsLayer(this.context),
      createBasesLayer(this.context),
      createLegendLayer(this.context),
      createAxisLayer(this.context),
    ];
    this.locationIndicator = createLocationIndicator(
      this.context,
      indicatorGroup,
    );
    this.layers.push(this.locationIndicator);

    this.setupInteractions();
    this.showProbesets(visibleProbesets);
  }

  private setupInteractions() {
    const { plot, layout, xScale } = this.context;
    const extent: [[number, number], [number, number]] = [
      [0, 0],
      [layout.scaledWidth, layout.height],
    ];
    const [start, end] = xScale.domain();

    this.zoomBehavior
      .scaleExtent([
        1,
        (end - start) / (MIN_VISIBLE_RANGE / layout.scaleFactor),
      ])
      .translateExtent(extent)
      .extent(extent)
      .on('zoom', event => this.onZoom(event));

    plot
      .call(this.zoomBehavior)
      // clicking empty space deselects all probes
      .on('click', () => this.setSelection({ probesetId: null, probeIds: [] }))
      // zoom instead of scrolling the page (some browsers default to passive wheel listeners)
      .on('wheel', (event: WheelEvent) => event.preventDefault(), {
        passive: false,
      });
  }

  private onZoom({
    transform,
    sourceEvent,
  }: d3.D3ZoomEvent<SVGGElement, unknown>) {
    this.transform = transform;
    if (sourceEvent instanceof MouseEvent) {
      this.locationIndicator.follow(sourceEvent);
      if (sourceEvent.type === 'mousemove') {
        forwardMouseDrag(sourceEvent, this.context.plot.node()!);
      }
    }

    if (sourceEvent) {
      // input events can fire several times per frame
      this.scheduleRescale();
    } else {
      // zoom transitions already run once per frame
      this.rescale();
    }
  }

  // Rescales in the next animation frame, at most once per frame.
  private scheduleRescale() {
    this.pendingFrame ??= requestAnimationFrame(() => {
      this.pendingFrame = null;
      this.rescale();
    });
  }

  private cancelRescale() {
    if (this.pendingFrame !== null) {
      cancelAnimationFrame(this.pendingFrame);
      this.pendingFrame = null;
    }
  }

  // Updates all zoom-dependent elements for the current zoom transform.
  private rescale() {
    this.cancelRescale(); // a scheduled rescale would do the same work again
    const zx = this.transform.rescaleX(this.context.xScale);
    this.layers.forEach(layer =>
      layer.rescale?.(zx, this.transform, this.state),
    );
  }

  // Smoothly zooms and pans to center the given probes.
  private zoomToProbes(probes: Probe[]) {
    if (probes.length === 0) {
      return;
    }
    const { plot, xScale, layout } = this.context;
    const start = xScale(Math.min(...probes.map(probe => probe.start)));
    const end = xScale(Math.max(...probes.map(probe => probe.end)));
    const scale = Math.min(
      (layout.scaledWidth / (end - start)) * 0.9, // leave some padding
      this.zoomBehavior.scaleExtent()[1],
    );

    plot
      .transition()
      .duration(2500)
      .ease(d3.easeCubicInOut)
      .call(
        this.zoomBehavior.transform,
        d3.zoomIdentity
          .translate(layout.scaledWidth / 2, 0)
          .scale(scale)
          .translate(-(start + end) / 2, 0),
      );
  }

  /**
   * Updates the list of visible probesets in the visualization.
   *
   * @param visibleProbesets The list of probesets that should be visible in the visualization.
   */
  public showProbesets(visibleProbesets: string[]) {
    this.state = {
      ...this.state,
      visibleProbesetIds: visibleProbesets.slice(
        0,
        this.context.layout.parallelProbesets,
      ),
    };
    this.layers.forEach(layer => layer.showProbesets?.(this.state));
    this.select(this.state.selection); // color and position the new probes
  }

  /**
   * Updates the currently selected probe in the visualization.
   *
   * @param selection The selected probe and probeset.
   * @param zoomIntoProbes A boolean indicating whether to smoothly zoom into the selected probe. Defaults to false.
   */
  public select(selection: ProbeSelection, zoomIntoProbes: boolean = false) {
    this.state = { ...this.state, selection };
    this.layers.forEach(layer => layer.select?.(this.state));
    if (zoomIntoProbes) {
      this.zoomToProbes(getSelectedProbes(this.context.gene.probes, selection));
    }
    this.rescale(); // e.g. the shown probe bases depend on the selection
  }

  /**
   * Exports the current visualization as an SVG file named "gene_viewer.svg".
   */
  public export() {
    exportSVG(this.context.svg.node() as SVGSVGElement, 'gene_viewer.svg');
  }

  /**
   * Cleans up the visualization by removing all SVG elements and tooltips, and clearing the context for the given element.
   */
  public destroy() {
    this.cancelRescale();
    this.context.svg.selectAll('*').remove();
    this.context.tooltip.remove();
  }
}

export default GeneViewerVisualization;
