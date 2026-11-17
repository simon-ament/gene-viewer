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
