"""
Josippon (Sefer Yosippon), the tenth-century Hebrew history of the Second Temple ascribed to "Joseph ben Gorion", in
Peter Morwyng's English (1558: "A compendious and most marveilous history of the latter times of the Jewes commune
weale"), from the Text Creation Partnership's transcription of the Huntington Library copy (EEBO-TCP A04666, CC0),
into data/jewish/josippon.json (2026-12-14). Morwyng translated Sebastian Münster's Latin of the shorter Hebrew text.

    0       Morwyng's epistle to the reader
    1       the state of the Jews from the Maccabees to the war (the first part, before its sections)
    2-39    the war, a chapter for each of the print's sections; "The Historye of the siege of Hierusalem" heads
            chapter 13, "An oration of Iosephus to the Citisins of Hierusalem" chapter 22
    40      the ten captivities of the Jews

No verse numbers are printed: a verse is a run of whole sentences of a paragraph (the book has few paragraph
breaks). The spelling is the print's, but for the long s (as s) and "vv" (as w); the TCP's marks for letters it could
not read are kept as "•". Left out: the title page, the margins' notes and references, the page breaks, the colophon.

    python scripts/build_josippon.py
"""
import json
import re
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = Path(__file__).resolve().parent / ".cache" / "josippon"
OUT = ROOT / "data" / "jewish" / "josippon.json"
URL = "https://raw.githubusercontent.com/textcreationpartnership/A04666/master/A04666.xml"
UA = {"User-Agent": "ScriptureBot corpus builder (a personal Discord bot)"}


def expect(ok: bool, message: str) -> None:
    if not ok:
        raise SystemExit(f"unexpected source layout: {message}")


def fetch() -> str:
    CACHE.mkdir(parents=True, exist_ok=True)
    f = CACHE / "A04666.xml"
    if not f.exists():
        f.write_bytes(urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=120).read())
    return f.read_text(encoding="utf-8")


def plain(x: str) -> str:
    x = re.sub(r"<note\b.*?</note>", " ", x, flags=re.S)
    x = re.sub(r'<g ref="char:EOL(?:un)?hyphen"/>\s*', "", x)
    x = re.sub(r"<gap\b.*?</gap>", "•", x, flags=re.S)
    x = re.sub(r"<pb\b[^>]*/>", "", x)
    x = re.sub(r"<[^>]+>", "", x)
    x = x.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("〈◊〉", "•")
    x = x.replace("ſ", "s").replace("VV", "W").replace("vv", "w").replace("Vv", "W")
    x = re.sub(r"\s+", " ", x).strip()
    x = re.sub(r"\s+([,.;:!?])", r"\1", x)
    return x


def verses_of(paras: list, size: int = 450) -> list:
    out = []
    for p in paras:
        runs, run = [], ""
        for s in re.split(r"(?<=[.:;!?])\s+", p):
            if run and len(run) + len(s) > size:
                runs.append(run)
                run = s
            else:
                run = f"{run} {s}".strip()
        if run and runs and len(run) < 120:
            runs[-1] += " " + run
        elif run:
            runs.append(run)
        out += runs
    return out


def paras_of(x: str) -> list:
    ps = [plain(p) for p in re.findall(r"<p\b[^>]*>(.*?)</p>", x, re.S)]
    return [p for p in ps if p]


def main() -> None:
    t = fetch()
    body = t[t.index("<body>"):t.index("</body>")]
    front = t[t.index("<front>"):t.index("</front>")]
    book = {}

    def chapter(n: int, title: str, x: str) -> None:
        vs = verses_of(paras_of(x))
        expect(vs, f"chapter {n}: no text")
        if title:
            vs[0] = f"*{title}*\n" + vs[0]
        book[str(n)] = {str(k): v for k, v in enumerate(vs, start=1)}

    rd = front[front.index('type="to_the_reader"'):]
    chapter(0, "The Epistle to the Reader", rd)
    # the body's parts and sections, in order: a part's own text before its first section is a chapter of its own
    pieces = re.split(r'(<div type="(?:part|section)"[^>]*>)', body)
    n, title = 1, None
    for k in range(1, len(pieces), 2):
        kind = "part" if 'type="part"' in pieces[k] else "section"
        x = pieces[k + 1]
        head = re.search(r"<head>(.*?)</head>", x, re.S)
        if head:
            title = plain(head.group(1)).lstrip("❧ ").strip()
            x = x[:head.start()] + x[head.end():]
        if not re.search(r"<p\b", x):
            continue
        chapter(n, title if kind == "part" or head else "", x)
        n += 1
    expect(len(book) == 41, f"{len(book)} chapters")
    expect(book["1"]["1"].startswith("*The state of the common wealth of Iury"), book["1"]["1"][:60])
    expect(book["2"]["1"].startswith("IN those dayes dwelt the Iewes"), book["2"]["1"][:60])
    expect(book["40"]["1"].startswith("*The ten Captiuities of the Iewes.*"), book["40"]["1"][:60])
    expect(not any(re.search(r"FINIS|Imprinted at London", v) for c in book.values() for v in c.values()), "colophon")
    print(f"  Josippon: {len(book)} chapters, {sum(map(len, book.values()))} verses")
    OUT.write_text(json.dumps({"source": "trans. Peter Morwyng (1558)",
                               "book_sources": {"Josippon": "trans. Peter Morwyng (1558)"},
                               "books": {"Josippon": book}}, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
