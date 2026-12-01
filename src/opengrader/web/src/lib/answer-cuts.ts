/** A box on a page as shares of its width and height: x0, y0, x1, y1. */
export type ShareBox = [number, number, number, number];

/** Smaller than this is a slip of the mouse, not an answer (the server agrees). */
export const MIN_BOX = 0.01;

const clamp = (value: number) => Math.min(1, Math.max(0, value));

/** The box between two pointer positions, whichever way it was dragged. */
export function boxBetween(
  start: { x: number; y: number },
  end: { x: number; y: number }
): ShareBox {
  return [
    clamp(Math.min(start.x, end.x)),
    clamp(Math.min(start.y, end.y)),
    clamp(Math.max(start.x, end.x)),
    clamp(Math.max(start.y, end.y)),
  ];
}

export function isUsable(box: ShareBox) {
  return box[2] - box[0] >= MIN_BOX && box[3] - box[1] >= MIN_BOX;
}

export const WHOLE_PAGE: ShareBox = [0, 0, 1, 1];

/** A pointer position inside an element, as shares of its size. */
export function shareOf(
  event: { clientX: number; clientY: number },
  rect: { left: number; top: number; width: number; height: number }
) {
  return {
    x: clamp((event.clientX - rect.left) / rect.width),
    y: clamp((event.clientY - rect.top) / rect.height),
  };
}

/** One box per page, read in page order: what is sent to the server. */
export function segmentsFrom(boxes: Map<number, ShareBox>) {
  return [...boxes.entries()]
    .filter(([, box]) => isUsable(box))
    .sort(([a], [b]) => a - b)
    .map(([page, box]) => ({ page, box }));
}

/** CSS for a box drawn over a page image. */
export function boxStyle(box: readonly number[]) {
  const [x0, y0, x1, y1] = box;
  return {
    left: `${x0 * 100}%`,
    top: `${y0 * 100}%`,
    width: `${(x1 - x0) * 100}%`,
    height: `${(y1 - y0) * 100}%`,
  };
}

/** "Question 3b" for q3b. */
export function questionLabel(questionId: string) {
  const match = /^q(\d+)([a-z]?)$/.exec(questionId);
  return match ? `Question ${match[1]}${match[2]}` : questionId;
}
