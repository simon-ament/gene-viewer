import * as d3 from 'd3';
import type { Gene, ProbeSelection } from '../types.js';
import type { Layer, ViewState, VisualizationContext } from '../context.js';
import { PADDING_TOP } from '../layout.js';

type Group = d3.Selection<SVGGElement, unknown, null, unknown>;

type LegendItem = { label: string; color: string };

const ROW_HEIGHT = 15;

// Appends a text line at the given y position
const addText = (
  group: Group,
  y: number,
  text: string,
  fontSize = '10px',
  bold = false,
) =>
  group
    .append('text')
    .attr('y', y)
    .attr('font-size', fontSize)
    .attr('font-weight', bold ? 'bold' : null)
    .attr('fill', 'var(--text-color, #000)')
    .text(text);

// Draws a titled row of colored legend items
const drawLegendRow = (
  group: Group,
  y: number,
  title: string,
  className: string,
  items: LegendItem[],
) => {
  addText(group, y, title, '10px', true);

  let widthOffset = 0;
  for (const { label, color } of items) {
    const item = group
      .append('g')
      .attr('class', className)
      .attr('transform', `translate(${50 + widthOffset}, ${y})`);

    item
      .append('rect')
      .attr('y', -6)
      .attr('width', 6)
      .attr('height', 6)
      .attr('fill', color);

    const text = item
      .append('text')
      .attr('x', 10)
      .attr('font-size', '10px')
      .attr('fill', 'var(--text-color, #000)')
      .text(label);

    widthOffset += text.node()!.getBBox().width + 20;
  }
};

const drawHeader = (headerGroup: Group, gene: Gene) => {
  headerGroup.attr('transform', `translate(0, 15)`);

  addText(headerGroup, 0, `Gene: ${gene.id}`, '20px', true);
  addText(
    headerGroup,
    15,
    `Species: ${gene.species || 'N/A'} | Source: ${gene.source || 'N/A'}`,
  );
  addText(
    headerGroup,
    28,
    `Location: ${gene.seq_id}:${gene.start}-${gene.end}`,
  );
  addText(headerGroup, 41, `Strand: ${gene.strand}`);
};

const probeLegendItems = (selection: ProbeSelection): LegendItem[] => {
  const items = [{ label: 'Probe', color: 'steelblue' }];
  if (selection.probeIds.length > 0) {
    items.push({ label: 'Selected Probe', color: 'orange' });
    // TODO: allow automated detection of covered transcripts based on probe selection
    items.push({
      label: 'Transcript Covered by Selected Probe(s)',
      color: '#22bd28',
    });
  }
  return items;
};

// Region types from the region map that occur in this gene
const regionLegendItems = (
  gene: Gene,
  context: VisualizationContext,
): LegendItem[] => {
  const regions = Object.values(gene.regions ?? {});
  return Object.keys(context.regionMap)
    .filter(regionType =>
      regions.some(transcriptRegions =>
        transcriptRegions.some(region => region.type === regionType),
      ),
    )
    .map(regionType => context.regionMap[regionType]);
};

const drawFooter = (
  footerGroup: Group,
  gene: Gene,
  { selection, visibleProbesetIds }: ViewState,
  context: VisualizationContext,
) => {
  footerGroup.selectAll('*').remove();
  footerGroup.attr(
    'transform',
    `translate(0, ${context.layout.height + PADDING_TOP + 30})`,
  );

  let y = 0;
  const hasProbes = visibleProbesetIds.some(
    probesetId => gene.probes[probesetId]?.length > 0,
  );
  if (hasProbes) {
    drawLegendRow(
      footerGroup,
      y,
      'Probes:',
      'probe-item',
      probeLegendItems(selection),
    );
    y += ROW_HEIGHT;
  }

  const regionItems = regionLegendItems(gene, context);
  if (regionItems.length > 0) {
    drawLegendRow(footerGroup, y, 'Regions:', 'region-item', regionItems);
  }
};

// Gene information above the plot, and a color legend below it
export const createLegendLayer = (context: VisualizationContext): Layer => {
  const header = context.svg.append('g').attr('class', 'header');
  const footer = context.svg.append('g').attr('class', 'footer');
  drawHeader(header, context.gene);

  return {
    select: state => {
      drawFooter(footer, context.gene, state, context);
    },
  };
};
