"""
Text from an Internet Archive scan's hOCR (the OCR with each line's position and type size), for books whose OCR is
good enough to use (the owner, 2026-12-23: archive.org "if and only if the OCR isn't shitty"). Cached in
scripts/.cache/ia/<id>_hocr.html.

What's kept is the body of each page: lines in the body's type size, inside the body's column. Left out:
  · footnotes and other small type (a line under 82% of the page's usual size);
  · margin notes and the editor's line numbers (lines outside the main column: Gibson's "Ap. Con.", "f. 17 b");
  · the running head and page number (a page's first line, when it holds a number or is in capitals);
  · note marks left on words ("Gracina,*", "basket.?,", "place.²").
Words broken at a line's end are joined ("sum-" "moned"). A paragraph is Tesseract's; one that runs over a page goes on.

    from ia_text import pages, paragraphs
    for page_no, paras in pages("historyoffranksb0002omda"): ...
"""
import html
import re
import statistics
import time
import urllib.request
from pathlib import Path

CACHE = Path(__file__).resolve().parent / ".cache" / "ia"
UA = {"User-Agent": "ScriptureBotCorpusBuilder/1.0 (personal Discord bot library; one-off import)"}


def hocr(ident: str) -> str:
    path = CACHE / f"{ident}_hocr.html"
    if not path.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        url = f"https://archive.org/download/{ident}/{ident}_hocr.html"
        path.write_bytes(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=900).read())
        time.sleep(2)
    return path.read_text(encoding="utf-8", errors="replace")


_BBOX = re.compile(r"bbox (\d+) (\d+) (\d+) (\d+)")
MARKS = "*°†‡§¶"


def _word(w: str) -> str:
    w = html.unescape(w).strip()
    w = re.sub(rf"(?<=[\w.,;:!?’”'\")\]])[{MARKS}]+(?=[.,;:!?’”'\")\]]*$)", "", w)     # ("Gracina,*" "it*.")
    w = re.sub(rf"^[{MARKS}]+$", "", w)
    w = re.sub(r"(?<=[.,;:!’”])[?¹²³⁴⁵⁶⁷⁸⁹⁰\d]{1,2}(?=[.,;:’”]*$)", "", w)          # ("basket.?," "place.²")
    w = re.sub(r"(?<=[a-z])[¹²³⁴⁵⁶⁷⁸⁹⁰]+", "", w)
    w = re.sub(r"(?<=[a-z]{2})\d(?=[.,;:!?’”'\")]*$)|^\d(?=[a-z]{2})", "", w)                    # ("beasts1." "3their")
    return w


_WORD = re.compile(r'<span class="ocrx_word"[^>]*title="bbox (\d+) \d+ (\d+) [^"]*"[^>]*>(.*?)</span>')


def _column(page: str) -> tuple:
    """(left, right) of the page's text column, from where its lines' words start and end: the commonest first-word
    start among lines opening with a word in lower case, the commonest last-word end among lines ending in letters."""
    starts, ends = [], []
    for line in re.findall(r'(?s)<span class="ocr_line".*?(?=<span class="ocr_line"|</p>)', page):
        ws = [(int(a), int(b), html.unescape(w).strip()) for a, b, w in _WORD.findall(line)]
        if len(ws) < 4:
            continue
        if re.match(r"[a-z]{2}", ws[0][2]):
            starts.append(ws[0][0] // 15)
        if re.search(r"[a-z][,.;:]?$", ws[-1][2]):
            ends.append(ws[-1][1] // 15)
    if len(starts) < 5 or len(ends) < 5:
        return None
    return statistics.mode(starts) * 15, (statistics.mode(ends) + 1) * 15


def _lines(page: str, column=None) -> list:
    """[(x0, y0, x1, y1, size, text, par id)] of a page's lines; with column (left, right), the words wholly outside
    it left out (a verse number hung in the margin, a marginal reference run into the line)."""
    out = []
    for par in re.finditer(r'(?s)<p class="ocr_par" id="([^"]+)"[^>]*>(.*?)</p>', page):
        for line in re.finditer(r'(?s)<span class="ocr_(?:line|caption|header|textfloat)"[^>]*title="([^"]*)"[^>]*>(.*?)'
                                r'</span>\s*(?=<span class="ocr_(?:line|caption|header|textfloat)"|$)', par.group(2)):
            b = _BBOX.search(line.group(1))
            size = re.search(r"x_size ([\d.]+)", line.group(1))
            box = list(map(int, b.groups())) if b else None
            if column:
                left, right = column
                kept = [(int(x0), _word(w)) for x0, x1, w in _WORD.findall(line.group(2))
                        if int(x1) > left - 12 and int(x0) < right + 12 and int(x0) > left - 60    # (a word's box can
                        # run on to the next word's start: a margin note's start, not its end, tells it from the text)
                        and not (int(x0) < left - 12 and int(x1) < left + 40 and not re.search(r"[a-z]{3}", w))]
                # an editor's line number (5, 10... 35; "lo", "ao", "3o" as the OCR reads them) at either end of a line
                lineno = re.compile(r"(?:5|10|15|20|25|30|35|[li1I][o0O]|a[o0]|3[o0]|I5|i5|IS|2S|3S)$")
                while kept and lineno.match(kept[-1][1]) and kept[-1][0] > right - 120:
                    kept.pop()
                while kept and lineno.match(kept[0][1]) and kept[0][0] < left + 20 and len(kept) > 1:
                    kept.pop(0)
                if not kept:                              # (a line's last word or two, hung left of the column)
                    allw = [(int(x0), _word(w)) for x0, x1, w in _WORD.findall(line.group(2))]
                    if any(re.search(r"[a-z]{3}", w) for _, w in allw) and allw[0][0] > left - 120:
                        kept = allw
                words = [w for _, w in kept]
                if box and kept:
                    box[0] = kept[0][0]
            else:
                words = [_word(w) for w in re.findall(r'<span class="ocrx_word"[^>]*>(.*?)</span>', line.group(2))]
            text = " ".join(w for w in words if w)
            if box and text:
                # (with a column, a paragraph is a run of lines from one indented line to the next)
                pid = par.group(1) if not column else ("indent" if box[0] > column[0] + 25 else "run")
                out.append((*box, float(size.group(1)) if size else 0.0, text, pid))
    return out


def pages(ident: str, small: float = 0.82, margin: float = 0.12, head=True, words=False, book_size=False) -> list:
    """[(page index, [paragraph text, ...])] for every page, the body only (see the module's note). words: also drop
    the words outside the text column, for books whose margin matter the OCR runs into the lines."""
    t = hocr(ident)
    out = []
    all_lines = [_lines(page, _column(page) if words else None) for page in re.split(r'<div class="ocr_page"', t)[1:]]
    # book_size: the body's size is the book's commonest (a page all notes would otherwise pass as body), for a book
    # scanned at one scale throughout
    every = [round(l[4]) for ls in all_lines for l in ls if l[4]]
    book_body = max(set(every), key=every.count) if every and book_size else 0
    for n, lines in enumerate(all_lines):
        if not lines:
            out.append((n, []))
            continue
        sizes = [l[4] for l in lines if l[4]]
        body = book_body or (statistics.median(sizes) if sizes else 0)
        # the main column: where most long lines start and end
        long = [l for l in lines if (l[2] - l[0]) > 0.5 * max(x[2] - x[0] for x in lines)]
        left = statistics.median(l[0] for l in long) if long else 0
        right = statistics.median(l[2] for l in long) if long else 0
        width = max(right - left, 1)
        kept = []
        for i, (x0, y0, x1, y1, size, text, par) in enumerate(lines):
            if body and size and size < small * body:
                continue
            if not words and (x1 < left + margin * width or x0 > right - margin * width):   # (a margin note, a line number)
                continue
            if head and i == 0 and (re.search(r"\d", text) or (text.upper() == text and len(text) < 60)):
                continue
            kept.append((par, text))
        paras, last = [], None
        for par, text in kept:
            if par in ("indent", "run"):                  # (column mode: a new paragraph at each indented line)
                if par == "indent" or not paras:
                    paras.append(text)
                elif paras[-1].endswith("-") and not paras[-1].endswith("--"):
                    paras[-1] = paras[-1][:-1] + text
                else:
                    paras[-1] += " " + text
                continue
            if par != last:
                paras.append(text)
                last = par
            elif paras[-1].endswith("-") and not paras[-1].endswith("--"):
                paras[-1] = paras[-1][:-1] + text
            else:
                paras[-1] += " " + text
        out.append((n, paras))
    return out


def paragraphs(ident: str, first: int = 0, last: int = None, **kw) -> list:
    """The body's paragraphs over pages first..last, a paragraph broken by a page joined up again (it doesn't end a
    sentence, or the next page starts in lower case)."""
    out = []
    for n, paras in pages(ident, **kw):
        if n < first or (last is not None and n > last):
            continue
        for i, p in enumerate(paras):
            if i == 0 and out and (not re.search(r"[.!?:’”\"')\]]$", out[-1]) or re.match(r"[a-z]", p)):
                out[-1] = (out[-1][:-1] + p) if out[-1].endswith("-") else out[-1] + " " + p
            else:
                out.append(p)
    return [re.sub(r"\s+", " ", p).strip() for p in out]
