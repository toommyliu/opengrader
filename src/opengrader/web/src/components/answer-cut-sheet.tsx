import { useRef, useState, type PointerEvent } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { Crosshair, Eraser, LoaderCircle, Maximize } from 'lucide-react';
import { cn } from 'cn';
import { pageImageUrl, saveAnswerCut, type AnswerCuts } from '@/api/cuts';
import {
  WHOLE_PAGE,
  boxBetween,
  boxStyle,
  isUsable,
  questionLabel,
  segmentsFrom,
  shareOf,
  type ShareBox,
} from '@/lib/answer-cuts';
import { ErrorAlert } from './error-alert';
import { Button } from './ui/button';
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetFooter,
  SheetHeader,
  SheetTitle,
} from './ui/sheet';

/**
 * Draw where a question's answer is on the student's own pages: one box per
 * page, on as many pages as the answer runs over. Saving cuts the crop
 * again from the student's PDF and clears its old reading; the grade stays.
 */
export function AnswerCutSheet({
  assignmentId,
  submissionId,
  questionId,
  cuts,
  open,
  onOpenChange,
}: {
  assignmentId: string;
  submissionId: number;
  questionId: string;
  cuts: AnswerCuts;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const current = cuts.questions.find((q) => q.question_id === questionId);
  const firstPage = current?.segments[0]?.page ?? 1;
  const [page, setPage] = useState(firstPage);
  const [boxes, setBoxes] = useState<Map<number, ShareBox>>(new Map());
  const [drag, setDrag] = useState<ShareBox | null>(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const start = useRef<{ x: number; y: number } | null>(null);
  const client = useQueryClient();
  const label = questionLabel(questionId);
  const pages = Array.from({ length: cuts.page_count }, (_, i) => i + 1);
  const drawn = boxes.get(page);
  const others = cuts.questions.filter((q) => q.question_id !== questionId);

  function reset(nextOpen: boolean) {
    if (nextOpen) {
      setPage(firstPage);
      setBoxes(new Map());
      setError(null);
    }
    onOpenChange(nextOpen);
  }

  function setBox(target: number, box: ShareBox | null) {
    setBoxes((previous) => {
      const next = new Map(previous);
      if (box) next.set(target, box);
      else next.delete(target);
      return next;
    });
  }

  function onPointerDown(event: PointerEvent<HTMLDivElement>) {
    if (event.button !== 0) return;
    event.currentTarget.setPointerCapture(event.pointerId);
    start.current = shareOf(event, event.currentTarget.getBoundingClientRect());
    setDrag(null);
  }

  function onPointerMove(event: PointerEvent<HTMLDivElement>) {
    if (!start.current) return;
    const here = shareOf(event, event.currentTarget.getBoundingClientRect());
    setDrag(boxBetween(start.current, here));
  }

  function onPointerUp(event: PointerEvent<HTMLDivElement>) {
    if (!start.current) return;
    const here = shareOf(event, event.currentTarget.getBoundingClientRect());
    const box = boxBetween(start.current, here);
    start.current = null;
    setDrag(null);
    if (isUsable(box)) setBox(page, box);
  }

  async function save() {
    setSaving(true);
    setError(null);
    try {
      const saved = await saveAnswerCut(
        assignmentId,
        submissionId,
        questionId,
        segmentsFrom(boxes)
      );
      client.setQueryData(
        ['assignments', assignmentId, 'cuts', submissionId],
        saved
      );
      await client.invalidateQueries({
        queryKey: ['assignments', assignmentId, 'answers', submissionId],
      });
      onOpenChange(false);
    } catch (caught) {
      setError(caught);
    } finally {
      setSaving(false);
    }
  }

  const segments = segmentsFrom(boxes);
  return (
    <Sheet open={open} onOpenChange={reset}>
      <SheetContent className="gap-0 overflow-y-auto text-sm data-[side=right]:w-full data-[side=right]:sm:max-w-3xl">
        <SheetHeader>
          <SheetTitle className="text-base">
            Where is the answer to {label}?
          </SheetTitle>
          <SheetDescription className="text-sm">
            Drag a box around the answer. If it runs onto another page, open
            that page and draw a box there too. Saving cuts the answer again
            from the student’s pages and clears its old reading; any grade
            already given is kept.
          </SheetDescription>
        </SheetHeader>

        <div className="flex flex-col gap-3 px-4 pb-4">
          <div
            className="flex flex-wrap items-center gap-2"
            role="group"
            aria-label="Pages"
          >
            {pages.map((number) => (
              <Button
                key={number}
                size="sm"
                variant={number === page ? 'default' : 'outline'}
                aria-pressed={number === page}
                onClick={() => setPage(number)}
              >
                Page {number}
                {boxes.has(number) && (
                  <Crosshair aria-label="has a box" className="ms-1" />
                )}
              </Button>
            ))}
            <span className="ms-auto flex gap-2">
              <Button
                size="sm"
                variant="outline"
                onClick={() => setBox(page, WHOLE_PAGE)}
              >
                <Maximize aria-hidden="true" />
                Whole page
              </Button>
              <Button
                size="sm"
                variant="ghost"
                disabled={!drawn}
                onClick={() => setBox(page, null)}
              >
                <Eraser aria-hidden="true" />
                Clear this page
              </Button>
            </span>
          </div>

          <div
            className="relative cursor-crosshair touch-none border bg-white select-none"
            onPointerDown={onPointerDown}
            onPointerMove={onPointerMove}
            onPointerUp={onPointerUp}
            onPointerCancel={() => {
              start.current = null;
              setDrag(null);
            }}
          >
            <img
              key={page}
              src={pageImageUrl(assignmentId, submissionId, page)}
              alt={`Page ${page} of the student’s submission`}
              className="block w-full"
              draggable={false}
            />
            {others.flatMap((other) =>
              other.segments
                .filter((segment) => segment.page === page)
                .map((segment, index) => (
                  <div
                    key={`${other.question_id}-${index}`}
                    className="pointer-events-none absolute border border-dashed border-muted-foreground/40"
                    style={boxStyle(segment.box)}
                  >
                    <span className="absolute top-0 left-0 bg-background/80 px-1 text-[10px] text-muted-foreground">
                      {questionLabel(other.question_id)}
                    </span>
                  </div>
                ))
            )}
            {!drawn &&
              current?.segments
                .filter((segment) => segment.page === page)
                .map((segment, index) => (
                  <div
                    key={`current-${index}`}
                    className={cn(
                      'pointer-events-none absolute border-2 border-dashed',
                      current.found ? 'border-primary/60' : 'border-amber-500'
                    )}
                    style={boxStyle(segment.box)}
                  >
                    <span className="absolute top-0 left-0 bg-background/80 px-1 text-[10px]">
                      Now
                    </span>
                  </div>
                ))}
            {(drag ?? drawn) && (
              <div
                className="pointer-events-none absolute border-2 border-primary bg-primary/10"
                style={boxStyle(drag ?? drawn!)}
              />
            )}
          </div>
          {error !== null && (
            <ErrorAlert error={error} title="The answer was not moved" />
          )}
        </div>

        <SheetFooter className="flex-row justify-end gap-2">
          <Button variant="outline" onClick={() => reset(false)}>
            Cancel
          </Button>
          <Button disabled={!segments.length || saving} onClick={save}>
            {saving && (
              <LoaderCircle className="animate-spin" aria-hidden="true" />
            )}
            {segments.length > 1
              ? `Use these ${segments.length} boxes`
              : 'Use this box'}
          </Button>
        </SheetFooter>
      </SheetContent>
    </Sheet>
  );
}
