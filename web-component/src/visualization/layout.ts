import type { Gene } from './types.js';

// Sizes in px, before applying the scale factor
const WIDTH = 800;
export const PROBE_HEIGHT = 20;
const TRANSCRIPT_HEIGHT = 10;
export const TRANSCRIPT_MARKER_WIDTH = 8;
export const TRACK_HEIGHT = 15;
export const MIN_PROBE_WIDTH = 2;
const GAP = 50; // between probes and transcripts
const BASE_HEIGHT = 15; // above transcripts when no probes are present
const AXIS_HEIGHT = 20;

export const PADDING_LEFT = 70;
const PADDING_RIGHT = 0;
export const PADDING_TOP = 70;
const PADDING_BOTTOM = 50;

const clamp = (value: number, min: number, max: number) =>
  Math.max(min, Math.min(max, value));

// Computes the dimensions and row positions of the visualization (relative to the top of the plot area, i.e. without PADDING_TOP).
export const createLayout = (
  gene: Gene,
  parallelProbesets: number,
  scaleFactor: number,
) => {
  const probesHeight = parallelProbesets * PROBE_HEIGHT;
  const transcriptsTop =
    probesHeight + (parallelProbesets >= 1 ? GAP : BASE_HEIGHT);
  const parallelTranscripts = Object.keys(gene.regions).length;
  const transcriptGrowFactor = clamp(2.5 - parallelTranscripts * 0.1, 1.3, 2);
  const tracksTop =
    transcriptsTop +
    parallelTranscripts * TRANSCRIPT_HEIGHT * transcriptGrowFactor;
  const axisTop = tracksTop + Object.keys(gene.tracks).length * TRACK_HEIGHT;
  const height = axisTop + AXIS_HEIGHT;
  const scaledWidth = WIDTH / scaleFactor;

  return {
    parallelProbesets,
    scaleFactor,
    /** Size of the plot area */
    scaledWidth,
    height,
    /** Size of the whole SVG, including paddings */
    svgWidth: scaledWidth + PADDING_LEFT + PADDING_RIGHT,
    svgHeight: height + PADDING_TOP + PADDING_BOTTOM,

    probesetY: (index: number) => index * PROBE_HEIGHT,
    transcriptY: (index: number) =>
      transcriptsTop + index * TRANSCRIPT_HEIGHT * transcriptGrowFactor,
    trackY: (index: number) => tracksTop + index * TRACK_HEIGHT,
    axisY: axisTop,
    transcriptInnerHeight: TRANSCRIPT_HEIGHT,
    transcriptOuterHeight: TRANSCRIPT_HEIGHT * transcriptGrowFactor,

    // Elements in the gap between probes and transcripts
    probeBasesY: probesHeight + 15,
    bindingTop: probesHeight + 20,
    bindingBottom: transcriptsTop - 15,
    positionLabelY: probesHeight + GAP / 2 + 5,
    referenceBasesY: transcriptsTop - 2,
  };
};

export type Layout = ReturnType<typeof createLayout>;
