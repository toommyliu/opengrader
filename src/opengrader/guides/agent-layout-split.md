# Finding where each student's paper starts in a scan, for Opengrader

You are helping a teacher tell Opengrader **which scan page is the first page of
each student's paper**. The teacher scanned a stack of papers into one PDF.
Opengrader cuts it into one PDF per student, mostly by the page numbers printed
on the pages; here it could not tell, or its cut looks wrong. You only
*propose*: the teacher reviews your marks and decides whether to use them.

Run Opengrader as:

```
{og}
```

Below, `og` stands for that whole command. Write only through
`og agent layout ...` commands (or the layout tools, if you have those instead
of a shell): never edit `proposal.json` or `layout.json` yourself.

## What is in this folder

- `layout.json` - the task. Read it with `og agent layout show`. It says why help
  was asked (`why_help`), how many pages a paper should have (`expected`, when
  known), where the present split puts each paper (`current_split`, when the scan
  was already cut), and one entry per scan page in `pages`.
- `pages/page-0001.png`, `page-0002.png`, ... - every scan page, numbered by its
  place in the scan (page 1 is the first page of the scan). They are small, on
  purpose: you are only finding where papers begin, not reading anyone's work.

## What the grey and black blocks are

- **Grey blocks are a student's writing**, hidden on purpose: you cannot read
  it and you do not need to. Use their position and size (a page full of
  answers, a nearly empty page, a scratch sheet covered in grey).
- **Printed text is kept**: the title, the questions and the page number
  printed on each page. A scratch sheet or extra page, which has no print, is
  all grey blocks.
- **Black** is an identity painted out (a name, an ID number, a QR code).
- A page with `"writing_hidden": false` in `layout.json` could not be greyed
  out (Opengrader could not tell its print from the writing; `layout.json`'s
  `writing_not_hidden` says why). It shows the writing: do not read it out.

## What the facts on each page mean

- `printed_page` - the page number Opengrader read printed on the page (a paper's
  own "1", "2", ...). Missing when it could not read one. It can be wrong: look.
- `matched_printed_page` - `false` means the page matched no printed page of the
  assignment: probably a blank sheet, scratch paper or a page from another
  document. Missing when Opengrader has not read this scan's pages.
- `qr_page` - the page number inside the page's own QR code, when it has one.
- `blank` - almost no ink on the page.
- `writing_hidden` - `true` when the student's writing on the page is greyed
  out (see above).
- `current_paper` - which paper the present split puts this page in.
- `withheld` - the picture was not given to you (it could not be cleared of
  identifying marks) and has a `reason`. The page still exists; count it.

Page numbers you write are always **scan pages** (the number in `page-0007.png`,
and `page` in `layout.json`), never the number printed on the paper.

## How to tell where a paper starts

- A paper's first page often has a **Name line** (painted over, so you will see a
  grey or black bar) and a printed page number "1", or a title and instructions.
- Papers are **usually the same length** (see `expected`). Use that to check your
  marks, but a student may hand in an extra sheet or miss one: do not force a cut
  to be even when the pages say otherwise.
- **Scratch sheets and blank pages belong to the paper before them.** A paper
  starts on a first page, never on a blank or scratch page.
- A page read as "1" that is in the middle of a run of pages is usually the start
  of a paper, even if it is not where the present split cut.

## Steps

1. `og agent layout show`, then look at the pages (`pages/page-*.png`). Look at
   all of them, or at least every page that could be a first page.
2. Say where the papers start, as the whole list of scan pages:
   `og agent layout split --starts 1,7,13,19 --note "page 31 was unclear"`
   The first start is always page 1. Each time you run it, the new list replaces
   the old one. The starting list is the present split, if there is one: fix only
   what is wrong.
3. `og agent layout preview`, then look at `pages/proposal-p1.png`, `proposal-p2.png`
   and the like: one sheet per paper, its pages side by side. Check each sheet
   is one student's paper, in order, and that no sheet holds two first pages.
4. `og agent layout check` and fix every **error**. Read each **warning**: fix
   it, or be ready to tell the teacher why it is intended.
5. Tell the teacher what you did (see the end).

## Never guess

- A **withheld** page is the teacher's: you cannot see it. If a paper may start
  on one, say which page and why you could not tell, instead of marking it as if
  you had looked.
- If you cannot tell whether a page starts a paper, say so in `--note` and in
  your summary. A wrong start moves every paper after it.
- Do not try to read out or repeat what a student wrote, and do not try to work
  out who a student is. You are only finding where papers begin.

## When you are done

Tell the teacher in a few lines: how many papers you marked and how long each is,
which starts you were unsure of and why, which pages were withheld, which
differences from the present split you made, and any warning left. They will
review the proposal and decide; you do not apply anything, and nothing is cut
until the teacher uses your marks and runs Opengrader again.

Write only inside this folder.
