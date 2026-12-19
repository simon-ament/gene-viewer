import * as d3 from 'd3';
import type { Gene, ProbeSelection } from '../types.js';
import type { Layer, VisualizationContext } from '../context.js';
import { PADDING_TOP } from '../layout.js';

const drawHeader = (
  headerGroup: d3.Selection<SVGGElement, unknown, null, unknown>,
  gene: Gene,
) => {
  // Legend group for probe types and region types
  headerGroup.attr('transform', `translate(0, 15)`);

  // Header for legend (gene name, species, source)
  headerGroup
    .append('text')
    .attr('y', 0)
    .attr('font-size', '20px')
    .attr('font-weight', 'bold')
    .attr('fill', 'var(--text-color, #000)')
    .text(`Gene: ${gene.id}`);

  headerGroup
    .append('text')
    .attr('y', 15)
    .attr('font-size', '10px')
    .attr('fill', 'var(--text-color, #000)')
    .text(
      `Species: ${gene.species || 'N/A'} | Source: ${gene.source || 'N/A'}`,
    );

  headerGroup
    .append('text')
    .attr('y', 28)
    .attr('font-size', '10px')
    .attr('fill', 'var(--text-color, #000)')
    .text(`Location: ${gene.seq_id}:${gene.start}-${gene.end}`);

  headerGroup
    .append('text')
    .attr('y', 41)
    .attr('font-size', '10px')
    .attr('fill', 'var(--text-color, #000)')
    .text(`Strand: ${gene.strand}`);
};

const drawFooter = (
  footerGroup: d3.Selection<SVGGElement, unknown, null, unknown>,
  gene: Gene,
  selection: ProbeSelection,
  context: VisualizationContext,
) => {
  // remove any existing legend items
  footerGroup.selectAll('*').remove();

  // Legend group for probe types and region types
  footerGroup.attr(
    'transform',
    `translate(0, ${context.layout.height + PADDING_TOP + 30})`,
  );

  footerGroup
    .append('text')
    .attr('y', 0)
    .attr('font-size', '10px')
    .attr('font-weight', 'bold')
    .attr('fill', 'var(--text-color, #000)')
    .text('Probes:');

  footerGroup
    .append('text')
    .attr('y', 15)
    .attr('font-size', '10px')
    .attr('font-weight', 'bold')
    .attr('fill', 'var(--text-color, #000)')
    .text('Regions:');

  // create legend items for probes
  const probeLegendItems = [
    {
      label: 'Probe',
      color: 'steelblue',
    },
  ];
  if (selection.probeIds.length > 0) {
    probeLegendItems.push({
      label: 'Selected Probe',
      color: 'orange',
    });
    // TODO: allow automated detection of covered transcripts based on probe selection
    probeLegendItems.push({
      label: 'Transcript Covered by Selected Probe(s)',
      color: '#22bd28',
    });
  }

  let widthOffset = 0;
  for (const probeLegendItem of probeLegendItems) {
    const probeItem = footerGroup
      .append('g')
      .attr('class', 'probe-item')
      .attr('transform', `translate(${50 + widthOffset}, 0)`);

    probeItem
      .append('rect')
      .attr('y', -6)
      .attr('width', 6)
      .attr('height', 6)
      .attr('fill', probeLegendItem.color);

    const probeText = probeItem
      .append('text')
      .attr('x', 10)
      .attr('font-size', '10px')
      .attr('fill', 'var(--text-color, #000)')
      .text(probeLegendItem.label);

    widthOffset += probeText.node()!.getBBox().width + 20;
  }

  // create legend items for each region type
  const visibleRegionTypes = Object.keys(context.regionMap).filter(
    regionType =>
      gene.regions &&
      Object.values(gene.regions).some(regions =>
        regions.some(region => region.type === regionType),
      ),
  );

  widthOffset = 0;
  for (const regionType of visibleRegionTypes) {
    const regionItem = footerGroup
      .append('g')
      .attr('class', 'region-item')
      .attr('transform', `translate(${50 + widthOffset}, 15)`);

    regionItem
      .append('rect')
      .attr('y', -6)
      .attr('width', 6)
      .attr('height', 6)
      .attr('fill', context.regionMap[regionType].color);

    const regionText = regionItem
      .append('text')
      .attr('x', 10)
      .attr('font-size', '10px')
      .attr('fill', 'var(--text-color, #000)')
      .text(context.regionMap[regionType].label);

    widthOffset += regionText.node()!.getBBox().width + 20;
  }
};

// Gene information above the plot, and a color legend below it
export const createLegendLayer = (context: VisualizationContext): Layer => {
  const header = context.svg.append('g').attr('class', 'header');
  const footer = context.svg.append('g').attr('class', 'footer');
  drawHeader(header, context.gene);

  return {
    select: ({ selection }) => {
      drawFooter(footer, context.gene, selection, context);
    },
  };
};
