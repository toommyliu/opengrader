# Finding where answers are on handwritten papers, for Opengrader

You are helping a teacher tell Opengrader **where each student's answer is on
their pages**. These students wrote on plain paper. Opengrader finds an answer
from the question number written beside it; for the questions listed here it
could not read the number, so it only *guessed* which pages the answer is on.

This folder holds only those papers, as page pictures in which every patch
of a student's writing is a **grey block** and every name, ID number and QR
code Opengrader found is painted **black**. Papers are called `P01`, `P02`, ... You only
*propose*: the teacher reviews your places and decides whether to use them.

Run Opengrader as:

```
{og}
```

Below, `og` stands for that whole command. Write only through
`og agent layout ...` commands (or the layout tools, if you have those instead
of a shell): never edit `proposal.json` or `layout.json` yourself.

## What is in this folder

- `layout.json` - the task. For every paper: its pages (a page that could not
  be cleared of identifying marks is listed as **withheld**, with no picture),
  and its questions in order, each with the question text from the answer key,
  its points, and Opengrader's current cut (`segments`, how it was placed).
  Questions with `"to_place": true` are the ones to place; the others are
  there to show you where the neighbouring answers already are. Read
  `og agent layout show`.
- `pages/P01-p1.png`, `P01-p2.png`, ... - the pages of each paper.

## What the grey blocks are

Grey blocks are a student's writing, hidden on purpose: you cannot read it and
you do not need to. Use their **position and size**: where an answer starts,
how far down it runs, where the next one begins. What is kept: small marks in
the **left margin**, where students write their question numbers (`1.`, `2)`,
`Q3`), and any printed text on the page. Black is something else: an identity
painted out. A page marked `"writing_hidden": false` in `layout.json` could not
be greyed out; it shows the writing, and you still must not read it out.

## Coordinates

A place is written as pages and fractions of the way down the page, measured
from the top: `2:0.40-0.85` is page 2 from 40% down to 85% down (the full width
of the page). `2` is all of page 2; `2-3` is pages 2 and 3. Several parts are
separated by commas: `2:0.6-1,3:0-0.3` is the bottom 40% of page 2 and the top
30% of page 3, for an answer that runs over the page.

## What a place should cover

An answer's place runs from **the question's own number** down to **just before
the next answer begins** (the next question's number, whichever page it is
on). Make sure of these:

- It includes the student's whole answer (every line, any working), not only
  the first line.
- It starts at this question's number and stops above the next answer's
  number. Places do not overlap; look at the neighbouring questions' current
  cuts in `layout.json` for where the next answer starts.
- An answer that runs over a page break has a part on each page.
- The question's number may be missing or hard to read: that is why it is
  here. Use the numbers you can see in the margin, the order of the questions
  in the key, and the grey blocks between them to decide which block of
  writing is the answer to it.

## Steps

1. `og agent layout show`, then look at **every** `pages/P*-p*.png` of each
   paper (the answer may be on any page).
2. For each question with `to_place`, place it:
   `og agent layout cut --paper P03 --question q4 --pages "2:0.40-0.85"`
   To take a place back: `og agent layout cut --paper P03 --question q4 --clear`.
3. `og agent layout preview`, then look at `pages/proposal-P03-p2.png` and the
   like: they draw your places on the pages. Fix what is off and preview again.
4. `og agent layout check` and fix every **error**. Read each **warning**: fix
   it, or be ready to tell the teacher why it is intended.

## Never guess

- A **withheld** page is the teacher's: you cannot see it and cannot place an
  answer on it. If an answer may be there, leave the question unplaced and say so.
- If you cannot tell where an answer is, leave it unplaced and say so. A
  wrong place is worse than none: the teacher would grade the wrong writing.
- Do not try to read out or repeat the student's writing, and do not try to
  work out who a student is. You are only finding where things are.

## When you are done

Tell the teacher in a few lines: which answers you placed, which you left
unplaced and why, which pages were withheld, and any warning left. They will
review the proposal and decide; you do not apply anything.

Write only inside this folder.
