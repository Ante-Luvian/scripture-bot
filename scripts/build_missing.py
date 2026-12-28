"""
Works cited in Soφia's local collections that the library lacked (StudyOffline\\xrefs\\ALL_MISSING.txt), where a
public-domain or freely licensed English exists. One step a work:

  apostolic    The Apostolic Tradition of Hippolytus (Easton, 1934; Gutenberg 61614)  -> patristics/apostolic_tradition.json
  cassiodorus  Cassiodorus, Variae (Hodgkin, 1886; Gutenberg 18590)            -> patristics/cassiodorus_variae.json
  rhetoric     Cicero's rhetorical works (Yonge, 1903; Gutenberg 11080)        -> classical/cicero_rhetoric.json
  republic     Cicero, On the Republic I-V (Featherstonhaugh, 1829; Gutenberg 54161) -> classical/cicero_republic.json
  cleanthes    Cleanthes, Hymn to Zeus (Crossley, 1903; Gutenberg 871)        -> classical/cleanthes_hymn.json
  alexiad      Anna Comnena, Alexiad (Dawes, 1928; Internet Medieval Sourcebook) -> medieval/alexiad.json
  rutilius     Rutilius Namatianus, On His Return (Duff, 1934; LacusCurtius)   -> classical/rutilius_namatianus.json
  oppian       Oppian, Halieutica (Mair, 1928; LacusCurtius)                    -> classical/oppian_halieutica.json
  dio          Dio Chrysostom, Discourses (Cohoon and Crosby; LacusCurtius)     -> classical/dio_chrysostom.json
  dionysius    Dionysius of Halicarnassus, Roman Antiquities (Cary; LacusCurtius)
                                                                  -> classical/dionysius_roman_antiquities.json
  aelian       Aelian, Various History (Stanley, 1665; penelope.uchicago.edu/aelian) -> classical/aelian_various_history.json
  laws         Cicero, On the Laws and On Fate (Yonge, 1853; two archive.org scans) -> classical/cicero_laws_fate.json
  paradoxes    Cicero, Paradoxes (Edmonds, 1860; archive.org scans)          -> classical/cicero_paradoxes.json
  proclus      Proclus on Euclid I, with Taylor's Dissertation and History (Taylor, 1788-89; Gutenberg 74253, 79455)
                                                                  -> classical/proclus_euclid.json
  mysteries    Taylor, The Eleusinian and Bacchic Mysteries (1791; ed. Wilder 1891; Wikisource) -> classical/taylor_mysteries.json
  poets        Suetonius, Lives of Vergil and Terence (Rolfe 1914; LacusCurtius) -> classical/suetonius_poets.json
  tibullus     Tibullus, Elegies (Williams 1905; Gutenberg 9610) -> classical/tibullus.json
  manilius     Manilius, Astronomica (Creech 1697; EEBO-TCP) -> classical/manilius.json
  nemesius     Nemesius, On the Nature of Man (Wither 1636; EEBO-TCP) -> patristics/nemesius.json
  mela         Pomponius Mela, Chorography (Golding 1585; EEBO-TCP) -> classical/pomponius_mela.json
  herodian     Herodian, History (1698; EEBO-TCP) -> classical/herodian.json
  vegetius     Vegetius, Epitome of Military Science (Sadler 1572; EEBO-TCP) -> classical/vegetius.json
  horace       Horace, Epistles (Conington, 1870; Gutenberg 5419)              -> classical/horace_epistles.json
  lucian       Lucian, Hermotimus and Apology (Fowler, 1905; Gutenberg 6585); Plutarch, On the Pythian Oracles
               (Goodwin, 1870; Gutenberg 78851)                  -> classical/lucian_fowler.json, plutarch_morals_more.json
  imagines     Philostratus, Imagines; Callistratus (Fairbanks, 1931; theoi.com) -> classical/imagines.json
  hippocrates  Hippocrates, Nature of Man, Regimen in Health (Jones, 1931; IA)  -> classical/hippocrates_jones.json
  beowulf      Beowulf (Gummere, 1910; Gutenberg 981)                          -> medieval/beowulf.json
  malmesbury   William of Malmesbury (Giles, 1847; Gutenberg 50778)            -> medieval/william_of_malmesbury.json
  summa        Aquinas, Summa Theologica (Dominican Fathers; Gutenberg)        -> medieval/summa_theologica.json
  berkeley     Berkeley, Three Dialogues (1713; Gutenberg 4724)                -> reformation/berkeley_dialogues.json

Looked at and left out: Edmonds's Elegy and Iambus (1931; the open archive.org scans are DLI copies whose OCR is poor,
the Greek read as Latin letters, the clean ones lending-only); Banks's prose Theognis (1856; no line numbers);
Cicero's Brutus (E. Jones, 1776; Gutenberg 9776: no section numbers); the Younger Philostratus (theoi.com has nine of
his seventeen pictures); FitzGerald's Alexander of Aphrodisias On Fate (1931; not online).

Afterwards: python scripts/clean_corpora.py.

    python scripts/build_missing.py [step ...]
"""
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from build_religious_more import save  # noqa: E402
from build_world_texts import expect, gutenberg, roman  # noqa: E402
from build_cited import _get, _ia  # noqa: E402

_SUP = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")


def _verses(chapters: dict) -> dict:
    return {c: {str(i): v for i, v in enumerate(vs, 1)} for c, vs in chapters.items()}


# ── Hippolytus, The Apostolic Tradition ──────────────────────────────────────

def apostolic_tradition() -> None:
    """Easton's translation (1934; Gutenberg 61614, its copyright not renewed). Chapter = Easton's chapter, verse = his
    superscript section numbers; the margin sigla (LAT, GRE, ETH...) that say which version a passage follows, the
    note marks and his notes are left out, the part headings kept in italics before the chapter they open."""
    t = gutenberg(61614)
    start = t.index("\n", t.index("TRANSLATION\n", t.index("THE APOSTOLIC TRADITION OF HIPPOLYTUS")))
    end = t.index("\n                                NOTES\n", start)
    body = t[start:end]
    body = re.sub(r"(?m)^(?:[A-Z]{3,4}(?:\[\d+\])?)(?=\s)", "", body)       # (margin sigla)
    body = re.sub(r"\[\d+\]", "", body)
    chapters, cur, head, later = {}, None, None, False
    for para in re.split(r"\n\s*\n", body):
        lines = [l.strip() for l in para.splitlines() if l.strip()]
        if not lines:
            continue
        p = " ".join(lines)
        p = re.sub(r"\s+", " ", p).strip()
        if p == "LATER ADDITIONS":                       # (Easton's additions to chapters, their sections numbered on)
            later = True
            continue
        if re.match(r"On th(?:is|ese) sections?\b|It may be further observed", p) or re.search(r"\bcompare pp?\. \d", p):   # (Easton's comments)
            continue
        if later and len(p) > 120 and not re.search(r"[⁰¹²³⁴⁵⁶⁷⁸⁹]", p):   # (his discussion of the additions)
            continue
        if re.fullmatch(r"PART [IV]+", p):
            head = f"*{p.title().replace('Iv', 'IV').replace('Iii', 'III').replace('Ii', 'II')}*"
            continue
        m = re.match(r"(\d+)\. (.*)", p)
        if m and (cur is None or later or int(m.group(1)) > int(cur)):
            cur, p = m.group(1), m.group(2)
            chapters.setdefault(cur, [])
            if head:
                chapters[cur].append(head)
                head = None
        if cur is None:
            continue
        p = re.sub(r"_([^_]+)_", r"*\1*", p)
        chapters[cur].append(p)
    out = {}
    for c, paras in chapters.items():
        text = "\n".join(paras)
        parts = re.split(r"([⁰¹²³⁴⁵⁶⁷⁸⁹]+)", text)
        verses = {}
        lead = parts[0].strip()
        for k in range(1, len(parts), 2):
            n = parts[k].translate(_SUP)
            v = parts[k + 1].strip()
            if lead:
                v, lead = f"{lead}\n{v}", ""
            verses[n] = (verses[n] + "\n" + v) if n in verses else v
        if lead:
            verses.setdefault("1", lead)
        out[c] = {k: re.sub(r" *\n *", "\n", v).strip() for k, v in verses.items()}
    out = dict(sorted(out.items(), key=lambda kv: int(kv[0])))
    expect(len(out) >= 28, f"Apostolic Tradition: {len(out)} chapters")
    save("patristics/apostolic_tradition.json", "trans. Burton Scott Easton (1934)",
         {"The Apostolic Tradition": out})


# ── shared: Gutenberg paragraphs and roman-numbered chapters ─────────────────

def _paras(block: str) -> list:
    """paragraphs without footnote blocks, note marks, illustrations or rules; Gutenberg's _italics_ as *italics*"""
    block = re.sub(r"(?ms)^\[Footnote [^\]]*?:.*?\]\s*$", "", block)
    block = re.sub(r"(?s)\[Illustration[^\]]*\]", "", block)
    block = re.sub(r"(?m)^ *\[\d+\] (?:.+(?:\n|\Z))*", "", block)                          # (footnotes set as "[12] ...")
    block = re.sub(r"\[\d+\]|\{\d+[a-z]?\}|\[[A-Z]\]", "", block)
    out = []
    for p in re.split(r"\n\s*\n", block):
        p = re.sub(r"\s+", " ", " ".join(l.strip() for l in p.strip().splitlines())).strip()
        p = re.sub(r"_([^_]+)_", r"*\1*", p)
        if p and not re.fullmatch(r"[*\s.]+", p):
            out.append(p)
    return out


def _roman_chapters(block: str, what: str, lead_italic=True, gap=2, least=4) -> dict:
    """{chapter: [paragraphs]} for a block whose chapters open "IV. ..." (a numeral one or two above the last)"""
    out, cur, lead = {}, 0, []
    for p in _paras(block):
        m = re.match(r"([IVXLC]+)\. (?=\S)", p)
        if m and cur < roman(m.group(1)) <= cur + gap:
            cur = roman(m.group(1))
            out[str(cur)] = lead + [p[m.end():]]
            lead = []
        elif cur == 0:
            if lead_italic:
                lead.append(p if re.fullmatch(r"\*[^*]+\*", p) else f"*{p.replace('*', '')}*")
        else:
            out[str(cur)].append(p)
    expect(len(out) >= least, f"{what}: {len(out)} chapters")
    return out


# ── Cicero, the rhetorical works (Yonge) ─────────────────────────────────────

def cicero_rhetoric() -> None:
    """Yonge's translations (Bohn, reprinted 1903; Gutenberg 11080, the fourth volume of the Orations): On Invention
    (2 books, book.chapter), the Orator, the Topics, the Oratorical Partitions and On the Best Style of Orators (by
    chapter). Yonge's prefatory notes in italics at the head of the first chapter; his footnotes left out."""
    t = gutenberg(11080)
    t = re.sub(r"(?m)^\s*\*\s+\*\s+\*\s+\*\s+\*\s*$|^BOOK I+\.\s*$", "", t)
    i1 = t.index("RHETORICAL INVENTION.\n", t.index("OF THE TREATISE BY M.T. CICERO ON"))
    i2 = t.index("INVENTION, OF M.T. CICERO.")
    i3 = t.index("THE ORATOR OF M.T. CICERO.")
    i4 = t.index("DEDICATED TO CAIUS TREBATIUS.")
    i5 = t.index("A DIALOGUE CONCERNING ORATORICAL PARTITIONS.\n", i4)
    i6 = t.index("THE TREATISE OF M. T. CICERO ON THE BEST STYLE OF ORATORS.")
    i7 = t.index("END OF THE TREATISE.", i6)
    inv = {f"1.{c}": v for c, v in _roman_chapters(t[t.index("\n", i1):i2], "On Invention I", gap=4).items()}
    inv.update({f"2.{c}": v for c, v in _roman_chapters(t[t.index("\n", i2):i3], "On Invention II", gap=4).items()})
    books = {"Cicero: On Invention": inv}
    for name, a, b in [("Orator", i3, i4), ("Topics", i4, i5), ("Oratorical Partitions", i5, i6),
                       ("On the Best Style of Orators", i6, i7)]:
        block = t[t.index("\n", a):b]
        block = re.sub(r"(?m)^(?:BY MARCUS TULLIUS CICERO\.|ADDRESSED TO MARCUS BRUTUS\.|THE ARGUMENT\.)\s*$", "", block)
        books[f"Cicero: {name}"] = _roman_chapters(block, name, gap=4)
    expect(sum(k.startswith("1.") for k in inv) > 35 and sum(k.startswith("2.") for k in inv) > 35,
           f"On Invention: {len(inv)} chapters")
    save("classical/cicero_rhetoric.json", "trans. C. D. Yonge (1903)", {k: _verses(v) for k, v in books.items()})


def cicero_republic() -> None:
    """Featherstonhaugh's translation of the palimpsest Mai found (1829; Gutenberg 54161): books I-V, book.chapter by
    Mai's chapter numbers (Scipio's Dream, all that is left of book VI, is in the library already). The notes of pages
    wanting and the footnotes left out; the asterisks that mark the gaps kept."""
    t = gutenberg(54161)
    t = t[:t.index("TRANSCRIBER’S NOTES")]
    t = re.sub(r"(?m)^Footnote \d+:\n(?:\n|  .*\n)*", "", t)
    t = re.sub(r"(?m)^ *\[[^\]\n]*wanting\.?\]\s*$", "", t)
    t = re.sub(r"(?m)^ *CICERO’S REPUBLIC\.\s*$|^-{5,}\s*$", "", t)
    t = re.sub(r"\*(?:\s+\*)+", "…", t)                           # (a gap: one mark)
    t = re.sub(r"(?m)^L\. ", "L\u200b. ", t)                     # (Laelius speaking, not a chapter L)
    heads = list(re.finditer(r"(?m)^ +BOOK ([IVX]+)\.\s*$", t))
    expect(len(heads) == 5, f"Republic: {len(heads)} books")
    out = {}
    for n, h in enumerate(heads):
        block = t[h.end():heads[n + 1].start() if n + 1 < len(heads) else len(t)]
        chapters = _roman_chapters(block, f"Republic {h.group(1)}", lead_italic=False, gap=12, least=2)
        out.update({f"{roman(h.group(1))}.{c}": [p.replace("\u200b", "") for p in v] for c, v in chapters.items()})
    expect(len(out) > 110, f"Republic: {len(out)} chapters")
    save("classical/cicero_republic.json", "trans. G. W. Featherstonhaugh (1829)", {"Cicero: On the Republic": _verses(out)})


def cleanthes() -> None:
    """Cleanthes' Hymn to Zeus in hexameters (appendix B to Crossley's Golden Sayings of Epictetus, 1903;
    Gutenberg 871): chapter 1, verse = line. 36 lines to the Greek's 39, line for line near enough that "we are thine
    offspring" (Acts 17:28) falls on line 4 as in the Greek."""
    t = gutenberg(871)
    i = t.index("The Hymn of Cleanthes\n\nChiefest")
    lines = [l.strip() for l in t[t.index("\n", i):].strip().splitlines() if l.strip()]
    end = next(n for n, l in enumerate(lines) if l.startswith("Than without stint"))
    lines = lines[:end + 1]
    expect(len(lines) == 36 and lines[3].startswith("For that we are Thine offspring"), f"Cleanthes: {len(lines)} lines")
    save("classical/cleanthes_hymn.json", "trans. Hastings Crossley (1903)",
         {"Cleanthes: Hymn to Zeus": {"1": {str(n): l for n, l in enumerate(lines, 1)}}})


def alexiad() -> None:
    """Anna Comnena's Alexiad in Dawes's translation (1928), from the Internet Medieval Sourcebook's etext:
    book.chapter, verse = paragraph; book 0 is Anna's prologue (its chapters I-IV). A chapter starts at a paragraph
    opening with the next numeral (Anna's "I" is not one). Each book's summary leads its first chapter in italics.
    Left out: page numbers [57] and the etext's bracketed notes [#...]; its glosses [*Otranto] kept, as [Otranto]."""
    out = {}
    for b in range(0, 16):
        page = "AnnaComnena-Alexiad-intro.asp" if b == 0 else f"AnnaComnena-Alexiad{b:02d}.asp"
        t = _get("https://sourcebooks.fordham.edu/basis/" + page, "fordham")
        body = t[t.find("THE ALEXIAD OF ANNA COMNENA"):]
        paras = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", p))).strip()
                 for p in re.findall(r"(?is)<p\b[^>]*>(.*?)</p>", body)]
        cur, lead = 0, []
        for p in paras:
            if p.startswith(("Complete Text |", "Source.", "Unless otherwise indicated")):
                break
            p = re.sub(r"\s*\[#[^\]]*\]|\s*\[\d+\]\s*", " ", p).replace("[* ", "[").replace("*", "")   # (glosses kept; stray asterisks)
            p = re.sub(r"\s+([,.;:!?])", r"\1", re.sub(r"\s+", " ", p)).strip()
            p = re.sub(r'^" ', '"', re.sub(r"\s+\.", ".", p))
            if not p or p == "END" or p.startswith(("THE ALEXIAD", "BOOK ")):
                continue
            m = re.match(r"([\"“]?)([IVXL]+)\.? (?=[\"“A-Z])", p)
            if m and roman(m.group(2)) == cur + 1 and not (m.group(2) == "I" and cur and not m.group(1)):
                cur += 1
                out[f"{b}.{cur}"] = lead + [re.sub(r'^" ', '"', m.group(1) + p[m.end():])]
                lead = []
            elif cur == 0:
                lead.append(f"*{p}*")
            else:
                out[f"{b}.{cur}"].append(p)
        expect(cur >= (4 if b == 0 else 8), f"Alexiad {b}: {cur} chapters")
    expect(len(out) == 169, f"Alexiad: {len(out)} chapters")
    save("medieval/alexiad.json", "trans. Elizabeth A. S. Dawes (1928)", {"The Alexiad": _verses(out)})


def _lacus_anchored(page: str) -> list:
    """[(anchor, text)] of a LacusCurtius page whose paragraphs open with a link to the Latin or Greek beside them,
    <A NAME="1.47" HREF="L/...">, and with an empty <A NAME="1.20"></A> inside them where a later line starts: the\n    anchor is the original's book.line (or section) where the text starts.
    Left out, as in build_latin.lacus: note numbers, page numbers, Thayer's pop-ups, headings and the notes."""
    from build_latin import TAG, _lacus_text
    from fetch_lacus import fetch
    t = fetch(page)
    ends = [i for i in (t.find('<HR CLASS="endnotes"'), t.find('<TABLE CLASS="footer"')) if i > 0]
    t = t[:min(ends)] if ends else t
    t = re.sub(r"(?s)<!--.*?-->", "", t)
    t = re.sub(rf'(?is)<A CLASS="(?:ref|parallel|conversion)"{TAG}>.*?</A>|<SPAN CLASS="pagenum">.*?</SPAN>', "", t)
    t = re.sub(rf"(?is)<(H[1-4])\b{TAG}>.*?</\1>", "", t)
    t = t.replace("&shy;", "").replace("&#8288;", "").replace("­", "")
    marks = list(re.finditer(rf'(?is)<A NAME="([^"]+)" HREF="\s*[LGH]/[^"]*"{TAG}>\s*<IMG{TAG}>\s*</A>|<A NAME="(\d[^"]*)">\s*</A>', t))
    out = []
    for n, m in enumerate(marks):
        body = t[m.end():marks[n + 1].start() if n + 1 < len(marks) else len(t)]
        text = re.sub(r"\s*\n\s*", " ", _lacus_text(body)).strip()
        if text:
            out.append((m.group(1) or m.group(2), text))
    return out


def rutilius() -> None:
    """Rutilius Namatianus, On His Return (De reditu suo), in Duff's Loeb (Minor Latin Poets, 1934), from
    LacusCurtius: chapter = book, verse = the Latin line a paragraph of the prose translation starts at (with gaps:
    "Rutilius 1:47" is the hymn to Rome)."""
    out = {}
    for anchor, text in _lacus_anchored("E/Roman/Texts/Rutilius_Namatianus/text*.html"):
        b, _, line = anchor.partition(".")
        out.setdefault(b, {})[line] = text
    expect(set(out) == {"1", "2"} and len(out["1"]) + len(out["2"]) == 54, f"Rutilius: {[(b, len(v)) for b, v in out.items()]}")
    save("classical/rutilius_namatianus.json", "trans. J. Wight Duff and Arnold M. Duff (1934)",
         {"Rutilius Namatianus: On His Return": out})


def oppian() -> None:
    """Oppian's Halieutica (On Fishing), in Mair's Loeb (1928), from LacusCurtius: chapter = book, verse = the Greek
    line a paragraph of the prose translation starts at (with gaps). The Cynegetica, by the other Oppian, isn't cited."""
    out = {}
    for b in range(1, 6):
        out[str(b)] = {a: text for a, text in _lacus_anchored(f"E/Roman/Texts/Oppian/Halieutica/{b}*.html")}
        expect(len(out[str(b)]) > 12 and all(a.isdigit() for a in out[str(b)]), f"Halieutica {b}: {len(out[str(b)])}")
    save("classical/oppian_halieutica.json", "trans. A. W. Mair (1928)", {"Oppian: Halieutica": out})


def dio_chrysostom() -> None:
    """Dio Chrysostom's eighty Discourses, in Cohoon and Crosby's Loeb (1932-51), from LacusCurtius: chapter =
    discourse, verse = the Loeb's section. The Loeb's Discourse 77/78 (On Envy) is chapter 77."""
    from build_latin import lacus
    out = {}
    for n in [*range(1, 77), "77_and_78", 79, 80]:
        secs = {}
        for chapter in lacus([f"E/Roman/Texts/Dio_Chrysostom/Discourses/{n}*.html"]).values():
            for s, text in chapter.items():
                secs[s] = (secs[s] + " " + text) if s in secs else text
        key = "77" if n == "77_and_78" else str(n)
        if "1" not in secs:                       # (section 1 unmarked, after the discourse's title: 27)
            from build_latin import _lacus_text
            from fetch_lacus import fetch
            t = fetch(f"E/Roman/Texts/Dio_Chrysostom/Discourses/{n}*.html")
            t = t[:t.index('<A CLASS="sec"')]
            t = re.sub(r'(?is)<A CLASS="(?:ref|parallel|conversion)"(?:[^>"]|"[^"]*")*>.*?</A>|<SPAN CLASS="pagenum">.*?</SPAN>',
                       "", t).replace("&#8288;", "").replace("\u2060", "")
            first = _lacus_text(t[max(t.rfind("</H3>"), t.rfind("</H4>")) + 5:])
            secs = {"1": re.sub(r"\s*\n\s*", " ", first), **secs}
        expect(len(secs) >= 2 and "1" in secs, f"Dio Chrysostom {key}: {list(secs)[:5]}")
        out[key] = dict(sorted(secs.items(), key=lambda kv: int(re.sub(r"\D.*", "", kv[0]) or 0)))
    save("classical/dio_chrysostom.json", "trans. J. W. Cohoon and H. Lamar Crosby (1932-1951)",
         {"Dio Chrysostom: Discourses": out})


def dionysius_ra() -> None:
    """Dionysius of Halicarnassus, Roman Antiquities, in Cary's Loeb (1937-50), from LacusCurtius: book.chapter,
    verse = section, as the Loeb numbers them; books 12-20 survive only in excerpts, numbered the same way."""
    from build_latin import lacus
    pages = {b: [f"{b}{x}*.html" for x in parts] for b, parts in
             {1: "ABCD", 2: "ABC", 3: "ABCD", 4: "ABCD", 5: "ABCD", 6: "ABCD", 7: "ABC", 8: "ABCD", 9: "ABC",
              10: "ABCD", 11: "ABC"}.items()}
    pages.update({b: [f"{b}*.html"] for b in (12, 13, 14, 15, 16, 19, 20)})
    pages[17] = ["17-18*.html"]
    out = {}
    for b, names in pages.items():
        chapters = lacus([f"E/Roman/Texts/Dionysius_of_Halicarnassus/{p}" for p in names], prefix=f"{b}.")
        out.update({c: v for c, v in chapters.items() if v})
    save("classical/dionysius_roman_antiquities.json", "trans. Earnest Cary (1937-1950)",
         {"Dionysius of Halicarnassus: Roman Antiquities": out})


def aelian() -> None:
    """Aelian's Various History in Thomas Stanley's translation (1665), from the transcription at
    penelope.uchicago.edu/aelian/: book.chapter, verse 1 the chapter's title in italics with its first paragraph.
    Stanley's spelling kept; his note marks and the notes left out."""
    out = {}
    for b in range(1, 15):
        t = _get(f"http://penelope.uchicago.edu/aelian/varhist{b}.xhtml", "aelian")
        t = t[t.index("<hr />", t.index('class="chapters"')):]
        t = t[:t.index('<p class="center">Notes</p>')] if '<p class="center">Notes</p>' in t else t
        t = re.sub(r'(?s)<a href="#note\d+"[^>]*>\s*<sup>.*?</sup>\s*</a>\s*', "", t)
        cur, n = None, 0
        for cls, body in re.findall(r'(?s)<p class="([^"]*)"[^>]*>(.*?)</p>', t):
            body = re.sub(r"\*(?:\s*\*)+", "…", body).replace("*", "")      # (Stanley's gaps and note stars)
            text = re.sub(r"(?s)<i>\s*(.*?)\s*</i>", r"*\1*", body)
            text = html.unescape(re.sub(r"<[^>]+>", "", text))
            text = re.sub(r"\s+", " ", text).strip()
            text = re.sub(r"\s+([;:?!])", r"\1", text).replace("**", "").replace("ß", "ss").replace("[ ", "[")   # (the long-s ligature)
            if cls == "chapter1":
                m = re.search(r"([IVXLC]+)\.?$", text)
                n = roman(m.group(1))
                cur = out.setdefault(f"{b}.{n}", [])
            elif cur is None or not text or text in ("The End.", "THE END"):
                continue
            elif cls == "chapter2":
                cur.append(f"*{text.replace('*', '')}*")
            else:
                if cur and len(cur) == 1 and cur[0].startswith("*") and cur[0].endswith("*") and "\n" not in cur[0]:
                    cur[0] += "\n" + text
                else:
                    cur.append(text)
        expect(n > 10, f"Aelian book {b}: {n} chapters")
    expect(len(out) > 300, f"Aelian: {len(out)} chapters")
    save("classical/aelian_various_history.json", "trans. Thomas Stanley (1665)",
         {"Aelian: Various History": _verses(out)})


# ── Berkeley, Three Dialogues ────────────────────────────────────────────────

def berkeley() -> None:
    """Berkeley's Three Dialogues between Hylas and Philonous (1713; Gutenberg 4724): chapter = dialogue, verse = a
    speech (a paragraph)."""
    t = gutenberg(4724)
    parts = re.split(r"(?m)^\s*THE (FIRST|SECOND|THIRD) DIALOGUE\s*$", t)
    expect(len(parts) == 7, f"Berkeley: {len(parts)} parts")
    out = {}
    for n, (_, body) in enumerate(zip(parts[1::2], parts[2::2]), 1):
        paras = [p for p in _paras(body) if not re.match(r"(THE END|End of)", p)]
        out[str(n)] = paras
    save("reformation/berkeley_dialogues.json", "George Berkeley (1713)",
         {"Three Dialogues between Hylas and Philonous": _verses(out)})


# ── Horace, Epistles (Conington) ─────────────────────────────────────────────

def horace_epistles() -> None:
    """Conington's verse translation (1870; Gutenberg 5419) of the Epistles: chapter = book.epistle, verse = a line of
    the translation (which follows the Latin closely but not line for line). The Satires and Art of Poetry in the same
    volume are left out (the Art of Poetry is in from Perseus)."""
    t = gutenberg(5419)
    a = t.index("THE EPISTLES.\n\nBOOK I.")
    b = t.index("THE EPISTLES\n\nBOOK II.", a)
    c = t.index("ART OF POETRY", b)
    c = t.rfind("\n\n\n", b, c)
    out = {}
    for book, block in ((1, t[a:b]), (2, t[b:c])):
        block = block[block.index("BOOK I"):]
        parts = re.split(r"(?m)^([IVX]+)\. (.+)$", block)
        for num, title, body in zip(parts[1::3], parts[2::3], parts[3::3]):
            lines = [l.strip() for l in body.split("\n") if l.strip()]
            if lines and lines[0].isupper():                # (the Latin opening words)
                lines = lines[1:]
            lines = [re.sub(r"_([^_]+)_", r"*\1*", l) for l in lines]
            title = title.strip().rstrip(".")
            title = (_titlecase(title) if title.isupper() else re.sub(r"^TO\b", "To", title)).replace("Iccitus", "Iccius")   # (its misprint)
            out[f"{book}.{roman(num)}"] = [f"*{title}*\n{lines[0]}"] + lines[1:]
    counts = [sum(k.startswith(f"{b}.") for k in out) for b in (1, 2)]
    expect(counts == [20, 2] or counts == [20, 3], f"Horace Epistles: {counts}")
    save("classical/horace_epistles.json", "trans. John Conington (1870)", {"Horace: Epistles": _verses(out)})


# ── Beowulf (Gummere) ────────────────────────────────────────────────────────

def beowulf() -> None:
    """Gummere's translation (1910; Gutenberg 981): chapter = the fitt (0 the prelude), verse = a line. His note marks
    ({5a}) and notes left out."""
    t = gutenberg(981)
    t = t[t.index("PRELUDE OF THE FOUNDER"):]
    end = re.search(r"(?m)^\s*(?:NOTES|\{Footnote|Footnotes|\*\*\* ?END)", t)
    if end:
        t = t[:end.start()]
    t = re.sub(r"\s*\{\d+[a-z]?\}", "", t)
    parts = re.split(r"(?m)^([IVXL]+)\s*$", t)
    out = {"0": [l.strip() for l in parts[0].split("\n")[1:] if l.strip()]}
    for num, body in zip(parts[1::2], parts[2::2]):
        out[str(roman(num))] = [l.strip() for l in body.split("\n") if l.strip()]
    lines = sum(len(v) for v in out.values())
    expect(len(out) >= 42 and 3000 < lines < 3300, f"Beowulf: {len(out)} fitts, {lines} lines")
    save("medieval/beowulf.json", "trans. Francis B. Gummere (1910)", {"Beowulf": _verses(out)})


# ── Cassiodorus, Variae (Hodgkin) ────────────────────────────────────────────

def cassiodorus() -> None:
    """Hodgkin's condensed translation of the Variae (1886; Gutenberg 18590): chapter = book.letter, verse = a
    paragraph. Hodgkin's sidenotes (his summaries), footnotes and introduction left out; where he only summarises a
    letter, the summary is the letter's text, as he printed it."""
    t = gutenberg(18590)
    a = t.index("\nBOOK I.\n", t.index("\nBOOK I.\n") + 10)
    end = re.search(r"(?m)^\s*THE END\.\s*$", t[a:])
    t = t[a:a + end.start()] if end else t[a:]
    t = re.sub(r"(?s)\[Sidenote:[^\]]*\]", "", t)
    t = re.sub(r"(?s)\n\[Footnote [^:]*:.*?\]\s*?\n(?=\s*\n)", "\n", t)
    out = {}
    parts = re.split(r"(?m)^BOOK ([IVX]+)\.\s*$", "\n" + t)
    for bnum, body in zip(parts[1::2], parts[2::2]):
        b = roman(bnum)
        prev = max([int(k.split(".")[1]) for k in out if k.startswith(f"{b}.")] or [0])
        letters = re.split(r"(?m)^(\d+)\. (.+)$", body)
        for num, title, text in zip(letters[1::3], letters[2::3], letters[3::3]):
            n = int(num)
            if n <= prev or re.search(r"[a-z]", re.sub(r"\[[^\]]*(?:\]|$)|\([^)]*(?:\)|$)", "", title)) or n > prev + 25:   # (a numbered list inside a letter)
                key = f"{b}.{prev}"
                if key not in out:
                    continue
                out[key][-1] += f"\n{num}. {title}"
                out[key] += _paras(text)
                continue
            prev = n
            paras = [p for p in _paras(text) if not re.fullmatch(r"CONTAINING .*", p) and p.count("|") < 3]   # (and his family trees)
            title = re.sub(r"\[\d+\]", "", title).strip()
            while paras and (title.count("[") > title.count("]") or title.count("(") > title.count(")")):
                title += " " + paras.pop(0)
            title = re.sub(r"[A-Z][A-Z'\-]+", lambda m: m.group(0).capitalize() if m.group(0) not in ("A.D", "II", "III", "IV") else m.group(0), title)
            title = re.sub(r"\b(To|Of|The|And|In|On|For|Or|By|At|A)\b(?!\.)", lambda m: m.group(0).lower(), title)
            title = title[0].upper() + title[1:]
            out[f"{b}.{n}"] = [f"*{title.rstrip('.')}*"] + paras
    books = sorted({int(k.split(".")[0]) for k in out})
    expect(books == list(range(1, 13)), f"Cassiodorus: books {books}")
    expect(len(out) > 420, f"Cassiodorus: {len(out)} letters")
    save("patristics/cassiodorus_variae.json", "trans. Thomas Hodgkin (1886), condensed", {"Variae": _verses(out)})


# ── William of Malmesbury (Giles) ────────────────────────────────────────────

def malmesbury() -> None:
    """Giles's revision of Sharpe (1847; Gutenberg 50778): the Gesta Regum Anglorum (5 books) and the Historia Novella
    (3 books). Chapter = book.chapter in Giles's chapters (book.0 a book's preface or prologue; books III and V, which
    he doesn't divide, are book.1), verse = a paragraph. His sidenotes, footnotes and index left out."""
    t = gutenberg(50778)
    t = re.sub(r"(?s)\[Sidenote:(?:[^\[\]]|\[[^\]]*\])*\]", "", t)
    a = t.index("\nPREFACE.", t.index("FOOTNOTES."))
    m = t.index("\nTHE MODERN HISTORY.", a)
    end = t.index("\nINDEX.", m)

    def books(block: str, first_preface: bool) -> dict:
        out = {}
        parts = re.split(r"(?m)^\s*BOOK ([IVX]+)\.\s*$", block)
        if first_preface and _paras(parts[0]):
            out["0"] = _paras(parts[0])
        for bn, body in zip(parts[1::2], parts[2::2]):
            b = roman(bn)
            chs = re.split(r"(?m)^\s*(CHAP\. [IVX]+\.|PREFACE\.|PROLOGUE\.)\s*$", body)
            if _paras(chs[0]):
                out[f"{b}.1"] = _paras(chs[0])
            for head, text in zip(chs[1::2], chs[2::2]):
                n = 0 if head in ("PREFACE.", "PROLOGUE.") else roman(head[6:-1])
                if not n and len(chs) == 3:                         # (a book with no chapters: all of it as b.1)
                    n = 1
                key = f"{b}.{n}"
                paras = _paras(text)
                if n and paras and re.fullmatch(r"\*[^*]+\*(?: \[A\.D\..*\])?", paras[0]):
                    paras[0] = re.sub(r"\s*\[A\.D\..*\]$", "", paras[0])   # (the chapter's title, kept in italics)
                out[key] = paras
        return out

    gesta = books(t[a:m], True)
    novella = books(t[m:end].split("\n", 2)[2], True)
    for name, d in (("Gesta Regum Anglorum", gesta), ("Historia Novella", novella)):
        for k in list(d):
            d[k] = [p for p in d[k] if not re.fullmatch(r"PREFACE[.,]?|ADDRESSED TO .*|THE END\.?", p)]
            if not d[k]:
                del d[k]
    expect(sum(k.startswith("2.") for k in gesta) >= 13 and "5.1" in gesta and "1.1" in novella,
           f"Malmesbury: {list(gesta)} {list(novella)}")
    save("medieval/william_of_malmesbury.json", "trans. J. A. Giles (1847)",
         {"Gesta Regum Anglorum": _verses(gesta), "Historia Novella": _verses(novella)})


# ── Lucian (Fowler) and Plutarch (Shilleto, Goodwin) ─────────────────────────

def _section(t: str, head: str, after: int = 0, until: str = "") -> str:
    """the text from a heading line to the next heading of three or more capitalised words standing on its own"""
    a = t.index("\n" + head, after) + len(head) + 1
    if until:
        return t[a:t.index("\n" + until, a)]
    m = re.search(r"\n\n\n+ *[A-Z][A-Z'‘’ ,.\-]{8,}\n", t[a:])
    return t[a:a + m.start()] if m else t[a:]


def _numbered(block: str, mark: str, what: str) -> dict:
    """{section: [paragraphs]} for a block whose sections open "Sec. IV." or "4." """
    out, cur = {}, None
    for p in _paras(block):
        m = re.match(mark, p)
        if m:
            n = roman(m.group(1)) if not m.group(1).isdigit() else int(m.group(1))
            if cur is None or n == int(cur) + 1:
                cur = str(n)
                out[cur] = [p[m.end():].strip()]
                continue
        if cur is not None:
            out[cur].append(p)
    expect(len(out) > 5, f"{what}: {len(out)} sections")
    return out


def lucian_plutarch() -> None:
    """Lucian's Hermotimus and Apology for 'The Dependent Scholar' in the Fowlers' translation (1905; Gutenberg 6585),
    chapter 1, verse = a paragraph (they print no section numbers). Plutarch's Why the Pythian Priestess No Longer Gives
    Oracles in Verse in Goodwin's Morals, vol. 3 (1870; Gutenberg 78851), chapter = section: the Perseus copy of the
    same translation ("The Oracle at Delphi no Longer Given in Verse") lacks a third of its sections. (On Exile is in
    from Perseus as "Of Banishment, or Flying One's Country", so Shilleto's isn't added.)"""
    t = gutenberg(6585)
    start = t.index("APOLOGY FOR 'THE DEPENDENT SCHOLAR'", t.index("HERMOTIMUS, OR THE RIVAL") + 50)
    apol = _paras(_section(t, "APOLOGY FOR 'THE DEPENDENT SCHOLAR'", start - 5, "A SLIP OF THE TONGUE"))
    herm = _paras(_section(t, "HERMOTIMUS, OR THE RIVAL PHILOSOPHIES", start, "HERODOTUS AND AETION"))
    herm = [p for p in herm if not re.fullmatch(r"\*?[A-Z][A-Za-z ,]+\*?", p) or len(p) > 60]
    expect(len(apol) > 10 and len(herm) > 100, f"Lucian: {len(apol)} / {len(herm)} paragraphs")
    save("classical/lucian_fowler.json", "trans. H. W. and F. G. Fowler (1905)",
         {"Lucian: Hermotimus": _verses({"1": herm}), "Lucian: Apology for The Dependent Scholar": _verses({"1": apol})})

    t = gutenberg(78851)
    a = t.index("\nWHEREFORE THE PYTHIAN PRIESTESS NOW CEASES", 10000)
    b = re.search(r"\n\n\n+[A-Z][A-Z’' ,.\-]{12,}\n", t[a + 200:])
    pyth = _numbered(t[a:a + 200 + b.start()], r"(\d+)\. ", "Pythian Oracles")
    save("classical/plutarch_morals_more.json", "trans. John Philips, rev. W. W. Goodwin (1870)",
         {"On the Pythian Oracles": _verses(pyth)})


# ── Thomas Aquinas, Summa Theologica ─────────────────────────────────────────

_ORD = ["FIRST", "SECOND", "THIRD", "FOURTH", "FIFTH", "SIXTH", "SEVENTH", "EIGHTH", "NINTH", "TENTH", "ELEVENTH",
        "TWELFTH", "THIRTEENTH", "FOURTEENTH", "FIFTEENTH", "SIXTEENTH", "SEVENTEENTH", "EIGHTEENTH"]


def _titlecase(s: str) -> str:
    small = {"of", "the", "and", "in", "on", "to", "a", "an", "by", "for", "or", "at", "from", "with", "as"}
    s = re.sub(r"[A-Za-z][A-Za-z'’]*", lambda m: m.group(0)[0].upper() + m.group(0)[1:].lower(), s)
    return re.sub(r"(?<=\S )(" + "|".join(w.title() for w in small) + r")\b(?!\.)", lambda m: m.group(0).lower(), s)


def summa() -> None:
    """The Fathers of the English Dominican Province's translation (1911-25 edition; Gutenberg 17611, 17897, 18755,
    19950): one book a part (I, I-II, II-II, III; the Supplement isn't on Gutenberg), chapter = question.article
    (question.0 the question's title and list of points), verse = a paragraph (objections, "On the contrary", "I answer
    that", the replies)."""
    books = {}
    for gid, part, nq in ((17611, "I", 119), (17897, "I-II", 114), (18755, "II-II", 189), (19950, "III", 90)):
        t = gutenberg(gid).replace("\nOF MAN'S LAST END\n(In Eight", "\nQUESTION 1\n\nOF MAN'S LAST END\n(In Eight")   # (I-II lacks it)
        t = re.sub(r"_{6,}", "\n\n", t).replace("[*", "[")                 # ([*...] its translators' notes)
        t = t[re.search(r"(?m)^ *QUESTION 1\s*$", t).start():]
        out, q, cur, title = {}, 0, None, False
        for p in _paras(t):
            m = re.fullmatch(r"QUESTION (\d+)", p)
            a = re.match(r"(" + "|".join(_ORD) + r") ARTICLE\b(.*)", p)
            if m and q < int(m.group(1)) <= q + 2:
                q = int(m.group(1))
                cur, title = f"{q}.0", True
                out[cur] = []
                continue
            if a and len(p) < 60:
                tq = re.search(r"Q[.,]*\s*(\d+)", a.group(2))
                if tq and int(tq.group(1)) == q + 1:          # (a question whose heading the source lacks)
                    q += 1
                cur, title = f"{q}.{_ORD.index(a.group(1)) + 1}", True
                out[cur] = []
                continue
            if cur is None or re.fullmatch(r"(?:(?:FIRST|SECOND|THIRD) PART|TREATISE ON|END OF)[A-Z ,.():\-\d]*", p):
                continue
            if p.startswith("Objection 1:") and cur.endswith(".0"):   # (a question of one article, which has no heading)
                cur = f"{q}.1"
                out[cur] = []
            if title:
                p = f"*{_titlecase(p) if cur.endswith('.0') else p}*"
                title = False
            out[cur].append(p)
        expect(q == nq, f"Summa {part}: {q} questions")
        books[f"Summa Theologica {part}"] = out
    save("medieval/summa_theologica.json", "trans. Fathers of the English Dominican Province (1911-1925)",
         {k: _verses(v) for k, v in books.items()})


# ── Philostratus and Callistratus, Imagines (Fairbanks, 1931) ────────────────

def _theoi_sections(page: str) -> dict:
    """{"1.2": (title, [paragraphs])} from a theoi.com page whose sections open <h3>1.2 TITLE</h3>; notes left out"""
    h = _get(f"https://www.theoi.com/Text/{page}", "theoi")
    h = h.decode("utf-8", "replace") if isinstance(h, bytes) else h
    out = {}
    parts = re.split(r"<h3>(?:<a [^>]*></a>)?\s*([\d.]+)\s*(.*?)</h3>", h)
    if '<a name="0"></a>' in parts[0]:                              # (an untitled introduction)
        parts[:1] = ["", "0", "Introduction", "<p>" + parts[0].split('<a name="0"></a>', 1)[1]]
    for num, title, body in zip(parts[1::3], parts[2::3], parts[3::3]):
        body = body.split("<h3", 1)[0]
        body = re.split(r'<aside|<div id="sidebar|<footer', body, maxsplit=1)[0]
        paras = []
        for p in re.findall(r'(?s)<p(?![^>]*footnotes)[^>]*>(.*?)</p>', body):
            p = re.sub(r"(?s)<sup>.*?</sup>", "", p)
            p = re.sub(r"</?(?:em|i)>", "*", p)
            p = html.unescape(re.sub(r"<[^>]+>", "", p))
            p = re.sub(r"\s+", " ", p).strip()
            if p and p != "THE END":
                paras.append(p)
        if paras:
            title = re.sub(r"(?s)<sup>.*?</sup>", "", title)
            out[num.strip(".")] = (_titlecase(html.unescape(re.sub(r"<[^>]+>", "", title)).strip()), paras)
    return out


def imagines() -> None:
    """Fairbanks's Loeb (1931; public domain in Canada, and in the US from 1 January 2027), from theoi.com: the Elder
    Philostratus's Imagines (chapter = book.picture, 0 his introduction) and Callistratus's
    Descriptions (chapter = statue); verse = a paragraph, the picture's name in italics first. Fairbanks's notes left
    out; theoi.com has only nine of the Younger Philostratus's seventeen pictures, so he is left out."""
    books = {}
    elder = {}
    for page in ("PhilostratusElder1A.html", "PhilostratusElder1B.html", "PhilostratusElder2A.html",
                 "PhilostratusElder2B.html"):
        elder.update(_theoi_sections(page))
    for name, d in (("Philostratus: Imagines", elder),

                    ("Callistratus: Descriptions", _theoi_sections("Callistratus.html"))):
        books[name] = {k: [f"*{title}*\n{paras[0]}"] + paras[1:] for k, (title, paras) in d.items()}
    expect(sum(k.startswith("1.") for k in books["Philostratus: Imagines"]) == 31
           and sum(k.startswith("2.") for k in books["Philostratus: Imagines"]) == 34
           and len(books["Callistratus: Descriptions"]) == 14,
           f"Imagines: {[list(v) for v in books.values()]}")
    save("classical/imagines.json", "trans. Arthur Fairbanks (1931)", {k: _verses(v) for k, v in books.items()})


# ── Hippocrates, vol. 4 (Jones, 1931) ────────────────────────────────────────

_GREEK = re.compile(r"[\u0370-\u03ff\u1f00-\u1fff]")


def _loeb_english(t: str, heads: str) -> list:
    """the English paragraphs of a stretch of a Loeb's archive.org OCR: the Greek facing pages and their apparatus,
    the running heads (heads: a regex for their words), page numbers, line numbers and the English footnotes left out;
    hyphenated words and paragraphs run over a page joined; note marks dropped"""
    head = re.compile(r"\s*\b(?:" + heads + r"),?\s?\S{0,14}(?:\s\S{1,3})?\.?(?=\s|$)")
    paras, skip = [], False
    for c in re.split(r"\n\s*\n\s*\n+", t):
        s = c.strip()
        if not s:
            continue
        g = len(_GREEK.findall(s)) / len(s)
        if (re.fullmatch(r"[\d\s\]\[_]{1,8}|\d*\s*VOL\..*|[A-Za-z]{1,2}", s) or (len(s) < 60 and s.upper() == s and g < 0.1)
                or (len(s) < 60 and head.match(s))):
            skip = False                                    # (a page number or running head: a new page)
            continue
        if g > 0.05:
            skip = True                                     # (a Greek page, and its apparatus to the page's end)
            continue
        if re.match(r"\d{1,2} ?[A-Z‘“(]|[†*‘']\s", s):
            skip = True                                     # (the English notes, to the page's end)
        if skip:
            continue
        s = head.sub(" ", s)
        note = re.search(r"\n(?:\d{1,2}|[‘'*†]) [A-Z‘“(]", s)
        if note:                                            # (notes with no blank lines before them)
            s, skip = s[:note.start()], True
        s = re.sub(r"\n(?=[IVXL]{1,6}\. [A-Z])", "\n\n", s)                  # (a chapter opening with no blank line)
        for p in re.split(r"\n\s*\n", s):
            p = re.sub(r"(\w)- *\n\s*(\w)", r"\1\2", p)
            p = re.sub(r"\s+", " ", p).strip()
            if len(p) < 12 or re.fullmatch(r"[A-Z ,.;\-—|]+[^a-z]*", p):  # (stray marks; running heads)
                continue
            p = re.sub(r"(?<=[a-z.,;:!?’”])[\d}!]{1,2}(?=[\s,;:.—]|$)", "", p)
            p = re.sub(r"\s+([,;:.!?])", r"\1", re.sub(r"\s*_\s*", " ", p))
            if paras and not re.search(r"[.!?:’”\"]$", paras[-1]) and not re.match(r"[IVXLl1|ΙΧ]{1,6}(?:\.\d?)? [A-Z]", p):
                paras[-1] += " " + p
            else:
                paras.append(p)
    return paras

def hippocrates_jones() -> None:
    """W. H. S. Jones's Loeb Hippocrates, vol. 4 (1931; public domain in Canada, and in the US from 1 January 2027), from
    the archive.org OCR of the Toronto copy (hippocrates04hippuoft), whose English is clean: Nature of Man and Regimen
    in Health. Chapter = Jones's chapter, verse = a paragraph; the Greek, his notes and introduction left out."""
    t = _ia("hippocrates04hippuoft")
    a = t.index("l. He who is accustomed")
    b = t.index("HUMOURS", a + 1000)
    paras = [p.replace("Tue layman", "The layman").replace("man_ has", "man has").replace("giveit", "give it").replace("But ἴῃ summer", "But in summer").replace("one ἢ another", "one or another").replace("pains.1 ", "pains. ")
             for p in _loeb_english(t[a:b], "NATURE OF MAN|REGIMEN IN HEALTH")]
    works, cur, n = [], None, 0
    fix = str.maketrans({"l": "I", "1": "I", "|": "I", "Ι": "I", "Χ": "X", "Υ": "V"})
    for p in paras:
        m = re.match(r"([IVXLl1|ΙΧΥ]{1,6})(\.\d?)? (?=[A-Z‘“])", p)
        r = re.sub(r"(?<=I)L$", "I", m.group(1).translate(fix)) if m else ""     # (VIIL for VIII)
        num = roman(r) if m and re.fullmatch(r"[IVX]+", r) else None
        if num and (m.group(2) or num in (1, n + 1)) and (num == n + 1 or num == 1 or n + 1 < num <= n + 2):
            if num == 1:
                cur = {}
                works.append(cur)
            n = num
            cur[str(n)] = [p[m.end():]]
            continue
        if m and m.group(2) and cur is not None and num is None:   # (a numeral the OCR mangled past reading)
            n += 1
            cur[str(n)] = [p[m.end():]]
            continue
        cur[str(n)].append(p)
    expect(len(works) == 2, f"Hippocrates vol. 4: {[len(w) for w in works]} works")
    save("classical/hippocrates_jones.json", "trans. W. H. S. Jones (1931)",
         {"Nature of Man": _verses(works[0]), "Regimen in Health": _verses(works[1])})


# ── shared: archive.org OCR, two or three copies read against each other ─────
#
# The Toronto scans' OCR is good but not clean: it drops the hyphen of a word broken over a line, misreads a letter
# here and there (veiy, }rour, Scsevola for Scaevola), and runs the footnotes into the text. So: the running heads and
# the notes are taken out (from the plain text, or for a book whose notes fill half its pages, from the _djvu.xml by
# the notes' smaller type); broken words are joined where the library's own English knows the whole word; and where a
# word of one copy is one that English doesn't know, another scan of the same printing is read at that place.

_VOCAB = None


def _vocab():
    """word counts of the library's classical shelf, which is English enough to judge an OCR reading by"""
    global _VOCAB
    if _VOCAB is None:
        import json
        from collections import Counter
        c = Counter()

        def walk(o):
            if isinstance(o, str):
                c.update(re.findall(r"[a-z]+", o.lower()))
            elif isinstance(o, dict):
                for v in o.values():
                    walk(v)
        for p in sorted((ROOT / "data" / "classical").rglob("*.json")):
            if p.name not in ("index.json", "aliases.json", "originals.json"):
                walk(json.loads(p.read_text(encoding="utf-8")).get("books", {}))
        _VOCAB = c
    return _VOCAB


def _ocr_body(t: str, heads: str) -> str:
    """the running text of a stretch of plain OCR: running heads (heads: a regex for their words) with their page
    numbers, printer's signatures, and each page's footnotes (from a line opening with a note mark, or the run of long
    lines a note's smaller type makes, to the page's foot) removed"""
    import statistics
    t = re.sub(r"(?m)^[^\S\n]*DE\s+[NXK]AT\.?\s+ETC.*$|^[^\S\n]*[A-Z]{1,2}[^\S\n]*\d?[^\S\n]*$|^[^\S\n]*\d{1,3}[^\S\n]*$", "", t)
    head = re.compile(r"(?m)^[^\S\n]*(?:[\dA-Za-z^]{1,5}[.:]?[^\S\n]+){0,3}(?:" + heads
                      + r")\W{0,3}(?:[^\S\n]+[\dA-Za-z]{1,5}\.?){0,3}[^\S\n]*$")
    med = statistics.median(len(l.rstrip()) for l in t.split("\n") if l.strip())
    pages = []
    for pg in head.split(t):
        ls = pg.split("\n")
        idx = [i for i, l in enumerate(ls) if l.strip()]
        for k, i in enumerate(idx[2:], 2):
            l, nxt = ls[i], ls[idx[k + 1]] if k + 1 < len(idx) else ""
            if (re.match(r"[^\S\n]*(?:[1-9]|[*†‡§^])[^\S\n]{1,3}(?=[\"“‘'(A-Za-z])", l)
                    and not re.match(r"[^\S\n]*\d[^\S\n]+[A-Z]{2,}\b", l)) or \
                    (len(l.rstrip()) > med * 1.22 and len(nxt.rstrip()) > med * 1.22
                     and all(len(ls[j].rstrip()) > med * 1.1 or j == idx[-1] for j in idx[k:])):
                ls = ls[:i]
                break
        pages.append("\n".join(ls).strip("\n"))
    return _rejoin_pages(pages)


def _rejoin_pages(pages: list) -> str:
    """pages run together, a paragraph carried over a page joined up again"""
    text = ""
    for pg in pages:
        if not pg.strip():
            continue
        if text and (re.match(r"\s*[a-z]", pg) or not re.search(r"[.!?:\"”’\]]\s*$", text)) \
                and not re.match(r"\s*(?:[IVXLC]+\.\s|[A-Z\s.,]{8,}\n)", pg):
            text = text.rstrip() + "\n" + pg.lstrip()
        else:
            text += "\n\n" + pg
    return text


def _djvu_body(ident: str, heads: str) -> str:
    """a book's text from its archive.org _djvu.xml, the body type only: on each page the running head dropped, and
    everything from where the notes' smaller type starts to the page's foot; headings in capitals kept at any size"""
    import statistics
    import urllib.request
    path = ROOT / "scripts" / ".cache" / "ia" / f"{ident}_djvu.xml"
    if not path.exists():
        path.write_bytes(urllib.request.urlopen(urllib.request.Request(
            f"https://archive.org/download/{ident}/{ident}_djvu.xml",
            headers={"User-Agent": "ScriptureBotCorpusBuilder/1.0"}), timeout=300).read())
    word = re.compile(r'coords="(\d+),(\d+),(\d+),(\d+)[^"]*"[^>]*>([^<]*)</WORD>')
    pages = []
    for pg in re.split(r"<OBJECT ", path.read_text(encoding="utf-8", errors="replace"))[1:]:
        lines = []
        for par in re.findall(r"<PARAGRAPH>(.*?)</PARAGRAPH>", pg, re.S):
            for k, line in enumerate(re.findall(r"<LINE>(.*?)</LINE>", par, re.S)):
                ws = word.findall(line)
                if ws:
                    hs = sorted(int(w[1]) - int(w[3]) for w in ws)
                    lines.append((hs[len(hs) // 2], " ".join(html.unescape(w[4]).strip() for w in ws), k == 0))
        pages.append(lines)
    small = statistics.median(h for p in pages for h, t, _ in p if len(t) > 40) * 0.93
    out = []
    for lines in pages:
        if lines and (re.search(heads, lines[0][1]) or re.fullmatch(r"[\divxlcIVXLC.\s]{1,8}", lines[0][1])):
            lines = lines[1:]
        keep = []
        for i, (h, t, first) in enumerate(lines):
            heading = sum(c.isupper() for c in t) > 0.6 * sum(c.isalpha() for c in t) and len(t) < 140
            nxt = lines[i + 1] if i + 1 < len(lines) else None
            if not heading and h < small and keep and (nxt is None or nxt[0] < small or re.match(r"[1-9i*†]\s", t)
                                                       or sum(l[0] < small for l in lines[i:i + 4]) >= 3):
                break
            keep.append(("\n" if first and keep else "") + t)
        out.append("\n".join(keep))
    return _rejoin_pages(out)


def _unbreak(t: str) -> str:
    """a word broken over a line end, with its hyphen or (as the Toronto OCR has it) without, made whole where the
    library's English knows the whole word better than its halves"""
    V = _vocab()

    def join(m):
        a, hy, b = m.group(1), m.group(2), m.group(3)
        fa, fb, fj = V[a.lower()], V[b.lower()], V[(a + b).lower()]
        if hy:
            return a + b if fj or not (fa and fb) else f"{a}-{b}"
        return a + b if fj and (not fa or not fb or fj * 20 >= min(fa, fb)) else f"{a} {b}"
    return re.sub(r"([A-Za-z]+)(-?)[^\S\n]*\n[^\S\n]*([A-Za-z]+)", join, t)


def _notemarks(t: str) -> str:
    t = re.sub(r"(?<=[A-Za-z.,;:!?’”'\")\]])(?:[1-9]|[*†‡^])(?=[\s.,;:]|$)", "", t)
    t = re.sub(r"(?<=[?.!;,:])[^\S\n]+[*^†](?=\s)", "", t)                         # (a note mark standing alone)
    t = re.sub(r"(?<=[a-z])[^\S\n]+[12](?:[^\S\n]+[JI*^])?(?=\s+[A-Z])", "?", t)   # (a question mark read as 1 or 2)
    return re.sub(r"(?<=\s)0(?= [A-Z])", "O", t)


_TOK = re.compile(r"[A-Za-z]+|\d+|[^\w\s]")


def _vote(base: str, alts: list) -> str:
    """the base copy, where a word of it isn't English the library knows and another copy's reading at that place
    is, given that reading; a damaged stretch (a third of its words unknown) given the other copy's whole"""
    import difflib
    V = _vocab()

    def good(tok):
        return (tok.isalpha() and V[tok.lower()] > 0) or tok in ".,;:!?'\"()[]—-‘’“”"
    btoks = list(_TOK.finditer(base))
    bw = [m.group(0) for m in btoks]
    edits = {}
    for alt in alts:
        aw = _TOK.findall(alt)
        ops = difflib.SequenceMatcher(None, [w.lower() for w in bw], [w.lower() for w in aw], autojunk=False).get_opcodes()
        merged = []                         # (differences with no more than two words agreeing between them, as one)
        for op in ops:
            if merged and merged[-1][0] != "equal" and (op[0] != "equal" or op[2] - op[1] <= 2):
                m = merged.pop()
                merged.append(("replace", m[1], op[2], m[3], op[4]))
            else:
                merged.append(op)
        for op, i1, i2, j1, j2 in merged:
            seg, rep = bw[i1:i2], aw[j1:j2]
            if op == "replace" and 3 < len(seg) <= 40 and rep and len(rep) <= 40 and \
                    sum(not good(w) for w in seg) * 3 >= len(seg) and sum(good(w) for w in rep) >= 0.9 * len(rep) \
                    and 0.4 <= len(rep) / len(seg) <= 2.5 and not any(k[0] < i2 and k[1] > i1 for k in edits):
                edits[(i1, i2)] = [w for w in rep if good(w)]
        for op, i1, i2, j1, j2 in ops:
            if op == "equal" or any(k[0] < i2 and k[1] > i1 for k in edits):
                continue
            seg, rep = bw[i1:i2], aw[j1:j2]
            if op == "replace" and len(seg) <= 3 and 0 < len(rep) <= 3 and not all(map(good, seg)) and all(map(good, rep)):
                edits[(i1, i2)] = rep
            elif op == "delete" and len(seg) <= 2 and not any(map(good, seg)):
                edits[(i1, i2)] = []
    out, pos = [], 0
    for (i1, i2), rep in sorted(edits.items()):
        s, e = btoks[i1].start(), btoks[i2 - 1].end()
        if s < pos:
            continue
        txt = ""
        for w in rep:
            txt += w if not txt or re.fullmatch(r"[.,;:!?’”)\]]", w) or txt.endswith(("(", "[", "‘", "“")) else " " + w
        out.append(base[pos:s] + txt)
        pos = e
    out.append(base[pos:])
    return "".join(out)


_RESPELL = [("sse", "ae"), ("se", "ae"), ("ce", "ae"), ("oe", "ae"), ("ae", "oe"), ("rn", "m"), ("ii", "u"), ("iu", "in"),
            ("x", "u"), ("h", "b"), ("b", "h"), ("c", "e"), ("e", "c"), ("i", "l"), ("l", "i"), ("u", "n"), ("n", "u"),
            ("tt", "u"), ("v", "y"), ("y", "v"), ("j", "y"), ("ri", "n"), ("in", "m"), ("o", "e"), ("e", "o"), ("a", "e"),
            ("s", "a")]


def _respell(t: str) -> str:
    """a word the library's English doesn't know made one it knows by undoing one common misreading (ae read as se,
    m as rn, b as h...)"""
    V = _vocab()

    def fix(m):
        w = m.group(0)
        if V[w.lower()] or len(w) < 3:
            return w
        for a, b in _RESPELL:
            for k in [i for i in range(len(w)) if w.lower().startswith(a, i)]:
                c = w[:k] + (b.upper() if w[k:k + len(a)].isupper() else b) + w[k + len(a):]
                if V[c.lower()] >= 3:
                    return c
        return w

    def r_for(m):                                                 # (r read as i')
        c = m.group(0).replace("i'", "r")
        return c if V[c.lower()] else m.group(0)
    t = re.sub(r"\b[A-Za-z]+i'[a-z]+\b", r_for, t)
    return re.sub(r"[A-Za-z]+", fix, t)


def _ocr_paras(t: str) -> list:
    """paragraphs; one opening in lower case (after a verse quoted, or a line of a law) joined to the one before"""
    from collections import Counter
    forms = Counter(re.findall(r"\b[A-Za-z][a-z]+\b", t))

    def sentence_case(m):                      # (a name stays capitalised, as the rest of the text has it)
        words = m.group(2).split(" ")
        words = [w if i == 0 and len(w) == 1 else
                 (w[0] + w[1:].lower() if i == 0 or forms[w[0] + w[1:].lower()] >= forms[w.lower()] else w.lower())
                 for i, w in enumerate(words)]
        return m.group(1) + " ".join(words)
    out = []
    for p in re.split(r"\n\s*\n", t):
        p = re.sub(r"\s+([,;:.!?])", r"\1", re.sub(r"\s+", " ", p).strip())
        p = re.sub(r"\*(?:\s*\*)+", "…", p).replace("*", "")         # (asterisks marking a gap: one mark; a stray one)
        if not re.search(r"[A-Za-z]{3}", p):
            continue
        p = re.sub(r"^((?:[IVXLC]+\. )?[*…\s]*)((?:[A-Z]+ )*[A-Z]{2,})(?=[,;]? [a-z])", sentence_case, p)   # (opening words in capitals)
        if out and re.match(r"[a-z]", p):
            out[-1] += "\n" + p
        else:
            out.append(p)
    return out


def _ocr_copies(idents: list, start: str, end: str, heads: str, djvu=False) -> list:
    """the paragraphs of a stretch (start, end: regexes) of a book scanned more than once, the first copy read
    against the rest"""
    texts = []
    for ident in idents:
        t = _djvu_body(ident, heads) if djvu else _ia(ident)
        if djvu:
            t = re.sub(r"[^\S\n]*(?:\d{1,3}[^\S\n]+)?(?:PA[RE]\.?\s*\S{1,4}\.?\s+)?(?:" + heads
                       + r")\.?(?:\s+PA[RE]\.?\s*\S{1,4}\.?)?(?:[^\S\n]+\d{1,3})?", " ", t)
        a = re.search(start, t)
        b = re.search(end, t[a.end():]) if a else None
        if not b:
            print(f"  ({ident}: the stretch not found, left out)")
            continue
        seg = t[a.end():a.end() + b.start()]
        texts.append(_unbreak(_notemarks(seg if djvu else _ocr_body(seg, heads))))
    expect(len(texts) >= 2, f"{idents[0]}: {len(texts)} copies")
    return _ocr_paras(_respell(_vote(texts[0], texts[1:])))


def _fixes(paras: list, fixes: list) -> list:
    """the few readings no copy has right, each of which must be found"""
    text = "\n\n".join(paras)
    for a, b in fixes:
        if not (a in text if isinstance(a, str) else re.search(a, text)):
            print(f"  (fix not needed: {a})")
        text = text.replace(a, b) if isinstance(a, str) else re.sub(a, b, text)
    return text.split("\n\n")


def _ocr_chapters(paras: list, what: str, gap=3) -> dict:
    """{chapter: [paragraphs]} where a paragraph opens with the next chapter's numeral ("IV. ..."); what comes before
    the first, in italics, at the head of chapter 1"""
    out, cur, lead = {}, 0, []
    for p in paras:
        m = re.match(r"([IVXLC]+)\. (?=\S)", p)
        if m and cur < roman(m.group(1)) <= cur + gap:
            cur = roman(m.group(1))
            out[str(cur)] = lead + [p[m.end():]]
            lead = []
        elif cur == 0:
            lead.append(p if p.startswith("[") else f"*{p.replace('*', '')}*")
        else:
            out[str(cur)].append(p)
    return out


# ── Cicero, On the Laws and On Fate (Yonge); the Paradoxes (Edmonds) ──────────

def cicero_laws_fate() -> None:
    """Yonge's revision of Barham (Bohn, 1853), from the Toronto copy of the 1878 reprint (treatisesofcicer00ciceuoft)
    read against the 1853 (treatisescicero00ciceuoft): On the Laws, books I-III by book.chapter, and what survives of
    On Fate by chapter. The introductions to the books and the translator's preface in italics at the head of the
    first chapter; the notes and the fragments of the lost books of the Laws left out."""
    copies = ["treatisesofcicer00ciceuoft", "treatisescicero00ciceuoft"]
    fate = _ocr_copies(copies, r"\n\s*ON\s+FATE\.\s*\n", r"ON\s+THE\s+COMMONWEALTH", r"[O0][NXP]\s+[FP]ATE")
    fate = _fixes(fate, [("Op all", "Of all"), ("}rour", "your"), ("apyos Aoyos", "ἀργὸς λόγος"), ("CEdipus", "Œdipus"),
                         ("Pos'do-nius", "Posidonius"), (re.compile(r" \([^()\s]*[\^/][^()\s]*\)"), ""),
                         ("is lost.] I. … THAT", "is lost.]\n\nI. … That")])
    fate_ch = _ocr_chapters([p for p in fate if p != "PREFACE BY THE ORIGINAL TRANSLATOR."], "On Fate")
    laws = _ocr_copies(copies, r"\n\s*ON\s+THE\s+LAWS\.\s*\n(?=\s*BOOK)", r"\n\s*FRAGMENTS\.", r"[O0][NX]\s+TH[EB]\s+LAWS")
    laws = _fixes(laws, [("Ti'fi/3o£", "τύμβος"), ("Lacedecmon", "Lacedaemon"),
                         ("xmderstanding", "understanding"), ("eveiy", "every"), (" iu this", " in this"), ("suchas", "such as"),
                         ("vivd voce", "vivâ voce"), ("ncenice", "næniæ"), ("^Elius", "Ælius"),
                         ("(vo/xos)", "(νόμος)"), ("ve/u.w", "νέμω"), ("MCIVTIKT)", "μαντική"),
                         ("vop.o<j>v\\.a.Kes", "νομοφύλακες")])
    books, cur = {}, None
    for p in laws:
        m = re.fullmatch(r"\*?BOOK\s+(\S+?)\.?\*?", p)
        if m:
            cur = {"L": 1, "I": 1, "II": 2, "IIJ": 3, "III": 3}.get(m.group(1).replace("*", ""), (cur or 0) + 1)
            books[cur] = []
            continue
        if cur and not re.fullmatch(r"\*?INTRODUCTION\s+TO\s+THE\s+\w+\s+BOOK[.,]?\*?", p):
            books[cur].append(p)
    expect(sorted(books) == [1, 2, 3], f"Laws: books {sorted(books)}")
    laws_ch = {}
    for b, ps in books.items():
        ch = _ocr_chapters(ps, f"Laws {b}")
        expect(len(ch) > 15, f"Laws {b}: {len(ch)} chapters")
        laws_ch.update({f"{b}.{c}": v for c, v in ch.items()})
    expect(len(fate_ch) == 20, f"On Fate: {len(fate_ch)} chapters")
    save("classical/cicero_laws_fate.json", "trans. C. D. Yonge (1853)",
         {"Cicero: On the Laws": _verses(laws_ch), "Cicero: On Fate": _verses(fate_ch)})


def cicero_paradoxes() -> None:
    """Edmonds's translation (New York, 1860), from the Toronto copy (cicerosthreebook00ciceuoft) read against the
    1871 reprint (threebooksofoffi00cice); its notes, long quotations from Johnson, South and Bacon that fill half of
    most pages, taken out by their smaller type. Chapter = paradox, the address to Brutus chapter 0; verse = a
    paragraph, the paradox's thesis in italics at its head."""
    paras = _ocr_copies(["cicerosthreebook00ciceuoft", "cicerosthreeboo00cice", "threebooksofoffi00cice"],
                        r"ADDRESSED\s+TO\s+M\S*\s+\S+\.?\s*\n", r"\n\s*(?:THE\s*\n\s*)?VISION\s+OF\s+SCIPIO",
                        r"C\S{3,5}O.S\s+PA\S{5,7}S", djvu=True)
    paras = _fixes(paras, [(re.compile(r"middling, in yours next to nothing, and in mine sufficient — T speak .*?Lucius Paulus"),
                            "middling, in yours next to nothing, and in mine sufficient — I shall speak to the subject. Now "
                            "if facts are to be weighed and estimated by us, whether are we more to esteem — the money of "
                            "Pyrrhus which he sent to Fabricius, or the continency of Fabricius for refusing that money? — "
                            "the gold of the Samnites, or the answer of Manius Curius? — the inheritance of Lucius Paulus")])
    out, cur = {"0": []}, "0"
    for p in paras:
        m = re.fullmatch(r"PARADOX\s+([IVX]+)\.?", p)
        if m:
            cur = str(roman(m.group(1)))
            out[cur] = []
        elif cur != "0" and not out[cur] and p.upper() == p:
            out[cur].append(f"*{p[0] + p[1:].lower()}*")
        else:
            out[cur].append(p)
    expect(list(out) == ["0", "1", "2", "3", "4", "5", "6"] and all(len(v) > 1 for v in out.values()),
           f"Paradoxes: {[(k, len(v)) for k, v in out.items()]}")
    save("classical/cicero_paradoxes.json", "trans. Cyrus R. Edmonds (1860)", {"Cicero: Paradoxes": _verses(out)})


# ── Proclus, Commentary on the First Book of Euclid (Taylor) ─────────────────

def _heads(t: str, pat: str) -> list:
    """the centred headings matching pat, as (start, end, heading)"""
    return [(m.start(), m.end(), m.group(1).strip()) for m in re.finditer(r"(?m)^ {4,}(" + pat + r")\s*$", t)]


def _chaptered(t: str, heads: list, end: int, number=None, enunciate=False) -> dict:
    """{key: [paragraphs]} for the stretches between headings; a heading's italic title (Gutenberg's _title_ on its
    own line) kept in italics; with enunciate, the first paragraph (Euclid's words) in italics"""
    out = {}
    for n, (s, e, h) in enumerate(heads):
        block = t[e:heads[n + 1][0] if n + 1 < len(heads) else end]
        paras = _paras(block)
        if enunciate and paras:
            paras[0] = f"*{paras[0].replace('*', '')}*"
        out[number(h, n) if number else str(n + 1)] = paras
    return out


def proclus_euclid() -> None:
    """Thomas Taylor's translation (1788-89; Gutenberg 74253 and 79455) of Proclus' Commentary on the First Book of
    Euclid's Elements, as four books after Proclus' own parts:
      Prologue: Taylor's books I and II (Proclus' two prologues), book.chapter
      Definitions, Postulates and Axioms (1 the postulates, 2 the axioms), Propositions: by Euclid's number, the
      propositions numbered in order (Taylor misprints some: a second XXIV for XXI, XV for XXVI, LXVIII for XLVIII);
      Euclid's words in italics at the head of each; Book IV's opening lines at the head of proposition 27.
    And Taylor's own essays from the two volumes: the Dissertation on the Platonic Doctrine of Ideas (by section, his
    preface to the work as section 0) and the History of the Restoration of the Platonic Theology by the Latter
    Platonists (by section). His preface to the second volume in italics at the head of Postulates 1. His notes left out; Marinus' Life of
    Proclus and the Elements of Theology, also in the volumes, are in the library in other translations."""
    v1 = gutenberg(74253)
    v1 = v1[:v1.index("END OF THE FIRST VOLUME.")]
    v2 = gutenberg(79455)
    v2 = v2[:v2.index("ELEMENTS\n")] if "ELEMENTS\n" in v2 else v2
    rn = lambda h, n: str(roman(re.search(r"([IVXLC]+)\.", h).group(1)))     # noqa: E731

    # Taylor's Dissertation, with his preface
    pre = _heads(v1, r"PREFACE\.")[0]
    diss = _heads(v1, r"DISSERTATION")[0]
    life = _heads(v1, r"LIFE OF PROCLUS,")[0]
    secs = _heads(v1[:life[0]], r"SECTION [IVX]+\.(?:\[\d+\])?")
    expect(len(secs) == 4, f"Dissertation: {len(secs)} sections")
    dissertation = {"0": _paras(v1[pre[1]:diss[0]])}
    dissertation.update(_chaptered(v1, secs, life[0] - 200, rn))
    for k in dissertation:
        dissertation[k] = [p for p in dissertation[k] if not re.fullmatch(r"[A-Z]+|COMMENTARIES OF|OF PROCLUS\.?", p)]

    # the Prologue: Taylor's books I and II
    b1 = [h for h in _heads(v1, r"BOOK I\.") if h[0] > life[0]][0]
    b2 = _heads(v1, r"BOOK II\.")[0]
    defs = _heads(v1, r"DEFINITIONS\.")[0]
    prologue = {}
    for b, (a, z) in ((1, (b1[1], b2[0])), (2, (b2[1], defs[0]))):
        chs = [h for h in _heads(v1, r"CHAP\. [IVX]+\.") if a <= h[0] < z]
        prologue.update({f"{b}.{k}": v for k, v in _chaptered(v1, chs, z, rn).items()})
    expect(len(prologue) == 24, f"Prologue: {len(prologue)} chapters")

    # Definitions (Taylor's numbering, which passes over XIX)
    dh = [h for h in _heads(v1, r"DEFINITION [IVXL]+\.") if h[0] > defs[0]]
    definitions = _chaptered(v1, dh, len(v1), rn)
    for k, v in definitions.items():
        definitions[k] = [p for p in v if not re.fullmatch(r"[A-Z ]{3,}\.?", p)]   # (a centred line of the definition's capitals)
    expect(len(definitions) >= 34, f"Definitions: {len(definitions)}")

    # Postulates and Axioms: Book III, his preface to the second volume at its head
    vpre = _heads(v2, r"PREFACE\.")[0]
    b3 = _heads(v2, r"BOOK III\.")[0]
    ax = _heads(v2, r"AXIOMS\.")[0]
    props = _heads(v2, r"PROPOSITION [IVXL]+\.[^\n]*")
    endc = v2.index("END OF THE COMMENTARIES.")
    pa = {"1": [f"*{p.replace('*', '')}*" for p in _paras(v2[vpre[1]:v2.index("COMMENTARIES\n", vpre[1])])]
          + _paras(v2[b3[1]:ax[0]]),
          "2": _paras(v2[ax[1]:props[0][0]])}
    pa["2"] = [p for p in pa["2"] if not re.fullmatch(r"[IVX]+\.", p)]
    b4 = _heads(v2, r"BOOK IV\.")[0]
    propositions = _chaptered(v2, [h for h in props if h[0] < endc], endc, None, enunciate=True)
    for k, v in propositions.items():
        propositions[k] = [p for p in v if p != "BOOK IV."]
    first4 = next(k for k, (s, e, h) in zip(propositions, [h for h in props if h[0] < endc]) if s > b4[0])
    lead = _paras(v2[b4[1]:[h for h in props if h[0] > b4[0]][0][0]])
    prev = str(int(first4) - 1)
    propositions[prev] = propositions[prev][:len(propositions[prev]) - len(lead)] \
        if propositions[prev][-len(lead):] == lead else propositions[prev]
    propositions[first4] = lead + propositions[first4]
    expect(len(propositions) == 48, f"Propositions: {len(propositions)}")

    # the History of the Restoration of the Platonic Theology
    hist = _heads(v2, r"RESTORATION OF THE PLATONIC THEOLOGY\.")[0]
    hs = [h for h in _heads(v2, r"SECT(?:ION)?\.? [IVX]+\.") if h[0] > hist[0]]
    history = _chaptered(v2, hs, len(v2), rn)
    history["1"] = [p for p in history["1"] if not p.startswith("By the latter")]
    expect(len(history) == 3, f"History: {len(history)} sections")

    save("classical/proclus_euclid.json", "trans. Thomas Taylor (1788-89)",
         {"Proclus on Euclid: Prologue": _verses(prologue), "Proclus on Euclid: Definitions": _verses(definitions),
          "Proclus on Euclid: Postulates and Axioms": _verses(pa),
          "Proclus on Euclid: Propositions": _verses(propositions),
          "Taylor: Dissertation on the Platonic Doctrine of Ideas": _verses(dissertation),
          "Taylor: History of the Restoration of the Platonic Theology": _verses(history)},
         {"Taylor: Dissertation on the Platonic Doctrine of Ideas": "Thomas Taylor (1788)",
          "Taylor: History of the Restoration of the Platonic Theology": "Thomas Taylor (1789)"})


# ── Taylor, The Eleusinian and Bacchic Mysteries ─────────────────────────────

def taylor_mysteries() -> None:
    """Thomas Taylor's Dissertation on the Eleusinian and Bacchic Mysteries (1791), in the fourth edition (ed.
    Alexander Wilder, New York, 1891) as Wikisource has it typed, all 258 pages. Chapter: 0 Taylor's advertisement,
    1 and 2 his two sections, 3 his Hymn to Minerva, 4 the Appendix (Psellus on the Mysteries), 5 and 6 the Orphic
    verses and the Hymn of Cleanthes; verse = a paragraph, a verse quotation one verse. Wilder's introduction and
    glossary, the notes, the Greek of the hymn and the illustrations left out."""
    import json
    import urllib.request
    path = ROOT / "scripts" / ".cache" / "wikisource" / "mysteries_text.json"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(urllib.request.urlopen(urllib.request.Request(
            "https://en.wikisource.org/w/api.php?action=parse&page=A_Dissertation_on_the_Eleusinian_and_Bacchic_Mysteries"
            "&prop=text&format=json", headers={"User-Agent": "ScriptureBotCorpusBuilder/1.0"}), timeout=120).read())
    h = json.loads(path.read_text(encoding="utf-8"))["parse"]["text"]["*"]
    h = re.sub(r'<sup[^>]*class="plainlinks wst-ref"[^>]*>.*?</sup>|<link [^>]*/>', "", h, flags=re.S)
    h = re.sub(r'<div style="width:50%;[^"]*"><span [^>]*id="page&#95;\d+">Page \d+</span></div>', "\x00", h)
    h = re.sub(r"<i>\s*(.*?)(\s*)</i>", r"*\1*\2", h, flags=re.S)
    parts = re.split(r'<div class="mw-heading mw-heading\d"><h\d id="[^"]*">(.*?)</h\d>', h)
    want = {"ADVERTISEMENT TO THE AUTHOR’S EDITION.": "0", "❦ SECTION I. ❦": "1", "VIRGIL NOT A PLATONIST.": "1",
            "❦ SECTION II. ❦": "2", "TO MINERVA.": "3", "APPENDIX.": "4", "ORPHIC HYMNS.": "5", "HYMN OF CLEANTHES.": "6"}
    out = {}
    for k in range(1, len(parts), 2):
        head = html.unescape(re.sub(r"<[^>]+>", "", parts[k])).strip()
        if head not in want:
            continue
        ch = want[head]
        paras = out.setdefault(ch, [])
        if head == "VIRGIL NOT A PLATONIST.":
            paras.append("*Virgil not a Platonist.*")
        body = parts[k + 1]
        for m in re.finditer(r"(<blockquote.*?</blockquote>)|<p>(.*?)</p>|(\x00)", body, re.S):
            if m.group(3):
                if paras:
                    paras[-1] += "\x00"
                continue
            raw = m.group(1) or m.group(2)
            verse = bool(m.group(1)) or "<br" in raw
            txt = re.sub(r"<br\s*/?>", "\n", raw)
            txt = html.unescape(re.sub(r"<[^>]+>", "", txt))
            txt = "\n".join(re.sub(r"[ \t]+", " ", l).strip() for l in txt.split("\n")).strip()
            if not txt or txt.startswith("[Illustration"):
                continue
            if not verse:
                txt = txt.replace("\n", " ")
            txt = re.sub(r"^([A-Z])([A-Z]+)\b", lambda x: x.group(1) + x.group(2).lower(), txt)   # (the drop initial)
            if paras and paras[-1].endswith("\x00") and re.match(r"[a-z]", txt) and not verse:
                paras[-1] = paras[-1][:-1] + " " + txt          # (a paragraph carried over a page)
            elif paras and paras[-1].endswith("\x00") and verse and re.match(r"[a-z]", txt):
                paras[-1] = paras[-1][:-1] + "\n" + txt
            else:
                if paras:
                    paras[-1] = paras[-1].rstrip("\x00")
                paras.append(txt)
        if paras:
            paras[-1] = paras[-1].rstrip("\x00")
    def tidy(p):                     # (italics Wikisource opens in one paragraph and closes in another: dropped)
        p = p.replace("\x00", "")
        return p.replace("*", "") if p.count("*") % 2 else p
    out = {c: [tidy(p) for p in v] for c, v in sorted(out.items())}
    expect(list(out) == ["0", "1", "2", "3", "4", "5", "6"] and len(out["1"]) > 60,
           f"Mysteries: {[(c, len(v)) for c, v in out.items()]}")
    save("classical/taylor_mysteries.json", "Thomas Taylor (1791; ed. Wilder, 1891)",
         {"Taylor: The Eleusinian and Bacchic Mysteries": _verses(out)})


# ── Suetonius, Lives of Vergil and Terence; Tibullus ─────────────────────────

def suetonius_poets() -> None:
    """Suetonius' Lives of Vergil (the Life Donatus kept) and of Terence, in Rolfe's Loeb (1914), from LacusCurtius:
    chapter = the Loeb's section, one verse each ("Life of Vergil 23"). The other Lives of the Poets on the site
    (Horace, Tibullus, Persius, Lucan) carry no section numbers, and nothing cites them: left out."""
    from build_latin import lacus
    books = {}
    for name, page, n in (("Vergil", "Vergil", 46), ("Terence", "Terence", 5)):
        secs = {}
        for chapter in lacus([f"E/Roman/Texts/Suetonius/de_Poetis/{page}*.html"]).values():
            for s, text in chapter.items():
                secs[s] = (secs[s] + " " + text) if s in secs else text
        if set(secs) == {"1"} and n > 1:                      # (Terence: the marks are chapters)
            secs = {c: " ".join(v.values()) for c, v in lacus([f"E/Roman/Texts/Suetonius/de_Poetis/{page}*.html"]).items()}
        expect(list(secs) == [str(i) for i in range(1, n + 1)], f"Life of {name}: {list(secs)}")
        books[f"Suetonius: Life of {name}"] = {s: {"1": t} for s, t in secs.items()}
    save("classical/suetonius_poets.json", "trans. J. C. Rolfe (1914)", books)


def tibullus() -> None:
    """Tibullus' Elegies in Theodore C. Williams' verse translation (1905; Gutenberg 9610): chapter = book, verse =
    the elegy by its usual number, its title in italics first. Williams splits 1.5 in two (his V and VI: one
    elegy) and so numbers the rest of Book I one higher; Book III is Lygdamus and the other poems, Book IV only
    the thirteenth elegy. Left out: his preface and Ovid's lament for Tibullus at the end."""
    from build_latin import gutenberg as gutenberg_html
    t = gutenberg_html(9610)
    t = t[:t.find("OVID'S LAMENT")]
    parts = re.split(r"(?is)<h2[^>]*>(.*?)</h2>", t)
    ordinal = {w: i for i, w in enumerate(("FIRST", "SECOND", "THIRD", "FOURTH", "FIFTH", "SIXTH", "SEVENTH", "EIGHTH",
                                           "NINTH", "TENTH", "ELEVENTH", "TWELFTH", "THIRTEENTH"), 1)}
    out, book = {}, None
    for k in range(1, len(parts), 2):
        head = re.sub(r"\s+|<[^>]+>", " ", parts[k]).strip()
        m = re.match(r"BOOK ([IV]+)$", head)
        if m:
            book = str(roman(m.group(1)))
            continue
        m = re.match(r"ELEGY THE (\w+)$", head)
        if not m or not book:
            continue
        n = ordinal[m.group(1)]
        if book == "1" and n >= 6:
            n -= 1
        body = re.sub(r"(?is)<br\s*/?>|</p>|</div>|</h\d>", "\n", parts[k + 1])
        body = html.unescape(re.sub(r"<[^>]+>", "", body)).replace("\xa0", " ")
        lines = [re.sub(r"\s+", " ", l).strip() for l in body.split("\n")]
        lines = [l for l in lines if l]
        title, lines = lines[0], lines[1:]
        verses = out.setdefault(book, {})
        if str(n) in verses:                                 # (Williams' VI: the rest of 1.5)
            verses[str(n)] += "\n\n" + "\n".join(lines)
        else:
            title = re.sub(r"(?<=.)\b(Of|The|And|To|A|In|On|At|With|For|From)\b", lambda w: w.group(1).lower(),
                           re.sub(r"(^|[\s-])(\w)", lambda w: w.group(1) + w.group(2).upper(), title.lower()))
            verses[str(n)] = f"*{title}*\n" + "\n".join(lines)
    expect([len(out.get(b, {})) for b in "1234"] == [10, 6, 6, 1], f"Tibullus: {[(b, list(v)) for b, v in out.items()]}")
    save("classical/tibullus.json", "trans. Theodore C. Williams (1905)", {"Tibullus: Elegies": out})


# ── EEBO-TCP: early English translations, typed (Text Creation Partnership) ──────
# The Partnership's TEI files (github.com/textcreationpartnership, public domain since their release) are
# transcriptions, not OCR: the old spelling is kept as printed, only the long s made round. Left out: page breaks,
# note marks and notes (margin notes are read where a builder wants them), the transcribers' <desc>; an illegible
# letter or word (<gap>) is "…".

TEI = "{http://www.tei-c.org/ns/1.0}"


def _tcp(tcp_id: str):
    """The <text> element of a TCP file, its namespace taken off the tags."""
    import urllib.request
    import xml.etree.ElementTree as ET
    path = ROOT / "scripts" / ".cache" / "tcp" / f"{tcp_id}.xml"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(urllib.request.urlopen(urllib.request.Request(
            f"https://raw.githubusercontent.com/textcreationpartnership/{tcp_id}/master/{tcp_id}.xml",
            headers={"User-Agent": "ScriptureBotCorpusBuilder/1.0"}), timeout=120).read())
    root = ET.parse(path).getroot()
    for e in root.iter():
        if isinstance(e.tag, str) and e.tag.startswith(TEI):
            e.tag = e.tag[len(TEI):]
    return root.find(".//text")


def _tcp_text(e, margin: list = None) -> str:
    """An element's text, as above; margin notes appended to `margin` if given."""
    out = []

    def walk(x, skip_tail=False):
        tag = x.tag if isinstance(x.tag, str) else ""
        if tag == "note":
            if margin is not None and x.get("place") == "margin":
                margin.append(re.sub(r"\s+", " ", _tcp_text(x)).strip())
        elif tag == "g" and x.get("ref") == "char:EOLhyphen":
            out.append("\x03")                                  # (a word broken at a line's end: joined below)
        elif tag == "gap":
            out.append("…")
        elif tag == "hi" and x.get("rend") == "sup":
            pass
        elif tag in ("pb", "desc", "figure", "milestone", "head") and x is not e:
            pass
        else:
            if x.text:
                out.append(x.text)
            for c in x:
                walk(c)
        if x.tail and x is not e:
            out.append(x.tail)
    walk(e)
    s = "".join(out).replace("ſ", "s").replace("\u2223", "")
    s = re.sub(r"\x03\s*", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"(?:…\s*){2,}", "… ", s)
    return re.sub(r" ([,.;:!?])", r"\1", s)


def _tcp_caps(chapters: dict) -> dict:
    """The printed books' capitals at a paragraph's start ("THE Emperor", "COmmodus") as plain capitals."""
    fix = lambda s: re.sub(r"(^|\n)(\*?(?:\d+\.\s+)?)([A-Z])([A-Z]+)(?=[a-z\s,])", lambda m: m.group(1) + m.group(2) + m.group(3) + m.group(4).lower(), s)
    return {c: [fix(p) for p in v] for c, v in chapters.items()}


def _tcp_divs(e, kind: str) -> list:
    return [d for d in e.iter("div") if d.get("type") == kind]


def _tcp_head(d) -> str:
    h = d.find("head")
    return _tcp_text(h) if h is not None else ""


def _tcp_paras(d, skip=("div",)) -> list:
    """The <p>s (and <lg>/<l> verse, a line a line) directly in d, in order, not those in a nested div."""
    out = []
    for c in d:
        tag = c.tag if isinstance(c.tag, str) else ""
        if tag in skip:
            continue
        if tag in ("p", "argument", "q", "floatingText"):
            if tag in ("argument", "q", "floatingText") and c.find(".//p") is not None:
                out += _tcp_paras(c if tag != "floatingText" else c.find(".//body") or c)
            else:
                t = _tcp_text(c)
                if t:
                    out.append(f"*{t}*" if tag == "argument" else t)
        elif tag in ("lg", "l"):
            lines = [_tcp_text(l) for l in (c.iter("l") if tag == "lg" else [c])]
            if any(lines):
                out.append("\n".join(l for l in lines if l))
    return out


def manilius() -> None:
    """Manilius' Astronomica in Thomas Creech's verse (1697; EEBO-TCP A51767): chapter = book, verse = a passage
    as Creech's margin notes divide it ("The Invocation"), the note set before it in italics; each book's
    Argument is verse 1. Creech's notes after each book and his Account of Manilius left out."""
    t = _tcp("A51767")
    out = {}
    for n, book in enumerate(_tcp_divs(t, "book"), 1):
        verses, lines, head = [], [], None

        def flush():
            if lines:
                verses.append((f"*{head}*\n" if head else "") + "\n".join(lines))
        for c in book.iter():
            tag = c.tag if isinstance(c.tag, str) else ""
            if tag == "argument":
                verses.append("*Argument* " + _tcp_text(c))
            elif tag == "l":
                margin = []
                line = _tcp_text(c, margin)
                if margin:
                    flush()
                    lines, head = [], margin[0].rstrip(".")
                if line:
                    lines.append(line)
        flush()
        out[str(n)] = verses
    expect(len(out) == 5 and all(len(v) > 10 for v in out.values()), f"Manilius: {[(b, len(v)) for b, v in out.items()]}")
    save("classical/manilius.json", "trans. Thomas Creech (1697)", {"Manilius: Astronomica": _verses(_tcp_caps(out))})


def nemesius() -> None:
    """Nemesius of Emesa, On the Nature of Man, in George Wither's translation (1636; EEBO-TCP A08062): chapter =
    Nemesius' chapter (44, as the Greek numbers them), verse = a paragraph, Wither's sections run on; each
    chapter's argument first in italics. Wither's dedication and preface left out."""
    t = _tcp("A08062")
    out = {}
    for d in _tcp_divs(t, "chapter"):
        m = re.search(r"CAP\.\s*(\d+)", _tcp_head(d))
        expect(m is not None, f"Nemesius: {_tcp_head(d)!r}")
        paras = _tcp_paras(d)
        for s in _tcp_divs(d, "section"):
            paras += _tcp_paras(s)
        out[m.group(1)] = paras
    expect(list(out) == [str(i) for i in range(1, 45)], f"Nemesius: {list(out)}")
    save("patristics/nemesius.json", "trans. George Wither (1636)", {"Nemesius: On the Nature of Man": _verses(_tcp_caps(out))})


def mela() -> None:
    """Pomponius Mela's Chorography in Arthur Golding's translation (1585; EEBO-TCP A07401): book.chapter, as
    Golding numbers them in each book, verse = a paragraph, the chapter's title first in italics."""
    t = _tcp("A07401")
    out = {}
    for b, book in enumerate(_tcp_divs(t, "book"), 1):
        for c, d in enumerate(_tcp_divs(book, "chapter"), 1):
            heads = [re.sub(r"^❧\s*", "", _tcp_text(h)) for h in d.findall("head")]
            title = next((h for h in heads if not re.search(r"(?i)chapter\.?$", h)), "")
            paras = _tcp_paras(d)
            out[f"{b}.{c}"] = ([f"*{title}*\n" + paras[0]] + paras[1:]) if title and paras else paras
    expect(len(out) > 30, f"Mela: {list(out)}")
    save("classical/pomponius_mela.json", "trans. Arthur Golding (1585)", {"Pomponius Mela: Chorography": _verses(_tcp_caps(out))})


def herodian() -> None:
    """Herodian's History of the Empire after Marcus, in the 1698 translation 'by a Gentleman at Oxford' (EEBO-TCP
    A43430): chapter = book, verse = a paragraph, the speeches in their place; each book's epitome first, in
    italics. The translator's preface left out."""
    t = _tcp("A43430")
    out = {}
    for n, book in enumerate(_tcp_divs(t, "book"), 1):
        paras = []
        for d in book.iter("div"):
            kind = d.get("type")
            if kind == "epitome":
                paras += [f"*{p.strip('*')}*" for p in _tcp_paras(d)]
            elif kind == "body_of_book":
                for c in d:
                    if c.tag == "p":
                        paras.append(_tcp_text(c))
                    elif c.tag in ("q", "floatingText"):
                        name = next((_tcp_text(h) for h in c.iter("head")), "")
                        speech = [_tcp_text(p) for p in c.iter("p")]
                        if speech:
                            paras.append((f"*{name.title()}*\n" if name else "") + speech[0])
                            paras += speech[1:]
        out[str(n)] = [p for p in paras if p]
    expect(len(out) == 8 and all(len(v) > 10 for v in out.values()), f"Herodian: {[(b, len(v)) for b, v in out.items()]}")
    save("classical/herodian.json", "trans. 'a Gentleman at Oxford' (1698)", {"Herodian: History of the Empire": _verses(_tcp_caps(out))})


def vegetius() -> None:
    """Vegetius' Epitome of Military Science in John Sadler's translation (1572; EEBO-TCP A14315): book.chapter
    (28, 25, 26, 46, as the Latin numbers them), verse = a paragraph, the chapter's title first in italics; each
    book's prologue is chapter 0. The commendatory verses and Sadler's preface left out."""
    t = _tcp("A14315")
    out = {}
    for b, book in enumerate(_tcp_divs(t, "book"), 1):
        for d in _tcp_divs(book, "prologue"):
            out[f"{b}.0"] = _tcp_paras(d)
        for c, d in enumerate(_tcp_divs(book, "chapter"), 1):
            title = re.sub(r"^¶\s*", "", _tcp_head(d))
            title = re.sub(r"\s*\.?\s*(?:The\s+\w+\s*)?(?:Chap\w*\.?\s*[.\w]*\.?)?$", "", title, flags=re.I).strip()
            title = title.rstrip(".") + "." if title else title
            paras = _tcp_paras(d)
            out[f"{b}.{c}"] = ([f"*{title}*\n" + paras[0]] + paras[1:]) if paras else [f"*{title}*"]
    counts = [sum(1 for k in out if k.startswith(f"{b}.") and not k.endswith(".0")) for b in range(1, 5)]
    expect(counts == [28, 25, 26, 46], f"Vegetius: {counts}")
    save("classical/vegetius.json", "trans. John Sadler (1572)", {"Vegetius: Epitome of Military Science": _verses(_tcp_caps(out))})


def valerius() -> None:
    """Valerius Maximus' Memorable Deeds and Sayings in Samuel Speed's translation (1678; EEBO-TCP A64912):
    book.chapter as the Latin numbers them (8, 10, 8, 8, 10, 9, 8, 15, 15), verse = a paragraph (one story, about
    the Latin's sections but not numbered by them), the chapter's title first in italics; the prologue to Tiberius
    is 1.0. Left out: the dedication, the life of Valerius and the index."""
    t = _tcp("A64912")
    out = {}
    for b, book in enumerate(_tcp_divs(t, "book"), 1):
        for d in _tcp_divs(book, "prologue"):
            out[f"{b}.0"] = _tcp_paras(d)
        for c, d in enumerate(_tcp_divs(book, "chapter"), 1):
            title = re.sub(r"^CHAP\.?\s*[\dIVXLC]+\.?\s*", "", _tcp_head(d)).strip()
            title = title[:1].upper() + title[1:]
            paras = _tcp_paras(d)
            for s in _tcp_divs(d, "section"):                # (1.1 and 8.1 come in headed parts)
                sp = _tcp_paras(s)
                if sp:
                    paras += [f"*{_tcp_head(s)}*\n" + sp[0] if _tcp_head(s) else sp[0]] + sp[1:]
            out[f"{b}.{c}"] = ([f"*{title}*\n" + paras[0]] + paras[1:]) if paras else [f"*{title}*"]
    counts = [sum(1 for k in out if k.startswith(f"{b}.") and not k.endswith(".0")) for b in range(1, 10)]
    expect(counts == [8, 10, 8, 8, 10, 9, 8, 15, 15], f"Valerius: {counts}")
    save("classical/valerius_maximus.json", "trans. Samuel Speed (1678)",
         {"Valerius Maximus: Memorable Deeds and Sayings": _verses(_tcp_caps(out))})


def simplicius_epictetus() -> None:
    """Simplicius' Commentary on Epictetus' Enchiridion in George Stanhope's translation (1694; EEBO-TCP A38504):
    chapter = the Enchiridion's chapter as Stanhope numbers it (Simplicius' division, I-LXXIX; Stanhope's
    misnumbering kept: XVI and XVII are one chapter, 16; two chapters headed XXXIV are one here, there is no LXIII, and the unheaded one between
    XLVII and XLIX is XLVIII), verse = a paragraph: Epictetus' words first, then "Comment." and Simplicius'
    commentary. Left out: Stanhope's dedication, preface and index."""
    t = _tcp("A38504")
    out, last = {}, 0
    for d in _tcp_divs(t, "chapter"):
        m = re.search(r"CHAP\.?\s*([IVXLC]+)", _tcp_head(d))
        n = roman(m.group(1)) if m else (last + 1 if _tcp_head(d).strip() == "" and last else 1)
        last = n
        verses = out.setdefault(str(n), [])
        verses += _tcp_paras(d)
        for c in _tcp_divs(d, "commentary"):
            cp = _tcp_paras(c)
            if cp:
                verses += ["*Comment.*\n" + cp[0]] + cp[1:]
    expect(len(out) == 77 and "48" in out and "63" not in out, f"Simplicius: {list(out)}")
    save("classical/simplicius_epictetus.json", "trans. George Stanhope (1694)",
         {"Simplicius on Epictetus": _verses(_tcp_caps(out))})


def syrian_goddess() -> None:
    """Lucian's On the Syrian Goddess (De Dea Syria) in Herbert A. Strong's translation (1913), from the archive.org
    scan's OCR (syriangoddessbei00luciuoft) by its type sizes (_djvu_body): chapter 1, verse = Lucian's section
    1-60. Left out: John Garstang's introduction, notes, figures and appendix. What the type sizes miss is taken
    out by hand below: pieces of his notes carried over a page, the page numbers, and the OCR's misreadings."""
    t = _djvu_body("syriangoddessbei00luciuoft", r"Syrian\s+Goddess|Translation\s+and\s+Notes")
    a = t.index("There is in Syria")
    t = re.sub(r"\s+", " ", _unbreak(t[a:t.index("APPENDIX", a)]))
    for leak in ("the comprehensive review of the question by Farnell, Greece and Babylon, p. 269 ff, and the valuable resume ",
                 "Attis, and Osiris, Ch. i. The legend of the wild boar does ",
                 "short distance only northwards from Beyrout. All visitors are impressed by the grandeur and beauty of its valley, ",
                 "^ C/. Maundrell, Journey from Aleppo to the Euphrates ",
                 "2^ Cf. Diod.,iv. (i.). On the cult of Dionysus, cf. Farnell, Cults, v. His legends, rites and mysteries largely ",
                 "8T Cf. § 15 and, especially, § 51 below. ",
                 "remain : those described by our earliest travellers seem to be of Byzantine type. [See Appendix, pp. 91, 93, 96.] ",
                 "Many cones of the goddess in Syria and Asia Minor, such as are found at Mallus, Perga, Byblus, etc., cf. Fig. 6, p. 45. ",
                 "now at Vienna, reproduced in Fig. 7. On the identification ",
                 "(See Introduction, p. 15 ; also Frontispiece and Figs. 5, 7.) ", "The Syrian Goddess ",
                 "and p. 269) ; and {b) in the gigantic carving near Yamoola ",
                 "Smith, 0^. c^7., p. 335.) In the last words of the paragraph ",
                 "^^ Cf. § 15, above, n. 7. On the general aspect of this custom, see, especially, Frazer, op. cit., Appendix iv. p. 428. ",
                 "Adonis as a swine-god by Farnell, Cults, p. 645. For the swine in connection with the Cult of Set in Egypt, cf. "
                 "Newberry, in Klio, xii. (1912), p. 397 ff. ",
                 "(L. H., p. 128), but not elsewhere on Hittite monuments, ",
                 "as 50 ", "father 59 ", "of 60 ", "of 6i ", "with 62 ", "63 ", "even 64 ", "68 ", "deity.43 ", "robed.47 "):
        expect(leak in t, f"Syrian Goddess: {leak!r} not found")
        keep = re.match(r"(as|father|of|with|even|deity\.|robed\.)(?= |\d)", leak)
        t = t.replace(leak, keep.group(1) + " " if keep else "", 1)
    t = re.sub(r"(?<=[a-z.,;:!?])\d{1,2}\^", "", t)
    t = re.sub(r"\s?['\"*\-]*\^[\^'\"*\-<\d]*", "", t)
    t = re.sub(r"(?<=[a-z])(?:\.i|,28|\.''+|\.'(?= \w)|'''|\*')(?=\s)", lambda m: m.group(0)[0], t)
    t = re.sub(r"(?<=[a-z]) [1i](?= [:;,.])|(?<=[a-z]) •(?= )|(?<=,) ■(?= )", "", t)
    t = re.sub(r"(?<=[a-z])H(?=[a-z])|\bH(?=[kb][a-z])", "li", t)
    t = re.sub(r"(?<=[a-z])U(?=[a-z])", "ll", t)
    for a_, b_ in (("v/", "w"), ("Avithstand", "withstand"), ('co"ws', "cows"), ("The Gain,", "The Galli,"),
                   ('born"*', "born"), ("fromhe", "from the"), ("which 1 have", "which I have"), ("rites ' of", "rites of"),
                   ("the -legend", "the legend"), ("ahve", "alive"), ("Byblos,i", "Byblos,"), ("red : i and", "red : and"),
                   ("assembhes", "assemblies"), ("barbarians* tales", "barbarians' tales"), ("tail.-*'", "tail."),
                   ("PhcEnicians", "Phoenicians"), ("king,'", "king,"), ("of a man. 2 It", "of a man. It"),
                   ("becam.e", "became"), ("itXk", "it"), ("efifigies", "effigies"), ("knovvn", "known"),
                   ("liianner", "manner"), ("lake ''-' in", "lake in"), ("under f in", "under; in"), ('divine" and', "divine and"),
                   ("lo. Of all", "10. Of all"), ("1 6. I approve", "16. I approve"), ("1 8. The doctor", "18. The doctor"),
                   ("he, temple", "the temple")):
        t = t.replace(a_, b_)
    t = re.sub(r" ([;:?!])", r"\1", t)
    t = re.sub(r"\s+", " ", t)
    parts = re.split(r"(?:^|\s)(\d{1,2})\. (?=[A-Z])", "1. " + t)
    out = {}
    for k in range(1, len(parts), 2):
        n = int(parts[k])
        if n == len(out) + 1:
            out[str(n)] = parts[k + 1].strip()
        else:
            out[str(len(out))] += f" {parts[k]}. {parts[k + 1].strip()}"
    expect(list(out) == [str(i) for i in range(1, 61)], f"Syrian Goddess: {list(out)}")
    save("classical/lucian_syrian_goddess.json", "trans. Herbert A. Strong (1913)", {"On the Syrian Goddess": {"1": out}})


def _synesius_hymns(ident: str) -> dict:
    """the ten hymns' lines in one scan of Stevenson's book: hymn I after the title, II-X at their numerals (IX,
    whose numeral the OCR loses, after its running head); running heads, the Greek opening words, the place and
    date he signs some with, and the drop capitals' debris left out"""
    from build_cited import _ia
    t = _ia(ident)
    a = re.search(r"A\.D\.\s+410\.", t[15000:]).end() + 15000
    b = re.search(r"(?i)\(Occasional|k\s*i\s*r\s*k\s*s\s*i\s*d\s*e,?\s+Oct\.\s+13|SUGGESTED\s+BY", t[a:]).start() + a
    t = t[a:b]
    t = re.sub(r"\n\s*\d{1,2}\s+Ninth\s+Hymn\s*\n", "\nIX.\n", t)
    parts = re.split(r"(?m)^\s*([IVX]{1,4})\.\s*$", "I.\n" + t)
    out = {}
    for k in range(1, len(parts), 2):
        lines = []
        for ln in parts[k + 1].split("\n"):
            ln = re.sub(r"[^\S\n]+", " ", ln).strip()
            if not ln or re.fullmatch(r"(?:\d{1,3}\s+)?(?:First|Second|Third|Fourth|Fifth|Sixth|Seventh|Eighth|Ninth|Tenth)"
                                      r"\s+\S+(?:\s+of\s+\S+)?\.?|of\s+Sy\S*\.?\s+\S+|\S{0,3}|[A-Z][a-z]{0,3}\.?\s*\d.*\d{4}\.?|"
                                      r"(?i:k\s*i\s*r\s*k\s*s\s*i\s*d\s*e\b.*)", ln):
                continue
            letters = re.findall(r"[A-Za-z]", ln)
            if len(lines) == 0 and (not re.search(r"\b(?:the|and|of|to|my|us|O|I|is)\b", ln) or
                                    sum(c in "^/()[]\\{}|~" for c in ln) > 1):     # (the Greek opening words)
                continue
            if not letters:
                continue
            lines.append(ln)
        out[str(roman(parts[k]))] = lines
    return out


def synesius_hymns() -> None:
    """Synesius' ten Hymns in Alan Stevenson's English verse (The Ten Hymns of Synesius, 1865), from the archive.org
    scans' OCR: chapter 1, verse = the hymn by its usual number. The Toronto scan (tenhymnsofsynesi00stevuoft) is
    read, its misreadings voted on against the second scan of the same printing (tenhymnsofsynesi00stev), and what
    neither reads (drop capitals, a few words) set right by hand below. Left out: his preface, the Greek opening
    words, his "Occasional Pieces" and the appendix."""
    from build_cited import _english_vocab, _ocr_vote
    vocab = _english_vocab()
    base, other = _synesius_hymns("tenhymnsofsynesi00stevuoft"), _synesius_hymns("tenhymnsofsynesi00stev")
    out = {}
    for n, lines in base.items():
        words = " ".join(other.get(n, [])).split()
        fixed = []
        for ln in lines:
            fixed.append(" ".join(_ocr_vote(ln.split(), [words], vocab)))
        text = "\n".join(fixed)
        text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)
        text = re.sub(r"(?m)\n(?=[a-z][^\n]{0,12}[!?.,;:]?$)", " ", text)          # (a line's last word set on the next)
        out[n] = re.sub(r" ([;:!?])", r"\1", text)
    for n, a_, b_ in _SYNESIUS_FIXES:
        expect(a_ in out[n], f"Synesius {n}: {a_!r} not found")
        out[n] = out[n].replace(a_, b_)
    text = "\x00".join(out.values())
    text = re.sub(r" ([;:!?])", r"\1", text)
    text = re.sub(r"(\w) '?(s|ll|ve|It|lt|11)\b", lambda m: m.group(1) + "'" + {"It": "lt", "11": "ll"}.get(m.group(2), m.group(2)), text)
    text = re.sub(r"\bI Ve\b", "I've", text)
    out = dict(zip(out, text.split("\x00")))
    expect(list(out) == [str(i) for i in range(1, 11)], f"Synesius: {list(out)}")
    save("classical/synesius_hymns.json", "trans. Alan Stevenson (1865)", {"Hymns of Synesius": {"1": out}})


_SYNESIUS_FIXES = [
    ("1", ", sweet-voiced lyre", "Come, sweet-voiced lyre"), ("1", "honour 1 Is", "honour? Is"), ("1", "compare1?", "compare?"),
    ("1", "P^nthroned", "Enthroned"),
    ("1", "0! blest", "O! blest"), ("1", "1 )o thou", "Do thou"), ("1", "Tis hard", "'Tis hard"),
    ("2", "A FTER", "After"), ("2", "ray soul", "my soul"), ("2", "ways- —", "ways —"),
    ("3", "ME, my soul", "Come, my soul"), ("3", "()! may I go", "O! may I go"), ("3", "O heaven, () earth", "O heaven, O earth"),
    ("3", "Tis there", "'Tis there"), ("3", "in Thee 1", "in Thee?"), ("3", "darken' d", "darken'd"),
    ("3", "i o Third Hymn\n", ""), ("3", "of Synesius. 1 1\n", ""), ("3", "Third from First.1", "Third from First.'"),
    ("3", "pour'd m)", "pour'd in)"), ("3", "unknown •", "unknown."), ("3", "1 2 Third Hymn\n", ""),
    ("3", "dead,Thee", "dead, Thee"), ("3", "undented", "undefiled"), ("3", "of Synesius. 1 3\n", ""),
    ("3", "1 4 Third Hymn\n", ""), ("3", "pious .souls Fie", "pious souls He"), ("3", "of Synesius. 1 5\n", ""),
    ("3", "The- memory", "The memory"), ("3", "1 6 Third Hymn\n", ""), ("3", "C) Father!", "O Father!"),
    ("3", "of Synesius. \\ 7\n", ""), ("3", "dwell '\n", "dwell\n"), ("3", "Spring^ upwards", "Spring upwards"),
    ("3", 'Over "this', "Over this"), ("3", "share,-", "share,"), ("3", "1 8 TJiird Hymn\n", ""),
    ("4", "T^HEE", "Thee"), ("4", "2O Fourth Hymn\n", ""), ("4", "of Synesius. 2 1\n", ""), ("4", "still' the", "still the"),
    ("4", "whole.;", "whole;"), ("4", "of Synesius. 2 3\n", ""),
    ("5", "T ET us", "Let us"), ("5", "im quenched", "unquenched"), ("5", "heat .", "heat"),
    ("6", "OM out", "From out"), ("6", "engender' d", "engender'd"), ("6", "beauteous,. wondrous", "beauteous, wondrous"),
    ("6", "Thy- praise .;", "Thy praise;"), ("6", "2 8 Seven tJi Hym n\n", ""),
    ("7", "T ESUS of Solyma! God's Son!\nJ Son", "Jesus of Solyma! God's Son!\nSon"), ("7", "tooj", "too;"),
    ("7", "Thou earnest", "Thou camest"), ("7", "born V", "born?"), ("7", "\n3o Eighth Hymn", ""),
    ("8", "13 LEST", "Blest"), ("8", "of Syncsius. 3 1\n", ""),
    ("9", "'\"FHEE", "Thee"), ("9", "earth- sprung", "earth-sprung"), ("9", "imprison'cl", "imprison'd"),
    ("9", "chill' d", "chill'd"), ("9", "sine:-;", "sing;"), ("9", "mellow' d", "mellow'd"), ("9", "All-fill' d", "All-fill'd"),
    ("9", "sv/eep", "sweep"),
    ("10", "/CHRIST!", "Christ!"), ("10", "adore •", "adore;"),
]

def _ia_file(ident: str, name: str) -> Path:
    """an archive.org item's file by its own name (when it isn't {ident}_djvu.*), cached"""
    import urllib.parse
    import urllib.request
    path = ROOT / "scripts" / ".cache" / "ia" / f"{ident}__{re.sub(r'[^A-Za-z0-9._-]', '_', name)}"
    if not path.exists():
        path.write_bytes(urllib.request.urlopen(urllib.request.Request(
            f"https://archive.org/download/{ident}/{urllib.parse.quote(name)}",
            headers={"User-Agent": "ScriptureBotCorpusBuilder/1.0"}), timeout=600).read())
    return path


def _loeb_marks(p: str) -> str:
    """a Loeb English paragraph's note marks (superscript letters and figures the OCR reads as ^ * ? / ” 4 e...) out"""
    p = re.sub(r"(?<=\w)[*^]+|(?<=[.,;:])[*^]+|(?<=\s)[*^/]+(?=\s)", "", p)
    p = re.sub(r"(?<=[a-z,])\?(?= [a-z])", "", p)
    p = re.sub(r"(?<=[a-z,;]) (?:[1-9]|[bcdefg]|[*^?/])(?= [a-z])", "", p)
    p = re.sub(r"/(?=[;,.:])", "", p)
    out, opened = [], 0
    for ch in p:                                       # (a closing quote with no opening one: a note mark)
        if ch in "“‘":
            opened += 1
        elif ch in "”’" and ch == "”":
            if opened == 0:
                continue
            opened -= 1
        out.append(ch)
    p = re.sub(r"\s+", " ", "".join(out)).strip()
    p = re.sub(r"([\u201c\u2018]) +", r"\1", re.sub(r" +([,;:.!?])", r"\1", p))
    return re.sub(r"\u201c([^\u201c\u201d]*?)\u201c(?=\s|$)", "\u201c\\1\u201d", p)


# Book III's first English page (3.1.1-5) is missing from the scan; it is read here from the other copy of the 1946
# printing (in.ernet.dli.2015.532642), its misreadings (Oleander, alFairs, clear‘d, w'aters) put right.
_CURTIUS_3_1 = {
    1: ["Meanwhile Alexander, after sending Cleander with money to hire soldiers from the Peloponnesus and setting in "
        "order the affairs of Lycia and Pamphylia, moved his army to the city of Celaenae."],
    2: ["Through the middle of the city at that time flowed the Marsyas, a river famed in the storied songs of the Greeks."],
    3: ["Its source, gushing forth from the summit of a mountain, falls with a great noise of its waters upon a rock "
        "below; from there, divided into several branches, it irrigates the adjacent plains, clear and carrying only "
        "its own waters."],
    4: ["Therefore its colour, like that of a calm sea, has given opportunity for a fancy of the poets; for it is said "
        "that nymphs, kept there by love of the river, dwell upon that rock."],
}


# Rolfe's notes where the type sizes don't tell them from the text (a note's lines set as large as the text, or run
# over the page): each read against the other copy of the printing (in.ernet.dli.2015.532642) and taken out
_CURTIUS_NOTES = [
    " members of his court and others upon whom that distinction was conferred (for an example, see Amm. xviii. 5. 6). "
    "In eneral, see B. Brisson, De Regio Persarum Principatu, ndex, 3. v.",
    "in some other particulars. It is told also by Plut. De Fort.",
    " for the opposite, propinqua cognatione, v. 3. 12; Nepos, Praef. 1.",
    " weakened by Curtius\u2019 longer version, is given by Diod. xvii.",
    " According to Arrian (ii. 19. 1-2), who gives a fuller",
    " This is vague; Arr. iii. 9. 7 says: 5 came) from the cities, evidently scat by those whom they had verned.",
    " \u00e8 This is a somewhat puzzling sentence. The older editions (Merula, Aldus, Modius) gave a different reading, "
    "which is rejected by the modern editors, and is not even mentioned by Hedicke. This older reading gives an "
    "intelligible text, but naturally a different interpretation. It",
    " of heights and valleys, as the term \u00abAiga\u00a3 (scalae) (Diod.",
    " which is one of the chief sources of later biographers. So also Diodorus (xvii. 80) and Plutarch (lez. "
    "xlviii.-xlix.). But Justin (xii. 5) condemns the king. Curtius' opinion is left uncertain by the text here given "
    "(et iam), but is definitely adverse to Philotas in that favoured by Vogel (tam neque),",
    ". Arr. iii. 80. 3-5.",
]


_JOIN_WORDS = {"of", "the", "their", "that", "you", "your", "a", "no", "so", "as", "well", "to", "in", "his", "he",
               "these", "this", "own", "were", "which", "with", "was", "and", "for", "at", "on", "by", "is", "it",
               "not", "but", "had", "have", "go", "left", "out", "name", "places", "voice", "days", "later"}


def _curtius_vote(res: dict) -> None:
    """Rolfe's English read against the other scans of the 1946 printing (the Digital Library of India's copies of
    both volumes): a word English doesn't know is replaced by the other scan's reading at that place where English
    knows that; then a word broken over a page is joined, and two words the OCR ran together are parted."""
    from build_cited import _english_vocab, _ocr_vote
    vocab = _english_vocab()
    norm = lambda w: re.sub(r"[^a-z]", "", w.lower())
    other = []
    for ident, name in (("in.ernet.dli.2015.532642", "2015.532642.quintus-curtius_djvu.txt"),
                        ("in.ernet.dli.2015.57804", "2015.57804.Quintus-Curtius-History-Of-Alexender-Vol-2_djvu.txt")):
        t = _ia_file(ident, name).read_text(encoding="utf-8", errors="replace")
        other += re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", t).split()
    no = [norm(w) for w in other]
    index = {}
    for j in range(len(no) - 2):
        index.setdefault((no[j], no[j + 1], no[j + 2]), []).append(j)
    for key in res:
        for n, s in res[key].items():
            toks = s.split()
            nt = [norm(w) for w in toks]
            at = None
            for i in range(min(12, len(nt) - 2)):
                hits = index.get((nt[i], nt[i + 1], nt[i + 2]), [])
                if len(hits) == 1 and all(nt[i:i + 3]):
                    at = hits[0] - i
                    break
            if at is not None:
                toks = _ocr_vote(toks, [other[max(0, at - 5):at + int(len(toks) * 1.4) + 40]], vocab)
            res[key][n] = " ".join(toks)
    keys = sorted(res, key=lambda k: tuple(map(int, k.split("."))))
    flat = [(k, n) for k in keys for n in sorted(res[k], key=int)]
    for (k, n), (k2, n2) in zip(flat, flat[1:]):           # (a word broken over a page, its halves in two sections)
        m = re.search(r"(\w+)-$", res[k][n])
        m2 = re.match(r"([a-z]+)(\S*)\s*", res[k2][n2])
        if m and m2:
            res[k][n] = res[k][n][:m.start()] + m.group(1) + m2.group(1) + m2.group(2)
            res[k2][n2] = res[k2][n2][m2.end():]

    def part(w):
        core = re.match(r"([\u2018\u201c\"(]*)([A-Za-z]+)([^A-Za-z]*)$", w)
        if not core or core.group(2).lower() in vocab or len(core.group(2)) < 5:
            return w
        c = core.group(2)
        for i in range(len(c) - 2, 0, -1):
            a_, b_ = c[:i].lower(), c[i:].lower()
            if (a_ in _JOIN_WORDS and (b_ in vocab or part(c[i:]) != c[i:])) or (b_ in _JOIN_WORDS and a_ in vocab and len(a_) > 2):
                rest = part(c[i:]) if b_ not in vocab else c[i:]
                return core.group(1) + c[:i] + " " + rest + core.group(3)
        return w
    def hyph(m):
        a_, b_ = m.group(1), m.group(2)
        whole = (a_ + b_).lower()
        return a_ + b_ if whole in vocab or not (a_.lower() in vocab and b_.lower() in vocab) else a_ + "-" + b_
    for k in keys:
        for n in res[k]:
            s = re.sub(r"([A-Za-z]+)\u00ad([A-Za-z]+)", hyph, res[k][n]).replace("\u00ad", "")
            res[k][n] = " ".join(part(w) for w in s.split())
    for a_, b_ in _CURTIUS_FIXES:
        hits = [(k, n) for k in keys for n, s in res[k].items() if a_ in s]
        expect(len(hits) == 1, f"Curtius: fix {a_[:40]!r} found {len(hits)} times")
        k, n = hits[0]
        res[k][n] = res[k][n].replace(a_, b_)
    for k in keys:
        for n, s in res[k].items():
            s = re.sub(r"and eo \u00aba - e- ?Onua (?:BRR )?252a\. w-?ordered", "and ordered", s)
            s = re.sub(r"\bthc\b", "the", re.sub(r"\bmith\b", "with", re.sub(r"\btn\b", "in", s)))
            s = re.sub(r"\s*[\^*/\u00a2\]]+(?=[;,.:\s]|$)|(?<=\s)[\^*;~&\u00a2\u201e]+(?=\s)|\u201e", "", s)   # (note marks)
            s = re.sub(r"\s(?:LIB|LIS|GAN|MIC|CCN|AAP|AMC|DEE|BRR|VOL)\b", "", s)                    # (the stamp)
            s = re.sub(r"(?<=\S)\u201c(?=[a-z])", " ", s)          # (a note mark read as an opening quote)
            s = re.sub(r" \u201c(?=[a-z])(?![^\u201c\u201d\"]*[\u201d\"])", " ", s)   # (the same, with no quote closing it)
            s = re.sub(r"\s*\u2019\u2019|\s*''(?=[\s,.;:!?]|$)", "\u201d", s).replace("*\u2014", "\u2014").replace(" =e ", " ").replace("by $8,000 infantry", "by 38,000 infantry")
            res[k][n] = re.sub(r"\s+([,;:.!?])", r"\1", re.sub(r"\s=e$", "", s)).strip()
    s = res["8.9"]["28"]
    if s.endswith(" bur") and res["8.9"]["29"].startswith("dened "):   # (burdened, broken over the section number)
        res["8.9"]["28"], res["8.9"]["29"] = s + "dened", res["8.9"]["29"][6:]


# What the vote can't mend (the library's stamp and scraps of the notes run into the text, words the OCR broke or
# lost), each read against the other copy of the printing
_CURTIUS_FIXES = [
    ("king'ssister", "king's sister"), ("of ighborn women", "of high-born women"),
    ("bringing PE rm en. n m him the gift", "bringing him the gift"),
    (" adherents of the Macedonian cause, or perhaps it is an Ty\" wv-vyv wished", " wished"),
    ("fear of gc ro death", "fear of death"), ("thirty Cartha- M ginian envoys", "thirty Carthaginian envoys"),
    ("The appearance of V9 959 fe the monster", "The appearance of the monster"),
    ("thought that earnan ne Neptune", "thought that Neptune"), ("one. iY UE As it happened", "one. As it happened"),
    ("had or dered", "had ordered"), ("like whole someness", "like wholesomeness"),
    ("scattered uts?;", "scattered huts;"), ("Embracing \u00f4 oa ood hood S all the ground", "Embracing all the ground"),
    ("had been ilty of", "had been guilty of"), ("Darius sent ten sie i the leading men", "Darius sent ten envoys, the leading men"),
    ("terrify them by oe and", "terrify them by shouting and"),
    ("over which he beest quattuor palis confizum propugnaculum, i lieved", "over which he believed"),
    ("Lydians and sol is orientis; Paneg. Theodosii xxiii. 1 in ipsum sol is cubile festinans. brought", "Lydians and brought"),
    ("Mace onians", "Macedonians"),
    ("they saw the in the (business) day-time, see Class. Phil. viii. pp. 18 ff.; king", "they saw the king"),
    ("the burning. building.", "the burning building."), ("evil desi of Bessus", "evil designs of Bessus"),
    ("your E guarde We have abandoned Greece, no Bactra belongs to us",
     "your body-guards. We have abandoned Greece, Bactra is nothing to us"),
    ("having ordered the called dunn; Hesych. 1, p. 997; Pollux, Onomast. i. 10 describes them more fully, and says "
     "that they were an invention of Alexander ('AAe\u00a3d\u00bb8pov r\u00f2 evpnya). phalanx", "having ordered the phalanx"),
    ("They adjective is often omitted where it is evident from. the context which rie sates is meant. ran", "They ran"),
    ("\u2018ihere were consumed", "There were consumed"), ("honev", "honey"), ("the knec.", "the knee."),
    ("On learni.- of", "On learning of"), ("averting his from", "averting his face from"), ("swooned and ied.", "swooned and died."),
    ("througb", "through"), ("himself A ee be put", "himself should be put"), ("doubt ful", "doubtful"),
    ("distributiug", "distributing"), ("by the pe of friendship", "by the guise of friendship"), ("see ow much", "see how much"),
    ("whose wives and Arg cns as a pledge of loyalty held as hostages wi king,. given him",
     "whose wives and children were meanwhile as a pledge of loyalty held as hostages with the king, were given him"),
    ("l'arther on", "Farther on"), ("taken prisener", "taken prisoner"), ("call the vig dni ru This", "call the Polytimetus. This"),
    ("vou will owe", "you will owe"), ("from you tous.", "from you to us."), ("conten- \u2014 A ts tion.", "contention."),
    ("known onl to", "known only to"), ("a life you al have", "a life you all have"), ("wedlock. Ur iilorliani", "wedlock."),
    ("by expression \u017fviiCriia ni of their faces, a which", "by expression of their faces, which"),
    ("worst of poems Edi iI Ur ivi next", "worst of poems next"),
    ("as if UmiVrnoiii Ur ivdioriaAn LiDiVAMIEO he alone", "as if he alone"),
    ("had UiivERO1iY Ur hun in LisnAnito been held", "had been held"),
    ("Hermo- UrivEnoIi i Ur miuniuny la\u00fcs", "Hermola\u00fcs"), ("could Afi Ur miuniunn Loni not hope", "could not hope"),
    ("conspirators, @eeawetes ft or because", "conspirators, or because"), ("the iiluInniY king", "the king"),
    ("with per- 3537275181 iod miad A 3333 ers fumes", "with perfumes"), ("reckon their eo aw o \u00e8f 06 66 ane duration", "reckon their duration"),
    ("saying! vdo w \u00e0 bh wee ee that", "saying that"), ("degener- 1] ated", "degenerated"), ("beso,", "be so,"),
    ("to!ift", "to lift"), ("his der eent from", "his descent from"), ("Athentans, knoning", "Athenians, knowing"),
    ("the forces and the which", "the forces and the money which"), ("deservedlv", "deservedly"), ("con tinued", "continued"),
    ("That naticn", "That nation"), ("stil remained", "still remained"), ("said e,", "said he,"),
    ("which ~our friends", "which your friends"), ("said: ''*O Gods", "said: \u201cO Gods"), ("the Dahae, a4 of", "the Dahae, of"),
    ("lancers *\"\u2014they", "lancers\u2014they"), ("following terms &:", "following terms:"),
    ("had made the \u2014. o o n o-, VII. vi. 12-15 humblest", "had made the humblest"),
    ("your relatives 999999 v\u00bb*.,5-9 se You", "your relatives! You"),
    ("the structure. F 29b Ws", "the structure."),
    ("fire offered 8a convenient", "fire offered a convenient"),
]


def _roman_str(n: int) -> str:
    out = ""
    for v, s in ((40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")):
        while n >= v:
            out, n = out + s, n - v
    return out


def _dbg(s):
    import os
    if os.environ.get("CURDBG"):
        print(s)


def curtius() -> None:
    """Quintus Curtius' History of Alexander in J. C. Rolfe's Loeb translation (1946; Rolfe died in 1943), from the
    archive.org OCR of a two-in-one copy: chapter = book.chapter, verse = Rolfe's section, as the Latin numbers them
    (books 3-10; 1 and 2 are lost). Read from the _djvu.xml: the English (right-hand) pages by their running head
    ("HISTORY OF ALEXANDER, IV. iv. 7-11", which also gives the book and chapter each page opens in), the body
    type only (the notes, set smaller, left out), the section numbers from the margin. Left out: the Latin, the
    introduction, the notes and the index."""
    import html as _html
    import statistics
    path = _ia_file("quintus-curtius-rufus-history-of-alexander-loeb-two-in-one-volume-rolfe",
                    "Quintus Curtius Rufus, History of Alexander, Loeb TWO-IN-ONE VOLUME (Rolfe)_djvu.xml")
    word = re.compile(r'coords="(\d+),(\d+),(\d+),(\d+)[^"]*"[^>]*>([^<]*)</WORD>')
    fix_r = str.maketrans({"l": "i", "1": "i", "|": "i", "!": "i", "y": "v"})
    out, book, chap, sec, synced, floor, prev = {}, None, None, None, None, None, None
    for pg in re.split(r"<OBJECT ", path.read_text(encoding="utf-8", errors="replace"))[1:]:
        lines = []
        for line in re.findall(r"<LINE\b[^>]*>(.*?)</LINE>", pg, re.S):
            ws = word.findall(line)
            if ws:
                hs = sorted(int(w[1]) - int(w[3]) for w in ws)
                lines.append((int(ws[0][1]), hs[len(hs) // 2], int(ws[0][0]), [_html.unescape(w[4]) for w in ws]))
        lines = [ln[1:] for ln in sorted(lines, key=lambda ln: ln[0])]   # (in the page's order: the OCR sets some
        if not lines:                                                  #  lines, as "headers", after the rest)
            continue
        head = " ".join(lines[0][2])
        m = re.match(r"HISTORY OF ALEXA ?NDER,?\s*([IVXL]+)[.,\-]?\s*([ivxl1|!yü]+)[.,]?\s*[—-]?\s*(\d+)", head.replace("ü", "ii"))
        bk = re.fullmatch(r"BOOK ([IVXivx]+)", head.strip())
        if bk and 3 <= roman(bk.group(1).upper()) <= 10 and len(lines) > 10:
            book, chap, sec = roman(bk.group(1).upper()), 1, 1         # (a book's first page: chapter 1 opens it)
            first = lines[1][2]
            if re.fullmatch(r"[I1l]\.", first[0]):
                lines[1] = (lines[1][0], lines[1][1] + 999, first[1:])
            m = re.match(r"(.*)", "")
        if book == 10 and re.search(r"INDEX|APPENDIX|NOTES?\b", head):
            break
        b_ = c_ = None
        if m and not bk:
            try:
                b_, c_ = roman(m.group(1)), roman(m.group(2).lower().translate(fix_r).upper())
            except (KeyError, ValueError):
                m = None
        if not m:                                   # (a head the OCR mangled: an English page of the text all the same?)
            words = re.findall(r"[a-z]+", " ".join(w for _, _, ws in lines[1:] for w in ws).lower())
            en = sum(w in ("the", "and", "of", "to", "was", "his", "he", "that", "had") for w in words)
            la = sum(w in ("et", "est", "quod", "ad", "cum", "non", "quae", "erat", "sed", "ut") for w in words)
            hs_ = [h for h, _, ws in lines[1:] if len(ws) > 4]
            if (book is None or (book == 10 and chap == 10) or en < 3 * la + 10 or not hs_ or statistics.median(hs_) < 56
                    or re.search(r"CONTENTS|QUINTUS|CURTIUS|INDEX|INTRODUCTION|BOOK|LIBER|HISTORY OF ALEXANDER,?\s*[IVX]+\s*$", head)):
                continue
            _dbg(f"UNHEADED page at {book}.{chap}.{sec}: {head!r}")
            if not re.search(r"ALEXANDER|[IVX]+\.\s*[ivx]+", head):
                lines.insert(0, (0, 0, ["(head)"]))           # (the first line is text, not a head)
        elif bk:
            pass
        elif 3 <= b_ <= 10 and (book is None or b_ == book + 1):
            book, chap, sec = b_, c_, int(m.group(3))          # (a new book: take its place from the head)
        elif book is None:
            continue
        elif b_ == book and c_ == chap and sec < int(m.group(3)) <= sec + 12:
            floor, sec = sec, int(m.group(3))                  # (section numbers the OCR missed; or a misread head)
            synced = sec
        elif b_ == book and chap < c_ <= chap + 2:
            _dbg(f"HEAD {head!r} -> {book}.{c_}.{m.group(3)} from {chap}.{sec}")
            chap, sec = c_, int(m.group(3))                    # (a chapter opening the OCR missed)
        body = lines[1:]
        buf, seen = [], False
        hs = [h for h, _, ws in body if len(ws) > 4]
        if not hs:
            continue
        med_h = statistics.median(hs)
        xs = [x for _, x, ws in body if len(ws) > 4]
        left = statistics.median(xs)
        for i, (h, x, ws) in enumerate(body):
            nxt = [hh for hh, _, w_ in body[i:] if not re.fullmatch(r"\W?\d{1,3}\W?|VOL\W.*", " ".join(w_))][:3]
            if nxt and all(hh < med_h * 0.9 for hh in nxt) or (h < med_h * 0.9 and x > left + 30 and i >= len(body) - 4
                    and len(ws) > 2) or (h < med_h * 0.93 and x > left + 30 and i > 2
                    and re.fullmatch(r"\d|[^\w\s]{1,2}|[a-eo]|\W?[a-e]\W?", ws[0]) and len(ws) > 2):
                break                                         # (the notes, set smaller, to the page's end)
            if len(ws) == 1 and re.fullmatch(r"\d{1,3}", ws[0]):
                continue                                      # (the page number)
            mid = next((k for k in range(1, len(ws) - 1) if ws[k] == _roman_str(chap + 1) + "."
                        and re.search(r"[.:;!?\"\u201d]$", ws[k - 1])), None)
            if mid:                                           # (a chapter's numeral the OCR ran into the line before)
                buf.append([f"{book}.{chap}", sec, " ".join(ws[:mid])])
                chap, sec, ws = chap + 1, 1, ws[mid + 1:]
            if len(ws) == 1 and not re.fullmatch(r"[IVXL]{1,5}\.?|[A-Za-z][a-z'\u2019-]+[.,;:!?\"\u201d\u2019)\u00b0]+", ws[0]):
                continue                                      # (stray marks, library stamps, Latin show-through)
            g = re.fullmatch(r"(\d{1,2})([a-z]{2,}\W*)", ws[0])
            if g and x < left - 25:
                ws = [g.group(1), g.group(2)] + ws[1:]                # (a margin number run into the word)
            c = re.fullmatch(r"([IVXLlTt1|]{1,5})[.,]", ws[0])
            if c and (len(ws) == 1 or re.match(r"[A-Z\u2018\u201c]", ws[1])):
                r_ = c.group(1).translate(str.maketrans("lTt1|", "IIIII"))
                n = roman(r_) if re.fullmatch(r"[IVXL]+", r_) else 0
                if n and n != chap + 1 and x > left + 40 and _roman_str(chap + 1).endswith(r_):
                    n = chap + 1                              # (VIII read as III: its first letters lost)
                if chap < n <= chap + 2:
                    _dbg(f"MARK {book}.{n} from {chap}.{sec} {head!r} {' '.join(ws[:6])}")
                    chap, sec, ws = n, 1, ws[1:]             # (a chapter opening: its numeral, indented)
            elif re.fullmatch(r"[\dlILt|Ss]{1,2}", ws[0]) and re.search(r"\d|^Is$", ws[0]) and x < left - 25 and len(ws) > 1:
                n = int(ws[0].translate(str.maketrans("lILt|Ss", "1111155")))
                ws = ws[1:]
                if synced and not seen and floor < n < synced:      # (the head was misread: 48 for 43)
                    for e in buf:
                        if e[1] == synced:
                            e[1] = max(floor, n - 1)
                    sec = n - 1
                seen = True
                if n == sec and prev == sec - 2:              # (15 read as 16, and then 16 itself: the first is 15)
                    key = f"{book}.{chap}"
                    for e in buf:
                        if e[0] == key and e[1] == sec:
                            e[1] = sec - 1
                    if sec in out.get(key, {}) and sec - 1 not in out[key]:
                        out[key][sec - 1] = out[key].pop(sec)
                    prev, n, sec = sec - 1, sec, sec - 1
                if not sec < n <= sec + 3 and n != sec:
                    n = sec + 1                               # (a margin number misread: 8 for 3)
                if sec < n <= sec + 3:
                    prev = sec
                    line = " ".join(ws)                      # (the section opens at the line's first sentence
                    cut = re.search(r"[.!?;:][\"\u2019\u201d]?\s+(?=[A-Z\u2018\u201c])", line)   # break, when
                    if not re.match(r"[A-Z\u2018\u201c]", line) and cut:                     # the line runs on)
                        buf.append([f"{book}.{chap}", sec, line[:cut.end()].strip()])
                        ws = line[cut.end():].split()
                    sec = n
            buf.append([f"{book}.{chap}", sec, " ".join(ws)])
        for k_, s_, l_ in buf:
            out.setdefault(k_, {}).setdefault(s_, []).append(l_)
        synced = None
    out["3.1"] = {**_CURTIUS_3_1, **{k: v for k, v in out["3.1"].items() if k > 4}}
    out["3.1"][5].insert(0, "Now, so long as it flows within the city the river retains its own name, but when it rolls forth")
    res = {}
    for key, secs in out.items():
        verses = {}
        for n in sorted(secs):
            t = " ".join(secs[n])
            t = re.sub(r"(\w)- (?=[a-z])", "\\1\u00ad", t)          # (a line-end hyphen: settled in _curtius_vote)
            t = re.sub(r" [$§]\d{2,3}\b", "", t)
            t = re.sub(r"(?:\s*\b(?:THE|JHE|IHE|SHE|AHE|OF|UNI\w*|[A-Z]{4,})\b){1,}", lambda m: m.group()
                       if re.fullmatch(r"\s*[IVXL]+", m.group()) else "", t)          # (the library's stamp)
            t = re.sub(r"(?<=\S)[\u00b0\u00ae\u00a2^\u201e]+|(?<=\s)[\u00b0\u00ae\u00a2^\u201e&>|@=~`\u20ac\u00a9#\u00ab]+(?=\s)", "", t)
            verses[str(n)] = _loeb_marks(t)
        res[key] = verses
    # 10.4.3 runs into Freinsheim's supplement filling the lacuna that follows (set without section numbers):
    # it is not Curtius, so it is left out, with the note that ran into it
    s3 = res["10.4"]["3"]
    res["10.4"] = {"1": res["10.4"]["1"], "2": res["10.4"]["2"],
                   "3": s3[:s3.index("slaughter them.") + len("slaughter them.")].replace(
                       " According to Arr. vii. 8, this took place at Opis on the Tigris.", "")}
    for note in _CURTIUS_NOTES:
        hits = [(k, n) for k, v in res.items() for n, s in v.items() if note in s]
        expect(len(hits) == 1, f"Curtius: note {note[:40]!r} found {len(hits)} times")
        k, n = hits[0]
        res[k][n] = re.sub(r"\s+", " ", res[k][n].replace(note, "")).strip()
    _curtius_vote(res)
    keys = sorted(res, key=lambda k: tuple(map(int, k.split("."))))
    books = sorted({int(k.split(".")[0]) for k in keys})
    expect(books == list(range(3, 11)), f"Curtius: books {books}")
    save("classical/curtius.json", "trans. J. C. Rolfe (1946)",
         {"Curtius: History of Alexander": {k: res[k] for k in keys}})


# ── Gutenberg HTML books ─────────────────────────────────────────────────────────
def _html_paras(block: str, lines=False) -> list:
    """a Gutenberg HTML block's paragraphs (verse kept line by line when lines=True), without page numbers,
    note marks, pictures or footnote blocks; <i> as *italics*"""
    block = re.sub(r'(?is)<span class="pagenum">.*?</span>|<a[^>]*class="fnanchor[^"]*"[^>]*>.*?</a>', "", block)
    block = re.sub(r'(?is)<div class="(?:footnote|figcenter)[^"]*">.*?</div>|<img[^>]*>', "", block)
    block = re.sub(r"(?is)</?(?:i|em)\b[^>]*>", "*", block)
    out = []
    for p in re.split(r"(?is)</p>|<p\b[^>]*>|<div\b[^>]*>|</div>|<h\d[^>]*>.*?</h\d>", block):
        p = re.sub(r"(?is)<br\s*/?>", "\n", p) if lines else p
        p = html.unescape(re.sub(r"<[^>]+>", "", p)).replace("\xa0", " ")
        if lines:
            p = "\n".join(l for l in (re.sub(r"[ \t]+", " ", l).strip() for l in p.split("\n")) if l)
        else:
            p = re.sub(r"\s+", " ", p).strip()
        p = re.sub(r"\*\s*\*", "", p).strip()
        if p and not re.fullmatch(r"[*\s.]+", p):
            out.append(p)
    return out


def quintus() -> None:
    """Quintus Smyrnaeus' Fall of Troy (Posthomerica) in A. S. Way's verse (Loeb 1913; Gutenberg 658): chapter =
    book, verse = one of Way's verse paragraphs, the book's argument first in italics. Way prints no line numbers,
    so a reference by the Greek lines can only be found by book. The gaps in the Greek (Way's "LACUNA") are "…".
    Left out: his introduction, bibliography and table of contents."""
    from build_latin import gutenberg as gutenberg_html
    t = gutenberg_html(658)
    t = re.sub(r"(?is)<h5[^>]*>\s*\(\(LACUNA\)\)\s*</h5>", "<p>…</p>", t)
    parts = re.split(r"(?is)<h3[^>]*>\s*(BOOK [IVX]+)[.:]?\s*</h3>", t)
    out = {}
    for k in range(1, len(parts), 2):
        b = str(roman(parts[k].split()[1]))
        paras = _html_paras(parts[k + 1], lines=True)
        paras = re.split(r"\n\n(?=[^\n])", "\n\n".join(paras).replace("…\n\n", "…\n"))
        out[b] = [f"*{paras[0]}*"] + paras[1:]
    expect(list(out) == [str(i) for i in range(1, 15)], f"Quintus: {list(out)}")
    save("classical/quintus_smyrnaeus.json", "trans. A. S. Way (1913)", {"Posthomerica": _verses(out)})


def anacreontea() -> None:
    """The Anacreontea (the odes once thought Anacreon's) in Thomas Moore's verse (1800), from his Complete Poems
    (Gutenberg 8187), all 78 odes: chapter 1, verse = the ode by Moore's number (he follows Barnes' order, not the
    modern one); chapter 2, verse = Moore's notes to that ode, numbered as he numbers them. Left out: his
    dedication and "Remarks on Anacreon". (Gutenberg 38230, the 1869 Hotten edition, prints only 45 of them.)"""
    from build_latin import gutenberg as gutenberg_html
    t = gutenberg_html(8187)
    a = t.find(">ODE I.")
    t = t[a - 200:t.find("SONGS FROM THE GREEK ANTHOLOGY")]
    parts = re.split(r"(?is)<h1[^>]*>\s*ODE\.?\s*([LXVI]+)\.?\s*(?:\[\d+\])?\s*</h1>", t)
    odes, notes = {}, {}
    for k in range(1, len(parts), 2):
        n = str(roman(parts[k]))
        paras = _html_paras(parts[k + 1], lines=True)
        verse = [p for p in paras if not re.match(r"\[\d+\]", p)]
        note = [re.sub(r"\s+", " ", p) for p in paras if re.match(r"\[\d+\]", p)]
        odes[n] = re.sub(r"\[\d+\]", "", "\n\n".join(verse)).replace(" ,", ",")
        if note:
            notes[n] = "\n\n".join(note)
    expect(list(odes) == [str(i) for i in range(1, 79)], f"Anacreontea: {list(odes)}")
    save("classical/anacreontea.json", "trans. Thomas Moore (1800)", {"Anacreontea (Moore)": {"1": odes, "2": notes}})

def averroes() -> None:
    """Averroes' Decisive Treatise, its appendix on God's eternal knowledge, and the Exposition of the Methods of
    Proof, in Mohammad Jamil ur Rehman's translation (1921; Gutenberg 65708): verse = a paragraph. The Decisive
    Treatise and the appendix are one chapter each; the Exposition's chapters are its sections (1 the
    introduction and the existence of God, then Unity, Attributes, Perfection, Direction, the Actions of God).
    His footnotes that only give a Quran reference stay as "(Quran vii, 184)"; the rest, his dedication and
    preface are left out."""
    from build_latin import gutenberg as gutenberg_html
    t = gutenberg_html(65708)
    notes = {m.group(1): re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", m.group(2)))).strip()
             for m in re.finditer(r'(?is)id="Footnote_(\d+)"[^>]*>.*?</a>(.*?)</p>', t)}
    def anchor(m):
        n = notes.get(m.group(1), "")
        return f" ({n.rstrip('.')})" if re.fullmatch(r"Quran [ivxlc]+, ?[\d-]+\.?", n) else ""
    t = re.sub(r'(?is)<a[^>]*href="#Footnote_(\d+)"[^>]*>.*?</a>', anchor, t)
    t = re.sub(r"(?is)<h3>\s*FOOTNOTES\s*</h3>", "", t)
    h2 = [m.start() for m in re.finditer(r"(?is)<h2[^>]*>", t)]
    def h2_block(label):
        i = next(p for p in h2 if label in re.sub(r"\s+|<[^>]+>", " ", t[p:t.find("</h2>", p)]).upper())
        j = next((p for p in h2 if p > i), len(t))
        return re.sub(r"(?is)^.*?</h2>", "", t[i:j], count=1)
    decisive = _html_paras(h2_block("A DECISIVE DISCOURSE"))
    decisive = [p for p in decisive if not p.startswith("A DECISIVE DISCOURSE")]
    knowledge = _html_paras(h2_block("APPENDIX"))
    knowledge = [p for p in knowledge if not re.match(r"(APPENDIX|ON THE PROBLEM OF ETERNAL)", p)]
    expo = h2_block("AN EXPOSITION")
    expo = expo[:expo.find("<footer")] if "<footer" in expo else expo
    expo = re.split(r"(?i)<[^>]*>\s*Transcriber", expo)[0]
    secs = re.split(r"(?is)<h3[^>]*>(.*?)</h3>", expo)
    chapters = {"1": [p for p in _html_paras(secs[0]) if not p.isupper()]}
    for k in range(1, len(secs), 2):
        head = re.sub(r"\s+|<[^>]+>", " ", secs[k]).strip()
        paras = _html_paras(secs[k + 1])
        chapters[str(len(chapters) + 1)] = [f"*{_titlecase(head)}*\n" + paras[0]] + paras[1:]
    expect(len(chapters) == 6 and len(decisive) > 20 and len(knowledge) > 3,
           f"Averroes: {len(decisive)}, {len(knowledge)}, {[(c, len(v)) for c, v in chapters.items()]}")
    save("sufi/averroes.json", "trans. Mohammad Jamil ur Rehman (1921)", {
        "Averroes: Decisive Treatise": _verses({"1": decisive}),
        "Averroes: On Eternal Knowledge": _verses({"1": knowledge}),
        "Averroes: Exposition of the Methods of Proof": _verses(chapters)})



# ── Palladius, The Lausiac History (Lowther Clarke 1918), by chapter ──────────
# The library held it as one undivided chapter of 162 paragraphs, its footnotes run into the text. Rebuilt from
# Roger Pearse's transcription (tertullian.org): chapter = Butler's chapter (1-71), 0.1-0.3 = the Preface, the Letter
# to Lausus and the Prologue; verse = Butler's section ([N] in Clarke), the footnote markers and page numbers
# dropped.
_LAUSIAC_URL = "https://www.tertullian.org/fathers/palladius_lausiac_02_text.htm"


def _lausiac_text(page: str) -> str:
    page = re.sub(r'<A HREF="#\d+"><SUP>\d+</SUP></A>', "", page)
    page = re.sub(r'<A NAME="p\d+"><SPAN CLASS=pb>\|\d+</SPAN></A>(&nbsp;)?', " ", page)
    page = re.sub(r"\s*\n\s*", " ", page)                               # (the source's own line breaks)
    page = re.sub(r"(?i)<br\s*/?>|</P>", "\n", page)
    text = html.unescape(re.sub(r"<[^>]+>", "", page)).replace("[Footnotes renumbered and moved to the end]", "")
    return text.replace("\xa0", " ").replace("----", "—")


def lausiac() -> None:
    page = _get(_LAUSIAC_URL, "tertullian")
    page = page[:page.index('<A NAME="#1">')]                         # (the footnotes)
    starts = [(m.start(), int(m.group(1))) for m in re.finditer(r'<A NAME="C(\d+)"></A>', page)]
    if [n for _, n in starts] != list(range(1, 72)):
        raise SystemExit(f"Lausiac History: chapters {[n for _, n in starts]}")
    front = [page.index(f'<a name="{a}">') for a in ("PREFACE", "LETTER", "PROLOGUE")] + [starts[0][0]]
    parts = {f"0.{i}": page[a:b] for i, (a, b) in enumerate(zip(front, front[1:]), 1)}
    for (a, n), (b, _) in zip(starts, starts[1:] + [(len(page), None)]):
        parts[str(n)] = page[a:b]
    small = {"of", "the", "who", "is", "with", "and", "a", "an", "to", "in", "by", "at", "on", "from"}
    out = {}
    for ch, frag in parts.items():
        lines = [l.strip() for l in _lausiac_text(frag).split("\n") if l.strip()]
        head = re.sub(r"^(?:CHAPTER\s+)?[IVXL]+\.\s*--\s*", "", lines.pop(0)).strip().rstrip(".")
        title = " ".join(w.lower() if i and w.lower() in small else w.capitalize() for i, w in enumerate(head.split()))
        verses, cur = {}, "1"
        for piece in re.split(r"\[(\d+)\]\s*", "\n".join(lines)):
            if piece.isdigit():
                cur = piece
            elif piece.strip():
                verses[cur] = (verses.get(cur, "") + "\n" + piece.strip()).strip()
        if title:
            first = min(verses, key=int)
            verses[first] = f"*{title}*\n" + verses[first]
        out[ch] = {k: re.sub(r"[ \t]+", " ", v) for k, v in sorted(verses.items(), key=lambda kv: int(kv[0]))}
    path = ROOT / "data" / "patristics" / "palladius.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["books"]["The Lausiac History"] = out
    payload.setdefault("book_sources", {})["The Lausiac History"] = "trans. W. K. Lowther Clarke (1918)"
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Lausiac History: {len(out)} chapters, {sum(len(v) for v in out.values())} sections")


STEPS = {"lausiac": lausiac, "hippocrates":hippocrates_jones, "imagines": imagines, "summa": summa, "lucian": lucian_plutarch, "malmesbury": malmesbury, "cassiodorus": cassiodorus, "apostolic": apostolic_tradition, "rhetoric": cicero_rhetoric, "berkeley": berkeley,
         "horace": horace_epistles, "beowulf": beowulf, "republic": cicero_republic, "cleanthes": cleanthes, "alexiad": alexiad, "rutilius": rutilius, "oppian": oppian, "dio": dio_chrysostom, "dionysius": dionysius_ra, "aelian": aelian, "laws": cicero_laws_fate, "paradoxes": cicero_paradoxes, "proclus": proclus_euclid, "mysteries": taylor_mysteries, "poets": suetonius_poets, "tibullus": tibullus, "manilius": manilius, "nemesius": nemesius, "mela": mela, "herodian": herodian, "vegetius": vegetius, "quintus": quintus, "anacreontea": anacreontea, "averroes": averroes, "valerius": valerius, "simplicius": simplicius_epictetus, "syrian": syrian_goddess, "synesius": synesius_hymns, "curtius": curtius}

if __name__ == "__main__":
    for name in sys.argv[1:] or list(STEPS):
        print(name)
        STEPS[name]()
