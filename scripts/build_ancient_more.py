"""
Greek and Latin works the library lacked (the owner's list, 2026-12-23), into data/classical/:

  diodorus    Diodorus Siculus, Library of History: Books 1-32 Oldfather's Loeb (1933-57, LacusCurtius's transcription),
              33-40 Andrew Smith's from Booth (1814) and Hoefer (attalus.org), as ToposText joins them
                                                                   -> diodorus.json ("Library of History 16.55:2")
  arrian      Arrian, Anabasis of Alexander (Chinnock, 1884), from ToposText          -> arrian.json ("Anabasis of Alexander 7.26")
  dio         Cassius Dio, Roman History (Cary's Loeb, 1914-27), from LacusCurtius, all 80 books (ToposText has 8-80)
                                                                   -> dio.json ("Roman History (Dio) 37.17:2")
  manetho     Manetho (Waddell's Loeb, 1940), from LacusCurtius: the History of Egypt's fragments, the Sacred Book,
              the appendices (the Old Chronicle, the Book of Sothis...)                -> manetho.json
  nonnus      Nonnus, Dionysiaca (Rouse's Loeb, 1940), from ToposText, by the Greek lines  -> nonnus.json (line-chunked)
  aratus      Aratus, Phaenomena (Mair's Loeb, 1921), from ToposText, by the Greek lines   -> aratus.json (line-chunked)
  anthology   The Greek Anthology (Paton's Loeb, 1916-18), from ToposText: Books 1-7, 9-12 and 16 (it hasn't 8, 13-15),
              a book a chapter, an epigram a verse ("Greek Anthology 7:1"); the poet's name leads it in italics
                                                                   -> greek_anthology.json
  solinus     Solinus, Polyhistor (Arwen Apps, 2011), from ToposText, by chapter and section; the preface is chapter 0
                                                                   -> solinus.json

ToposText pages (topostext.org/work/N) are cached in scripts/.cache/topos/. Left out: ToposText's own notes on a work
(its sections "i"), its "BOOK n" headings (the chapter is the book), the place and people links (their words kept).
Afterwards: python scripts/clean_corpora.py.

    python scripts/build_ancient_more.py [step ...]
"""
import html
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from build_world_texts import expect, roman  # noqa: E402

OUT = ROOT / "data" / "classical"
TOPOS = ROOT / "scripts" / ".cache" / "topos"
UA = {"User-Agent": "ScriptureBotCorpusBuilder/1.0 (personal Discord bot library; one-off import)"}


def numeric(chapters: dict) -> dict:
    """Every chapter and verse keyed by numbers alone, as the bot's references need ("31.32a", "7:254b" can't be asked
    for). An editor's lettered piece joins the numbered one before it, labelled: verse "254b" ends verse 254 after
    "*254b*"; chapter "31.32a" (or Zonaras's "12.Z15", a "58.frag1") goes on after chapter 31.32's verses, its own label
    leading them, or takes the plain number where the book hasn't that chapter."""
    out = {}
    plain_first = sorted(chapters.items(), key=lambda kv: not re.fullmatch(r"\d+", kv[0].rpartition(".")[2]))
    for chap, verses in plain_first:
        fixed = {}
        for v, t in verses.items():
            if re.fullmatch(r"\d+", v):
                fixed[v] = (fixed[v] + "\n" + t) if v in fixed else t
            else:
                base = re.match(r"\d+", v)
                target = base.group() if base and base.group() in fixed else (list(fixed)[-1] if fixed else None)
                if target is None:
                    fixed[base.group() if base else "1"] = t
                else:
                    fixed[target] += f"\n*{v}*\n{t}"
        verses = fixed
        book, dot, name = chap.rpartition(".")
        if re.fullmatch(r"\d+", name):
            out[chap] = {**out.get(chap, {}), **verses} if chap in out else verses
            continue
        plain = re.sub(r"^(?:Z|frag)", "", name)
        plain = re.match(r"\d+", plain)
        label = f"{name[1:]} (Zonaras)" if name.startswith("Z") else name.replace("frag", "fragment ")
        own = f"{book}{dot}{plain.group()}" if plain and not name.startswith("frag") else None
        if own and own not in out:
            out[own] = verses
            continue
        same = [k for k in out if k.rpartition(".")[0] == book]
        target = own if own in out else (max(same, key=lambda k: int(k.rpartition(".")[2])) if same else None)
        if target is None:
            out[f"{book}{dot}0"] = verses
            continue
        n = max(int(k) for k in out[target]) if out[target] else 0
        for i, t in enumerate(verses.values(), 1):
            out[target][str(n + i)] = (f"*{label}*\n" if i == 1 else "") + t
    return out


def save(filename: str, source: str, books: dict, line_chunked=None) -> None:
    books = {b: c if line_chunked and b in line_chunked else numeric(c) for b, c in books.items()}
    payload = {"source": source, **({"line_chunked": line_chunked} if line_chunked else {}), "books": books}
    path = OUT / filename
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    for book, chapters in books.items():
        words = sum(len(v.split()) for c in chapters.values() for v in c.values())
        print(f"  {filename}: {book}: {len(chapters)} chapters, {sum(len(c) for c in chapters.values())} verses, "
              f"{words:,} words")


# ── ToposText ──────────────────────────────────────────────────────────────

def topos(work: int) -> str:
    path = TOPOS / f"{work}.html"
    if not path.exists():
        TOPOS.mkdir(parents=True, exist_ok=True)
        path.write_bytes(urllib.request.urlopen(urllib.request.Request(f"https://topostext.org/work/{work}",
                                                                       headers=UA), timeout=300).read())
        time.sleep(3)
    return path.read_text(encoding="utf-8", errors="replace")


def _text(s: str) -> str:
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r"(?is)<(i|em)\b[^>]*>\s*(.*?)\s*</\1>", lambda m: f"*{m.group(2)}*" if m.group(2) else "", s)
    s = re.sub(r"(?is)<br\s*/?>", "\n", s)
    s = html.unescape(re.sub(r"(?s)<[^>]+>", "", s)).replace("\xa0", " ")
    s = "\n".join(re.sub(r"\s+", " ", line).strip() for line in s.split("\n"))
    s = re.sub(r" ([,.;:!?])", r"\1", s)
    return re.sub(r"\n{2,}", "\n", s).strip()


def sections(work: int) -> list:
    """[(section id, text)] of a ToposText work, in the page's order; the editor's notes ("i") left out."""
    t = topos(work)
    out = []
    for sid, body in re.findall(r"(?s)<p id='urn:cts:[^:']+:[^:']+:([^']+)'>(.*?)</p>", t):
        if not re.match(r"[\dP]", sid):                     # ("i": ToposText's own note on the work)
            continue
        body = re.sub(r"(?s)^\s*<b>\s*&sect;[^<]*</b>(?:&nbsp;|\s)*", "", body)
        out.append((sid, _text(body)))
    expect(out, f"ToposText work {work}: no sections")
    return out


def _drop_book_head(text: str) -> str:
    return re.sub(r"^(?:\*\s*)?BOOK [IVXLC\d]+\.?(?:\s*\*)?\s*(?:\n|$)", "", text).strip()


def _key(*parts) -> tuple:
    return tuple(int(re.match(r"\d+", p).group()) if re.match(r"\d", p) else -1 for p in parts)


def diodorus() -> None:
    chapters = {}
    for work in (133, 134):
        for sid, text in sections(work):
            parts = sid.split(".")
            expect(len(parts) in (2, 3), f"Diodorus section {sid}")
            chap, sec = ".".join(parts[:2]), parts[2] if len(parts) == 3 else "1"
            text = _drop_book_head(text)
            if not text:
                continue
            verses = chapters.setdefault(chap, {})
            verses[sec] = (verses[sec] + "\n" + text) if sec in verses else text
    books = sorted({int(re.match(r"\d+", c).group()) for c in chapters})
    # (book "0": the fragments no book can be given, chapter "0.1" on; 38 and 39 are one run of fragments, numbered 38)
    expect(books == [b for b in range(41) if b != 39], f"Diodorus books {books}")
    save("diodorus.json", "Oldfather's Loeb (1933-57); Books 33-40 Andrew Smith after Booth (1814)",
         {"Library of History": chapters})


def arrian() -> None:
    chapters = {}
    for sid, text in sections(205):
        parts = sid.split(".")
        chap, sec = ".".join(parts[:2]), parts[2] if len(parts) == 3 else "1"
        text = _drop_book_head(text)
        if text:
            verses = chapters.setdefault(chap, {})
            verses[sec] = (verses[sec] + "\n" + text) if sec in verses else text
    expect(len(chapters) > 200, f"Arrian: {len(chapters)} chapters")
    save("arrian.json", "trans. E. J. Chinnock (1884)", {"Anabasis of Alexander": chapters})


def _lines(work: int, title: str, one_book: bool) -> dict:
    """{"book.firstline": {"1": text}}: a passage keyed by the Greek line it starts at."""
    out = {}
    for sid, text in sections(work):
        if one_book:
            expect(sid.isdigit(), f"{title}: section {sid}")
            sid = "1." + sid
        expect(re.fullmatch(r"\d+\.\d+", sid), f"{title}: section {sid}")
        lines = text.split("\n")
        if re.fullmatch(r"\*?\s*BOOK [IVXLC\d]+\.?\s*\*?", lines[0]):
            lines = lines[1:]
            if lines and len(lines) > 1:                      # (the book's argument, before its first line)
                lines[0] = f"*{lines[0].strip('* ')}*"
        text = "\n".join(lines).strip()
        if text:
            expect(sid not in out, f"{title}: {sid} twice")
            out[sid] = {"1": text}
    return out


def nonnus() -> None:
    chapters = _lines(529, "Dionysiaca", False)
    expect(len({c.split(".")[0] for c in chapters}) == 48, "Dionysiaca: not 48 books")
    save("nonnus.json", "trans. W. H. D. Rouse (1940)", {"Dionysiaca": chapters}, line_chunked=["Dionysiaca"])


def aratus() -> None:
    chapters = _lines(551, "Phaenomena", True)
    save("aratus.json", "trans. G. R. Mair (1921)", {"Phaenomena": chapters}, line_chunked=["Phaenomena"])


def _poet(text: str) -> str:
    """The poet's name in capitals leading an epigram ("PAULUS SILENTIARIUS") -> in italics, in ordinary case."""
    first, _, rest = text.partition("\n")
    if rest and re.fullmatch(r"[A-Z][A-Z .,'()\-&]+(?:\s+OR\s+[A-Z .,'()\-]+)?", first.strip()) and len(first) < 80:
        name = " ".join(w.capitalize() if w not in ("OR", "OF", "THE") else w.lower() for w in first.split())
        name = re.sub(r"\(([a-z])", lambda m: "(" + m.group(1).upper(), name)
        return f"*{name}*\n{rest.strip()}"
    return text


def anthology() -> None:
    items = []
    for work in (532, 533, 534, 535, 748):
        for sid, text in sections(work):
            if work == 748:
                sid = "16." + sid
            sid = sid.lower()
            expect(re.fullmatch(r"\d+\.\d+[a-z]?", sid), f"Anthology section {sid}")
            text = re.sub(r"^BOOK [IVX]+ [A-Z ]+\n", "", text)          # (a book's heading: "BOOK VI THE DEDICATORY...")
            text = _poet(text)
            if text:
                items.append([*sid.split("."), text])
    # a misprinted number (6.240 printed "6.210", 7.535 "7.635"): one out of step between two that leave room for
    # exactly one epigram takes that number
    used = {(b, n) for b, n, _ in items}
    for i in range(1, len(items) - 1):
        (pb, pn, _), (b, n, _), (nb, nn, _) = items[i - 1], items[i], items[i + 1]
        if pb == b == nb and pn.isdigit() and nn.isdigit() and n.isdigit() and int(nn) - int(pn) == 2 \
                and int(n) != int(pn) + 1 and (b, str(int(pn) + 1)) not in used:
            print(f"    Anthology {b}.{n} -> {b}.{int(pn) + 1}")
            items[i][1] = str(int(pn) + 1)
            used.add((b, items[i][1]))
    chapters = {}
    for book, num, text in items:
        verses = chapters.setdefault(book, {})
        if num in verses and num.isdigit() and num + "b" not in verses:
            print(f"    Anthology {book}.{num} again -> {book}.{num}b")      # (7.254b, Brotachos: the editions' "b")
            num += "b"
        expect(num not in verses, f"Anthology {book}.{num} twice")
        verses[num] = text
    expect(sorted(map(int, chapters)) == [1, 2, 3, 4, 5, 6, 7, 9, 10, 11, 12, 16], f"Anthology books {sorted(chapters)}")
    save("greek_anthology.json", "trans. W. R. Paton (1916-18)", {"Greek Anthology": chapters})


def solinus() -> None:
    chapters = {}
    for sid, text in sections(747):
        chap, _, sec = sid.partition(".")
        chap = "0" if chap == "P" else chap
        expect(chap.isdigit() and sec, f"Solinus section {sid}")
        verses = chapters.setdefault(chap, {})
        verses[sec] = (verses[sec] + "\n" + text) if sec in verses else text
    expect(len(chapters) >= 56, f"Solinus: {len(chapters)} chapters")
    save("solinus.json", "trans. Arwen Apps (2011)", {"Polyhistor": chapters})


# ── LacusCurtius ───────────────────────────────────────────────────────────

def dio() -> None:
    from build_latin import lacus
    chapters = {}
    pages = ([f"E/Roman/Texts/Cassius_Dio/{n}*.html" for n in range(1, 22)] + ["E/Roman/Texts/Cassius_Dio/22-29*.html",
             "E/Roman/Texts/Cassius_Dio/30-35*.html"] + [f"E/Roman/Texts/Cassius_Dio/{n}*.html" for n in range(36, 81)])
    for page in pages:
        m = re.search(r"/(\d+)(?:-\d+)?\*", page)
        got = lacus([page], prefix=f"{m.group(1)}.", sec_chapters=True)
        if "-" in page:
            # (Books 22-29 and 30-35 share a page: their fragments are numbered straight through, and a "Book XXIII"
            # heading opens each book's first)
            book, renamed = int(m.group(1)), {}
            for key, verses in got.items():
                first = next(iter(verses.values()), "")
                head = re.match(r"\*Book ([IVXL]+)\*", first)
                if head:
                    book = roman(head.group(1))
                renamed[f"{book}.{key.split('.', 1)[1]}"] = verses
            got = renamed
        for key, verses in got.items():
            book, _, name = key.partition(".")
            if name == "nnn":                    # (Thayer's unnumbered continuation of the excerpt before it)
                prev = list(chapters)[-1]
                for v, t in verses.items():
                    chapters[prev][v] = (chapters[prev][v] + "\n" + t) if v in chapters[prev] else t
                continue
            name = re.sub(r"^Zon\.(\d+)$", r"Z\1", name)          # (Zonaras's chapters, where Dio is lost: "12.Z15")
            # (a chapter named by its other book number too: "60-29" on Book 61's page is chapter 29)
            name = re.sub(r"^\d+-(\d+)(?:\.\d+)?$", r"\1", name)
            key = f"{book}.{name}"
            if key in chapters:
                for v, t in verses.items():
                    chapters[key][v] = (chapters[key][v] + "\n" + t) if v in chapters[key] else t
            else:
                chapters[key] = verses
    save("dio.json", "trans. Earnest Cary (1914-27)", {"Roman History (Dio)": chapters})


def _fragments(page: str, into: dict) -> None:
    """Waddell's Manetho on LacusCurtius: a fragment a chapter (its <H3 ID="Fragment_42">, Waddell's number, kept:
    "Manetho 42:3"), its paragraphs the verses; the fragment's heading (its source) and the dynasty headings (<H2>)
    lead the next verse in italics. A page with no fragments is one chapter."""
    from build_latin import _lacus_text
    from fetch_lacus import fetch
    t = fetch(page)
    t = t[:min(i for i in (t.find('<HR CLASS="endnotes"'), t.find('<TABLE CLASS="footer"'), len(t)) if i > 0)]
    t = re.sub(r"(?s)<!--.*?-->", "", t)
    t = re.sub(r'(?is)<A CLASS="(?:ref|parallel|conversion)"(?:[^>"]|"[^"]*")*>.*?</A>|<SPAN CLASS="pagenum">.*?</SPAN>',
               "", t)
    t = re.sub(r'(?is)<TABLE CLASS="headerbox".*?</TABLE>', "", t)
    t = t.replace("&#8288;", "").replace("&shy;", "")
    start = max(t.find("</H1>"), 0)
    chap, pending = None, []
    for m in re.finditer(r'(?is)<(H[23])\b([^>]*)>(.*?)</\1>|<P\b[^>]*>(.*?)(?=<P\b|<H[23]\b|<HR\b|<TABLE|$)', t[start:]):
        if m.group(1):
            head = re.sub(r"^p\d+\s*", "", _lacus_text(m.group(3)).replace("\n", " — ")).replace("*", "").strip()
            frag = re.search(r'ID="Fragment_(\w+)"', m.group(2))
            if frag:
                chap = frag.group(1)
                into.setdefault(chap, {})
                pending.append(f"*{head}*")
            elif m.group(1).upper() == "H2" and head and not head.startswith("Manetho"):
                pending.append(f"*{head}*")
            continue
        body = _lacus_text(m.group(4))
        if not body:
            continue
        verses = into.setdefault(chap or "1", {})
        verses[str(len(verses) + 1)] = "\n".join(pending + [body])
        pending = []


def manetho() -> None:
    main = {}
    for page in ["History_of_Egypt/1", "History_of_Egypt/2", "History_of_Egypt/3", "Sacred_Book"]:
        _fragments(f"E/Roman/Texts/Manetho/{page}*.html", main)
    books = {"Manetho": {k: v for k, v in main.items() if v}}
    for n, title in ((1, "Pseudo-Manetho"), (2, "Eratosthenes' List of Theban Kings"), (3, "The Old Chronicle"),
                     (4, "The Book of Sothis")):
        chapters = {}
        _fragments(f"E/Roman/Texts/Manetho/Appendices/{n}*.html", chapters)
        books[title] = {k: v for k, v in chapters.items() if v}
    expect(len(books["Manetho"]) > 80, f"Manetho: {len(books['Manetho'])} fragments")
    save("manetho.json", "trans. W. G. Waddell (1940)", books)


STEPS = {"diodorus": diodorus, "arrian": arrian, "nonnus": nonnus, "aratus": aratus, "anthology": anthology,
         "solinus": solinus, "dio": dio, "manetho": manetho}

if __name__ == "__main__":
    for name in sys.argv[1:] or list(STEPS):
        print(name)
        STEPS[name]()
