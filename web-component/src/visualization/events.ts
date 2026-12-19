// eslint-disable-next-line no-undef
export interface MouseDragEventInit extends EventInit {
  sourceEvent: MouseEvent;
}

export class MouseDragEvent extends Event {
  declare readonly type: 'mousedrag';

  readonly sourceEvent: MouseEvent;

  constructor({ sourceEvent, ...eventInit }: MouseDragEventInit) {
    super('mousedrag', eventInit);
    this.sourceEvent = sourceEvent;
  }
}

// d3-zoom captures mousemove while dragging, so re-dispatch it to the hovered element as mousedrag.
export const forwardMouseDrag = (event: MouseEvent, node: Node) => {
  const root = node.getRootNode();
  if (root instanceof ShadowRoot) {
    root
      .elementFromPoint(event.clientX, event.clientY)
      ?.dispatchEvent(
        new MouseDragEvent({ sourceEvent: event, bubbles: true }),
      );
  }
};
