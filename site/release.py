#!/usr/bin/env python3
"""Release gate for the POLI 450B course website.

The rule (Yiqing, 2026-12-01): the materials for a class appear on the Sunday night before it,
never earlier. This script is the only thing that writes to pdf/, the folder the site publishes.
It copies a file from the course folder into pdf/ only when its release time has passed, writes
the tables the front page shows (a file not yet posted shows its posting date instead of a link),
and renders the pages into docs/.

    python3 site/release.py                 # post what is due now, render docs/
    python3 site/release.py --check         # say what would change; touch nothing
    python3 site/release.py --commit --push # also commit and push, which publishes the site
    python3 site/release.py --as-of "2027-01-10 19:00"
                                            # the site as it will look at that time, built in
                                            # _preview/ only (pdf/ and docs/ are not touched)

Schedules (edit these, not this script): site/lectures.csv, site/psets.csv, site/files.csv.
All times are Pacific time.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import filecmp
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo

TZ = ZoneInfo("America/Los_Angeles")
RELEASE_WEEKDAY = 6          # Sunday (Monday = 0): the Sunday before the class
RELEASE_TIME = dt.time(18, 0)  # "Sunday night"
PSET_TIME = dt.time(18, 0)     # a problem set is posted on its "out" day, after class

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_COURSE = Path.home() / "Dropbox/Research_Hub/Teaching/_Graduate/2_Causal_Inference/2027_POLI450B"
QUARTO_CANDIDATES = ["/usr/local/bin/quarto", "quarto"]


@dataclass
class Item:
    """One file the site may publish."""
    label: str                    # for the log, e.g. "slides 2.1"
    release: dt.datetime | None   # None = held, never posted
    source: Path
    target: str                   # file name inside pdf/
    live: bool = False            # is it in pdf/ after this run?
    status: str = ""


def parse_time(text: str) -> dt.datetime:
    return dt.datetime.strptime(text.strip(), "%Y-%m-%d %H:%M").replace(tzinfo=TZ)


def sunday_before(class_date: dt.date) -> dt.datetime:
    """The release time for a class: the last Sunday strictly before it, at RELEASE_TIME."""
    back = (class_date.weekday() - RELEASE_WEEKDAY) % 7 or 7
    return dt.datetime.combine(class_date - dt.timedelta(days=back), RELEASE_TIME, tzinfo=TZ)


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as f:
        return [{k: (v or "").strip() for k, v in row.items()} for row in csv.DictReader(f)]


def fmt_day(d: dt.date) -> str:
    return f"{d:%a}, {d:%b} {d.day}"


def fmt_short(d: dt.date) -> str:
    return f"{d:%b} {d.day}"


def load(site: Path, course: Path) -> tuple[list[dict], list[dict], list[Item]]:
    """Read the three schedules. Returns (lecture rows, pset rows, every Item)."""
    items: list[Item] = []
    lectures = []
    for r in read_csv(site / "lectures.csv"):
        day = dt.date.fromisoformat(r["class_date"]) if r["class_date"] else None
        if r["release"].lower() == "hold":
            rel = None
        elif r["release"]:
            rel = parse_time(r["release"])
        else:
            rel = sunday_before(day) if day else None
        row = {"day": day, "lecture": r["lecture"], "title": r["title"], "note": r["note"],
               "release": rel, "slides": None, "worksheet": None}
        tag = r["lecture"].replace(".", "_")
        if r["slides"]:
            row["slides"] = Item(f"slides {r['lecture']}", rel, course / r["slides"], f"lec{tag}_handout.pdf")
        if r["worksheet"]:
            row["worksheet"] = Item(f"worksheet {r['lecture']}", rel, course / r["worksheet"], f"worksheet_{tag}.pdf")
        items += [x for x in (row["slides"], row["worksheet"]) if x]
        lectures.append(row)

    psets = []
    for r in read_csv(site / "psets.csv"):
        out = dt.date.fromisoformat(r["out"])
        rel = dt.datetime.combine(out, PSET_TIME, tzinfo=TZ)
        row = {"set": r["set"], "lectures": r["lectures"], "out": out,
               "due": dt.date.fromisoformat(r["due"]),
               "pdf": Item(f"pset {r['set']} pdf", rel, course / r["pdf"], f"pset{r['set']}.pdf"),
               "zip": Item(f"pset {r['set']} zip", rel, course / r["zip"], f"pset{r['set']}.zip")}
        items += [row["pdf"], row["zip"]]
        psets.append(row)

    for r in read_csv(site / "files.csv"):
        rel = None if r["release"].lower() in ("", "hold") else parse_time(r["release"])
        items.append(Item(r["key"], rel, course / r["source"], r["target"]))
    return lectures, psets, items


def has_todo(pdf: Path) -> bool | None:
    """Does the PDF's text contain "TODO"? None if pdftotext is not installed."""
    tool = shutil.which("pdftotext")
    if not tool:
        return None
    text = subprocess.run([tool, str(pdf), "-"], capture_output=True, text=True).stdout
    return "TODO" in text


def gate(items: list[Item], now: dt.datetime, pdf_dir: Path, write: bool, allow_todo: bool) -> None:
    """Decide each file's fate at time `now`; with write=True, make pdf_dir match."""
    wanted = {i.target for i in items}
    for i in items:
        dest = pdf_dir / i.target
        due = i.release is not None and i.release <= now
        if not due:
            if dest.exists():                      # posted earlier, schedule since moved later
                i.status = "WITHDRAWN (not due any more)"
                if write:
                    dest.unlink()
            else:
                i.status = "held" if i.release is None else f"waits until {i.release:%a %b %d %H:%M}"
            continue
        if not i.source.exists():
            i.live = dest.exists()
            i.status = "DUE BUT MISSING in the course folder" + (" (older copy stays)" if i.live else "")
            continue
        if i.source.suffix == ".pdf" and not allow_todo and has_todo(i.source):
            i.live = dest.exists()
            i.status = "DUE BUT HELD: the PDF still says TODO" + (" (older copy stays)" if i.live else "")
            continue
        i.live = True
        if dest.exists() and filecmp.cmp(i.source, dest, shallow=False):
            i.status = "posted"
        else:
            i.status = "UPDATED" if dest.exists() else "NEWLY POSTED"
            if write:
                pdf_dir.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(i.source, dest)
    for stray in sorted(pdf_dir.glob("*")) if pdf_dir.exists() else []:
        if stray.name != ".gitkeep" and stray.name not in wanted:
            print(f"  note: pdf/{stray.name} is not in any schedule; left alone")


def cell(item: Item | None, text: str = "PDF") -> str:
    if item is None:
        return ""
    if item.live:
        return f"[{text}](pdf/{item.target})"
    if item.release is None:
        return ""
    return f"[{fmt_short(item.release.date())}]{{.pending}}"


def write_includes(site: Path, lectures: list[dict], psets: list[dict], items: list[Item]) -> None:
    lines = ["| Lecture | Class | Slides | Worksheet |", "|------------|---|---|---|"]
    last_day = None
    for r in lectures:
        if r["note"] == "exam":
            lines.append(f"| **{r['title']}** | {fmt_day(r['day'])} | | |")
            last_day = r["day"]
            continue
        when = "" if r["day"] is None else (fmt_day(r["day"]) if r["day"] != last_day else "")
        if r["note"] == "backup":
            when = "backup lecture"
        last_day = r["day"] or last_day
        lines.append(f"| {r['lecture']}&ensp;{r['title']} | {when} | {cell(r['slides'])} | {cell(r['worksheet'])} |")
    (site / "_lectures.md").write_text("\n".join(lines) + "\n")

    lines = ["| Problem set | Lectures | Posted | Due | Files |", "|---|---|---|---|---|"]
    for r in psets:
        files = ""
        if r["pdf"].live:
            files = f"[PDF](pdf/{r['pdf'].target})"
            if r["zip"].live:
                files += f" · [data and source](pdf/{r['zip'].target})"
        lines.append(f"| Problem set {r['set']} | {r['lectures']} | {fmt_day(r['out'])} | {fmt_day(r['due'])} | {files} |")
    (site / "_psets.md").write_text("\n".join(lines) + "\n")

    syllabus = next((i for i in items if i.label == "syllabus"), None)
    text = ""
    if syllabus is not None and syllabus.live:
        text = f"The [syllabus](pdf/{syllabus.target}) lists the topics, readings and course policies.\n"
    (site / "_syllabus.md").write_text(text)


def render(site: Path) -> None:
    """Render the pages. Quarto writes to ../docs next to `site` (see _quarto.yml)."""
    quarto = next((q for q in QUARTO_CANDIDATES if shutil.which(q)), None)
    if quarto is None:
        sys.exit("quarto not found: the tables were written, but docs/ was not rendered")
    docs = site.parent / "docs"
    if docs.exists():
        shutil.rmtree(docs)   # Quarto does not clean an output folder outside the project
    subprocess.run([quarto, "render", str(site)], check=True, capture_output=True)


def report(items: list[Item]) -> bool:
    """Print every file's status. Returns True if something needs a person's attention."""
    trouble = False
    for i in items:
        loud = i.status.isupper() or i.status.startswith(("DUE BUT", "WITHDRAWN", "NEWLY", "UPDATED"))
        trouble = trouble or i.status.startswith("DUE BUT")
        print(f"  {'*' if loud else ' '} {i.label:<16} {i.status}")
    return trouble


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--course", type=Path, default=DEFAULT_COURSE, help="the course folder the files come from")
    ap.add_argument("--as-of", help='preview the site at this Pacific time, "YYYY-MM-DD HH:MM", in _preview/')
    ap.add_argument("--check", action="store_true", help="report only; change nothing")
    ap.add_argument("--allow-todo", action="store_true", help='post a PDF even if its text says "TODO"')
    ap.add_argument("--commit", action="store_true", help="commit the result")
    ap.add_argument("--push", action="store_true", help="push after committing (this publishes)")
    a = ap.parse_args()

    if not a.course.is_dir():
        sys.exit(f"course folder not found: {a.course}")
    preview = a.as_of is not None
    if preview and (a.commit or a.push):
        sys.exit("--as-of builds a preview only; it cannot be committed or pushed")
    now = parse_time(a.as_of) if preview else dt.datetime.now(TZ)

    root = ROOT
    if preview:                       # work on a copy, so pdf/ and docs/ never see a future date
        root = ROOT / "_preview"
        if root.exists():
            shutil.rmtree(root)
        shutil.copytree(ROOT / "site", root / "site", ignore=shutil.ignore_patterns(".quarto"))
        (root / "pdf").mkdir()
    site, pdf_dir = root / "site", root / "pdf"

    lectures, psets, items = load(site, a.course)
    print(f"{'Preview' if preview else 'Release'} as of {now:%a %Y-%m-%d %H:%M} Pacific"
          + (" (check only)" if a.check else ""))
    gate(items, now, pdf_dir, write=not a.check, allow_todo=a.allow_todo)
    trouble = report(items)
    if a.check:
        return 1 if trouble else 0

    write_includes(site, lectures, psets, items)
    render(site)
    if preview:
        out = root / "_site"
        shutil.copytree(root / "docs", out)
        (out / "pdf").mkdir(exist_ok=True)
        for f in pdf_dir.iterdir():
            shutil.copyfile(f, out / "pdf" / f.name)
        print(f"preview built in {out}")
        return 0

    if a.commit or a.push:
        git = ["git", "-C", str(ROOT)]
        subprocess.run(git + ["add", "-A", "pdf", "docs", "site"], check=True)
        if subprocess.run(git + ["diff", "--cached", "--quiet"]).returncode == 0:
            print("nothing new to commit")
        else:
            new = [i.label for i in items if i.status in ("NEWLY POSTED", "UPDATED")]
            msg = "Release: " + (", ".join(new) if new else "schedule and pages")
            subprocess.run(git + ["commit", "-q", "-m", msg], check=True)
            print(f"committed: {msg}")
        if a.push:
            subprocess.run(git + ["push"], check=True)
            print("pushed: GitHub Pages publishes within a few minutes")
    return 1 if trouble else 0


if __name__ == "__main__":
    sys.exit(main())
