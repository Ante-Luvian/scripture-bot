"""
Igros Kodesh, the letters of the Lubavitcher Rebbe (Rabbi Menachem M. Schneerson), in English: the selections
Rabbi Eli Touger translated as "I Will Write It In Their Hearts", vols. 1-5 (Sichos In English), from
sichos-in-english.com/books/letters-rebbe-N/, into data/jewish/igros_kodesh.json (2026-11-30).

Each letter is a chapter under its number in the Hebrew/Yiddish Igros Kodesh (the number the book heads it with,
so `!verse Igros Kodesh 99` is letter No. 99), a paragraph a verse. Verse 1 opens with the translator's title for
the letter, his line on whom it went to, and its date. The translator's footnotes and the marks to them are left
out; his bracketed words inside the letters stay, as printed. Volume 1's one unnumbered letter (to the Previous
Rebbe, 5692, published after Igros Kodesh vol. 1 was printed) is chapter 0. Volumes 6-8 are not online.

    python scripts/build_igros.py
"""
import html
import json
import re
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = Path(__file__).resolve().parent / ".cache" / "iwwh"
OUT = ROOT / "data" / "jewish" / "igros_kodesh.json"
BASE = "https://sichos-in-english.com/books/letters-rebbe-{v}/"
UA = {"User-Agent": "ScriptureBot corpus builder (a personal Discord bot)"}
BOOK = "Igros Kodesh"
VOLUMES = range(1, 6)


def expect(ok: bool, message: str) -> None:
    if not ok:
        raise SystemExit(f"unexpected source layout: {message}")


def fetch(url: str) -> bytes:
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
                return r.read()
        except OSError as e:
            print("retry", url, e)
            time.sleep(3 * (i + 1))
    raise SystemExit(f"could not fetch {url}")


def pages(v: int) -> list[Path]:
    """The volume's section pages, downloaded once into the cache (the site is in Windows-1252)."""
    d = CACHE / str(v)
    d.mkdir(parents=True, exist_ok=True)
    index = d / "index.html"
    if not index.exists():
        index.write_bytes(fetch(BASE.format(v=v)))
    names = sorted(set(re.findall(r'href="?(\d{2,3}\.htm)', index.read_text(encoding="cp1252", errors="replace"))))
    expect(names, f"no sections listed for volume {v}")
    for name in names:
        if not (d / name).exists():
            (d / name).write_bytes(fetch(BASE.format(v=v) + name))
            time.sleep(0.3)
    return [d / n for n in names]


def inline(s: str) -> str:
    """One paragraph's markup -> text, italics and bold as Discord markdown."""
    s = re.sub(r"(\d) \* (\$?\d)", r"\1 × \2", s)                           # ("18 * $18")
    s = s.replace("*", "")                                                   # (the source's few note stars)
    s = re.sub(r"_{3,}", "...", s)                                           # (a name left blank: "Mr. ____")
    s = re.sub(r"(?i)</i>(\s*)<i>", r"\1", s)                                # ("<i>nifneh</i><i>....</i>": one run)
    # bold: none on bare punctuation ("(<i>Gevurah</i><b>)</b>"); no italics nested inside it
    s = re.sub(r"(?is)<(b|strong)>(.*?)</\1>", lambda m: m.group(2) if not re.search(r"[A-Za-z]", re.sub(
        r"<[^>]+>", "", m.group(2))) else "<b>" + re.sub(r"(?i)</?(?:i|em)>", "", m.group(2)) + "</b>", s)
    # bold inside italics (an acronym's initials, "<i><b>I</b>sh <b>L</b>e'rei'eihu...</i>"): keep the bold only
    s = re.sub(r"(?is)<(i|em)>((?:(?!</?\1>).)*?<b>.*?)</\1>", r"\2", s)
    s = re.sub(r"(?is)<(i|em)>\s*(.*?)\s*</\1>", lambda m: f"*{m.group(2)}*" if m.group(2) else "", s)
    s = re.sub(r"(?is)<(b|strong)>\s*(.*?)\s*</\1>", lambda m: f"**{m.group(2)}**" if m.group(2) else "", s)
    s = re.sub(r"(?i)<br\s*/?>", " ", s)
    s = html.unescape(re.sub(r"<[^>]+>", "", s)).replace("\xa0", " ")
    return re.sub(r"\s+", " ", s).strip()


def italic(s: str) -> str:
    """A whole line set in italics; italics inside it become roman, as a printer would set them."""
    s = inline(s).replace("**", "")
    s = re.sub(r"\*([^*]+)\*", r"\1", s).replace("*", "")
    return f"*{s}*" if s else ""


LIST_LABEL = {"a": "abcdefghijklmnopqrstuvwxyz", "1": None, "i": "i ii iii iv v vi vii viii ix x xi xii".split(),
              "I": "I II III IV V VI VII VIII IX X XI XII".split()}


def paragraphs(body: str) -> list[str]:
    """The letter's paragraphs, in order: headings, quotations, list items and signatures each their own."""
    # lists: label each item (a), b) ...) before the markup goes
    def label_list(m):
        kind = (re.search(r"type=(\w)", m.group(1)) or [None, "1"])[1]
        parts = re.split(r"(?i)<li([^>]*)>", m.group(2))
        out, n = [parts[0]], 0
        for attrs, item in zip(parts[1::2], parts[2::2]):
            value = re.search(r"value=(\d+)", attrs)
            if value:
                n = int(value.group(1)) - 1
            labels = LIST_LABEL.get(kind)
            lab = str(n + 1) if not labels else (labels[n] if n < len(labels) else str(n + 1))
            own = re.match(r"\s*\w{1,4}\*?\)", re.sub(r"<[^>]+>", "", item))   # (an item with its own "c*)")
            out.append(f"<p>{item}" if own else f"<p>{lab}) {item}")
            n += 1
        return "".join(out) + "<p>"
    body = re.sub(r"(?is)<ol([^>]*)>(.*?)</ol>", label_list, body)
    # block boundaries become paragraph marks; headings and signature lines are marked for italics
    body = re.sub(r"(?is)<h2>(.*?)</h2>", lambda m: f"<p>\x01{m.group(1)}<p>", body)
    body = re.sub(r"(?is)<div align=right class=r\w*>(.*?)</div>", lambda m: f"<p>\x02{m.group(1)}<p>", body)
    body = re.sub(r"(?is)<hr[^>]*>|</?blockquote[^>]*>|</?div[^>]*>|</?center>", "<p>", body)
    out: list[str] = []
    lead: list[str] = []                                   # (italic lines waiting for the paragraph they head)
    for chunk in re.split(r"(?i)<p\b[^>]*>|</p>", body):
        if chunk.startswith("\x01"):
            lead.append(italic(chunk[1:]))
            continue
        if chunk.startswith("\x02"):
            line = chunk[1:]
            # a signature line follows the letter; a date line comes before the text
            if out and not lead:
                out[-1] += "\n" + italic(line)
            else:
                lead.append(inline(line))
            continue
        text = inline(chunk)
        if not text:
            continue
        if lead:
            text = "\n".join(lead + [text])
            lead = []
        out.append(text)
    if lead:
        out.append("\n".join(lead))
    return out


def letter(path: Path) -> tuple[str, list[str]] | None:
    """(number, paragraphs) of the letter on one section page, or None for a page that isn't a letter."""
    page = path.read_text(encoding="cp1252", errors="replace")
    title = re.search(r"(?is)<title>[^<:]*:\s*(.*?)</title>", page)
    start = page.find("<blockquote class=mainBody>")
    expect(start >= 0, f"{path}: no body")
    body = page[start + len("<blockquote class=mainBody>"):]
    # the notes: after the three note icons, or (vol. 1's unnumbered letter) a bare "Notes:<ol>"; a letter can
    # itself say "Notes:" (4/043.htm), so not any "Notes:"
    end = min(i for i in (body.find('<img src="/icons/note.gif"'), body.find("\nNotes:<ol>"),
                          body.find('<br clear="all"></div></blockquote>')) if i >= 0)
    body = re.sub(r"(?s)<!--.*?-->", "", body[:end])
    first = re.match(r'(?is)\s*<div align=justify>\s*(?:<h2><a name=caption1>(.*?)</a></h2>)?', body)
    expect(first, f"{path}: no opening")
    caption = re.sub(r"<[^>]+>", "", first.group(1) or "")
    number = re.sub(r"[^\d]", "", caption) + ("*" if caption.endswith("*") else "") if caption.startswith("No.") else ""
    body = body[first.end():]
    # the translator's footnote marks (the letter's own number is one, in two letters: taken above)
    body = re.sub(r"(?is)<small class=n>\[.*?\]</small>|<small><small>\[<a[^>]*>\*</a>\]</small></small>", "", body)
    # a page with no letter number: the copyright page, the foreword, or vol. 1's unnumbered letter
    if not number:
        if "Motzaei Shabbos, 2 Shvat, 5692" in body:
            number = "0"
        else:
            return None
    # the translator's line on the recipient, set apart at the top
    note = ""
    m = re.match(r"(?is)\s*<blockquote class=s>(.*?)</blockquote>", body)
    if m:
        note, body = italic(m.group(1)), body[m.end():]
    paras = paragraphs(body)
    expect(paras, f"{path}: no paragraphs")
    head = [f"*{inline(html.unescape(title.group(1))).replace('*', '')}*"] if title else []
    paras[0] = "\n".join(head + ([note] if note else []) + [paras[0]])
    return number, paras


def main() -> None:
    chapters: dict[str, dict[str, str]] = {}
    for v in VOLUMES:
        for path in pages(v):
            got = letter(path)
            if not got:
                continue
            number, paras = got
            if number.endswith("*"):
                # a starred letter: one Igros Kodesh added after the letter of that number in a later printing.
                # It follows its twin in the same chapter, or has the chapter to itself if the twin isn't here.
                number = number[:-1]
                if number in chapters:
                    paras[0] = f"*Letter {number} starred, a second letter under this number*\n{paras[0]}"
                    chapter = chapters[number]
                    for p in paras:
                        chapter[str(len(chapter) + 1)] = p
                    continue
            expect(number not in chapters, f"letter {number} twice")
            chapters[number] = {str(i + 1): p for i, p in enumerate(paras)}
    chapters = dict(sorted(chapters.items(), key=lambda kv: int(kv[0])))
    data = {
        "source": "trans. Eli Touger, I Will Write It In Their Hearts (1999-2006)",
        "books": {BOOK: chapters},
    }
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    words = sum(len(t.split()) for c in chapters.values() for t in c.values())
    print(f"{BOOK}: {len(chapters)} letters, {words:,} words -> {OUT.relative_to(ROOT).as_posix()}")


if __name__ == "__main__":
    main()
