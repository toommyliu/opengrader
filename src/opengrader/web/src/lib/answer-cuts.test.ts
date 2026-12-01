import { describe, expect, it } from 'vitest';
import {
  boxBetween,
  isUsable,
  questionLabel,
  segmentsFrom,
  shareOf,
  type ShareBox,
} from './answer-cuts';

describe('answer cuts', () => {
  it('makes the same box whichever way it was dragged, kept on the page', () => {
    expect(boxBetween({ x: 0.8, y: 0.9 }, { x: 0.2, y: 0.1 })).toEqual([
      0.2, 0.1, 0.8, 0.9,
    ]);
    expect(boxBetween({ x: -0.5, y: 0.2 }, { x: 1.4, y: 0.6 })).toEqual([
      0, 0.2, 1, 0.6,
    ]);
  });

  it('reads a pointer position as shares of the page image', () => {
    const rect = { left: 100, top: 50, width: 400, height: 200 };
    expect(shareOf({ clientX: 300, clientY: 150 }, rect)).toEqual({
      x: 0.5,
      y: 0.5,
    });
  });

  it('drops a click that drew no box and sends the rest in page order', () => {
    const boxes = new Map<number, ShareBox>([
      [3, [0, 0.1, 1, 0.4]],
      [1, [0, 0.5, 1, 1]],
      [2, [0.5, 0.5, 0.505, 0.9]],
    ]);
    expect(isUsable([0.5, 0.5, 0.505, 0.9])).toBe(false);
    expect(segmentsFrom(boxes).map((s) => s.page)).toEqual([1, 3]);
  });

  it('names questions the way the paper does', () => {
    expect(questionLabel('q3')).toBe('Question 3');
    expect(questionLabel('q12b')).toBe('Question 12b');
    expect(questionLabel('other')).toBe('other');
  });
});
