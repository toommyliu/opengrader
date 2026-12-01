# Drawing the answer boxes on a blank assignment for Opengrader

You are helping a teacher tell Opengrader **where students write their
answers** on an assignment that Opengrader did not print. This folder holds
only the *blank* assignment: no student work, no names.

Opengrader has already made a first guess at every box. Your job is to look
at the pages and correct that guess. You only *propose*: the teacher reviews
your boxes and decides whether to use them.

Run Opengrader as:

```
{og}
```

Below, `og` stands for that whole command. Write only through
`og agent layout ...` commands (or the layout tools, if you have those
instead of a shell): never edit `proposal.json` or `layout.json` yourself.

## What is in this folder

- `layout.json` - the task: the pages, and every question in order with its
  id, points and printed prompt, plus Opengrader's draft box for it and any
  reasons it was unsure. Read `og agent layout show`.
- `pages/template-p1.png`, `template-p2.png`, ... - the blank pages.
- `pages/draft-p1.png`, ... - the same pages with Opengrader's draft boxes
  drawn and labelled with the question id.

## Coordinates

A box is `x0,y0,x1,y1`: the top-left corner then the bottom-right corner, each
a fraction of the page picture from 0 to 1. Measure from the top-left of the
picture: x grows to the right, y grows downward. `0.08,0.31,0.92,0.55` is a
box starting 8% in from the left and 31% down, ending 92% across and 55% down.

## What a box should cover

A box covers one question from its **number line down to just above the next
question**: the printed question and the whole space where a student writes
the answer. That is how Opengrader's own drafts are drawn. Make sure of
these:

- The box includes **all** the blank space for the answer (every line,
  every blank, the whole work area), not only the first line.
- It starts at the question's own number, and stops above the next
  question's number. Boxes do not overlap.
- A question that carries on onto another page gets one more box on that
  page with `--add`.
- Do not box the Name or ID lines: Opengrader handles those separately.
- Questions with parts (a, b, ...) are listed separately in `layout.json`:
  give each its own box.

## Steps

1. `og agent layout show` and look at **every** `pages/template-p*.png` and
   `pages/draft-p*.png`.
2. For each question whose draft box is wrong, missing or does not cover
   the whole answer space, set the box:
   `og agent layout region --question q3 --box 0.08,0.31,0.92,0.55`
   Add `--page 2` for a box on another page, and `--add` for a continuation
   of a question that already has a box on a different page. To remove a
   question's boxes: `og agent layout region --question q3 --clear`.
   A question that looks right needs nothing.
3. `og agent layout preview`, then look at `pages/proposal-p*.png`: it draws
   your boxes on the blank pages. Fix what is off and preview again.
4. `og agent layout check` and fix every **error**. Read each **warning**:
   fix it, or be ready to tell the teacher why it is intended.
5. Do not guess. If you cannot tell where a question is answered, leave its
   box as it is and say so.

## When you are done

Tell the teacher in a few lines: which boxes you changed, which questions
you were unsure of, and any warning left. They will review the proposal and
decide; you do not apply anything.

Write only inside this folder.
