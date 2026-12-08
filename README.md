# POLI 450B: Political Methodology II (Causal Inference)

The course website for POLI 450B at Stanford, Winter 2027 (Yiqing Xu). Built like the POLI 450A site
([regression-lectures](https://github.com/xuyiqing/regression-lectures)): Quarto pages in `site/`,
rendered to `docs/`, published by GitHub Pages at <https://teaching.yiqingxu.org/causal-lectures/>.

Students get the course materials here: the syllabus, slides, worksheets and tutorial questions. Problem sets,
their data and their solutions are on Canvas (Yiqing, 2026-12-07), so this site does not carry them.

**Live since 2026-12-07 with the syllabus only** (Yiqing: "make the course website now ... and only put out
the syllabus"). The front page shows the syllabus link and a note on when materials appear; the lecture and
problem-set tables of the Dec 1 draft are not on the page. To post class materials, add the lecture table
back to `site/index.qmd` (`{{< include _lectures.md >}}`) and run `release.py` on or after each Sunday.
Tutorial questions are not in `release.py` yet.

## The release rule

The materials for a class appear on the **Sunday night before it** (6:00 pm Pacific), never earlier.

This repository is public, so a file that is not due yet must never enter it. `pdf/` holds only
released files, and `site/release.py` is the only thing that writes there. It copies a file from the
course folder (Dropbox, private) into `pdf/` once its release time has passed, rewrites the tables on
the front page (a file not yet posted shows its posting date in grey), and renders `docs/`.

```bash
python3 site/release.py --check            # what is due, what waits; changes nothing
python3 site/release.py                    # post what is due now and render docs/
python3 site/release.py --commit --push    # the same, then publish
python3 site/release.py --as-of "2027-02-05 09:00"   # the site as of that time, in _preview/ only
```

Two safety checks. A PDF whose text still says "TODO" is held and reported, not posted
(`--allow-todo` overrides). A preview (`--as-of`) is built in `_preview/`, which git ignores, and
cannot be committed or pushed.

## Schedules

Edit these, not the script. All times are Pacific.

| File | What |
|---|---|
| `site/lectures.csv` | one row per deck: class date, title, slides, worksheet. The release time is the Sunday before the class unless the `release` column gives another time (`hold` = never) |
| `site/psets.csv` | empty since 2026-12-07 (problem sets are on Canvas); kept so `release.py` runs unchanged |
| `site/files.csv` | other files with explicit release times: the syllabus (released 2026-12-07) and the nine weekly tutorial sheets (6:00 pm the Sunday before each class, from `tutorials/tex/tutNN.pdf`; added 2026-12-08) |

Change a class date here when it changes in the course's schedule sheet
(`admin/450b_schedule_27.xlsx` in the course folder).

## Layout

- `site/`: `index.qmd`, the theme, the schedules, `release.py`, `assemble.sh`. The files
  `_lectures.md`, `_psets.md` and `_syllabus.md` are written by `release.py`.
- `docs/`: the rendered pages (do not edit by hand).
- `pdf/`: the released files.
- `.github/workflows/pages.yml`: on every push, assembles `docs/` and `pdf/` and publishes them.

The decks' sources are in the private repository `causal-lectures-private`.
