"""
scripture_lookup.py
-------------------
Handles all verse retrieval logic.

Data directory layout expected under  ./data/ :

  data/
    kjv/
      kjv_canon.json               # KJV Old + New Testament (66 books)
      kjv_apocrypha.json           # KJV Apocrypha (15 books)
    lds/
      book_of_mormon.json
      doctrine_and_covenants.json    # D&C uses sections, not chapters (treated the same)
      pearl_of_great_price.json      # Moses, Abraham, JS-Matthew, JS-History, Articles of Faith
    brenton/
      brenton_septuagint.json        # All LXX books including Psalms of Solomon, Prayer of Manasseh, etc.
    charles/
      book_of_enoch.json
      book_of_jubilees.json
    apostolic_fathers/               # J.B. Lightfoot translations
      1_clement.json
      2_clement.json
      ignatius_ephesians.json
      ignatius_magnesians.json
      ignatius_trallians.json
      ignatius_romans.json
      ignatius_philadelphians.json
      ignatius_smyrnaeans.json
      ignatius_polycarp.json
      polycarp_philippians.json
      martyrdom_of_polycarp.json
      epistle_of_barnabas.json
      didache.json
      shepherd_of_hermas.json        # Shepherd of Hermas (continuous chapter numbering)

Each JSON file must follow the schema:
  {
    "source": "King James Bible with Apocrypha",
    "books": {
      "BookName": {
        "1": {          // chapter (string key)
          "1": "text", // verse (string key)
          "2": "text"
        }
      }
    }
  }

For Doctrine & Covenants, treat each "section" as a "chapter".
For Articles of Faith (1 chapter, 13 articles), chapter = "1", verse = article number.
For Shepherd of Hermas, each part (Visions/Mandates/Similitudes) is its own book;
  chapter = the part's own chapter number, verse = sentence/paragraph number.
"""

from __future__ import annotations
import json
import os
import re
import unicodedata
from difflib import get_close_matches
from pathlib import Path
from typing import Optional

from sefaria_lookup import (
    resolve_tractate,
    parse_mishnah_ref,
    fetch_mishnah,
    fetch_mishnah_chapter,
    sefaria_title,
    MISHNAH_TRACTATES,
    # Babylonian Talmud
    get_talmud,
    parse_talmud_ref,
    resolve_talmud_tractate,
    TALMUD_TRACTATES,
    # Zohar
    get_zohar,
    parse_zohar_ref,
    # New Sefaria texts
    fetch_sefaria_generic,
)

# Jerusalem Talmud tractates available on Sefaria (Guggenheimer translation)
# Cite as: !verse Jerusalem Talmud Berakhot 1:1  (chapter:halakhah)
YERUSHALMI_TRACTATES: dict[str, str] = {
    # Seder Zeraim
    "berakhot": "Jerusalem_Talmud_Berakhot",
    "peah": "Jerusalem_Talmud_Peah",
    "demai": "Jerusalem_Talmud_Demai",
    "kilayim": "Jerusalem_Talmud_Kilayim",
    "sheviit": "Jerusalem_Talmud_Sheviit",
    "terumot": "Jerusalem_Talmud_Terumot",
    "maaserot": "Jerusalem_Talmud_Maasrot",
    "maaser sheni": "Jerusalem_Talmud_Maaser_Sheni",
    "challah": "Jerusalem_Talmud_Challah",
    "orlah": "Jerusalem_Talmud_Orlah",
    "bikkurim": "Jerusalem_Talmud_Bikkurim",
    # Seder Moed
    "shabbat": "Jerusalem_Talmud_Shabbat",
    "eruvin": "Jerusalem_Talmud_Eruvin",
    "pesachim": "Jerusalem_Talmud_Pesachim",
    "shekalim": "Jerusalem_Talmud_Shekalim",
    "yoma": "Jerusalem_Talmud_Yoma",
    "sukkah": "Jerusalem_Talmud_Sukkah",
    "beitzah": "Jerusalem_Talmud_Beitzah",
    "rosh hashanah": "Jerusalem_Talmud_Rosh_Hashanah",
    "taanit": "Jerusalem_Talmud_Taanit",
    "megillah": "Jerusalem_Talmud_Megillah",
    "moed katan": "Jerusalem_Talmud_Moed_Katan",
    "chagigah": "Jerusalem_Talmud_Chagigah",
    # Seder Nashim
    "yevamot": "Jerusalem_Talmud_Yevamot",
    "ketubot": "Jerusalem_Talmud_Ketubot",
    "nedarim": "Jerusalem_Talmud_Nedarim",
    "nazir": "Jerusalem_Talmud_Nazir",
    "sotah": "Jerusalem_Talmud_Sotah",
    "gittin": "Jerusalem_Talmud_Gittin",
    "kiddushin": "Jerusalem_Talmud_Kiddushin",
    # Seder Nezikin
    "bava kamma": "Jerusalem_Talmud_Bava_Kamma",
    "bava metzia": "Jerusalem_Talmud_Bava_Metzia",
    "bava batra": "Jerusalem_Talmud_Bava_Batra",
    "sanhedrin": "Jerusalem_Talmud_Sanhedrin",
    "makkot": "Jerusalem_Talmud_Makkot",
    "shevuot": "Jerusalem_Talmud_Shevuot",
    "avodah zarah": "Jerusalem_Talmud_Avodah_Zarah",
    "horayot": "Jerusalem_Talmud_Horayot",
    "niddah": "Jerusalem_Talmud_Niddah",
}

# Targumim available on Sefaria
# Cite as: !verse Targum Onkelos Genesis 1:1
TARGUM_NAMES: dict[str, str] = {
    "targum onkelos": "Onkelos",          # Torah only -- Sefaria's real title is "Onkelos Genesis" etc., not "Targum Onkelos, Genesis"
    "onkelos": "Onkelos",
    "targum jonathan": "Targum_Jonathan",         # Prophets only
    "targum yonatan": "Targum_Jonathan",
    "targum pseudo-jonathan": "Targum_Pseudo_Jonathan",  # Torah
    "pseudo-jonathan": "Targum_Pseudo_Jonathan",
    "targum neofiti": "Targum_Neofiti",           # Torah
    "neofiti": "Targum_Neofiti",
    "targum": "Onkelos",                   # default to Onkelos
}

# Midrash Rabbah and other Midrashim on Sefaria
# Cite as: !verse Bereshit Rabbah 1:1
MIDRASH_NAMES: dict[str, str] = {
    "bereshit rabbah": "Bereshit_Rabbah",
    "genesis rabbah": "Bereshit_Rabbah",
    "shemot rabbah": "Shemot_Rabbah",
    "exodus rabbah": "Shemot_Rabbah",
    "vayikra rabbah": "Vayikra_Rabbah",
    "leviticus rabbah": "Vayikra_Rabbah",
    "bamidbar rabbah": "Bamidbar_Rabbah",
    "numbers rabbah": "Bamidbar_Rabbah",
    "devarim rabbah": "Devarim_Rabbah",
    "deuteronomy rabbah": "Devarim_Rabbah",
    "ruth rabbah": "Ruth_Rabbah",
    "esther rabbah": "Esther_Rabbah",
    "eichah rabbah": "Eichah_Rabbah",
    "lamentations rabbah": "Eichah_Rabbah",
    "shir hashirim rabbah": "Shir_HaShirim_Rabbah",
    "song of songs rabbah": "Shir_HaShirim_Rabbah",
    "kohelet rabbah": "Kohelet_Rabbah",
    "ecclesiastes rabbah": "Kohelet_Rabbah",
    "mechilta": "Mekhilta_d\'Rabbi_Yishmael",
    "mekhilta": "Mekhilta_d\'Rabbi_Yishmael",
    "sifra": "Sifra",
    "sifre": "Sifre_Devarim",
    "sifrei": "Sifre_Devarim",
    "sifre bamidbar": "Sifre_Bamidbar",
    "sifre numbers": "Sifre_Bamidbar",
    "sifre devarim": "Sifre_Devarim",
    "sifre deuteronomy": "Sifre_Devarim",
    "pirkei derabbi eliezer": "Pirkei_DeRabbi_Eliezer",
    "tanchuma": "Midrash_Tanchuma",
    "avot derabbi natan": "Avot_DeRabbi_Natan",
    "avot de rabbi natan": "Avot_DeRabbi_Natan",
    "avot d'rabbi natan": "Avot_DeRabbi_Natan",
    "avot of rabbi nathan": "Avot_DeRabbi_Natan",
    "avoth de rabbi nathan": "Avot_DeRabbi_Natan",
    "fathers according to rabbi nathan": "Avot_DeRabbi_Natan",
}

# Kabbalah texts on Sefaria (beyond Zohar)
KABBALAH_NAMES: dict[str, str] = {
    "sefer yetzirah": "Sefer_Yetzirah",
    "book of formation": "Sefer_Yetzirah",
    "sefer habahir": "Bahir",
    "bahir": "Bahir",
    "tikkunei zohar": "Tikkunei_Zohar",
    "tikkunim": "Tikkunei_Zohar",
    "zohar chadash": "Zohar_Chadash",
    # Tanya has 5 parts — handled separately in _try_kabbalah
    "tanya": "Tanya",
}

# Tanya's 5 parts: user says "Tanya 2:1" meaning part 2, chapter 1
# or "Tanya 1:5" meaning Part I (Likkutei Amarim), chapter 5
TANYA_PARTS: dict[int, tuple[str, int]] = {
    # part_number: (sefaria_tref_suffix, chapter_count)
    1: ("Tanya,_Part_I;_Likkutei_Amarim",          53),
    2: ("Tanya,_Part_II;_Shaar_HaYichud_VehaEmunah", 12),
    3: ("Tanya,_Part_III;_Iggeret_HaTeshuvah",       12),
    4: ("Tanya,_Part_IV;_Iggeret_HaKodesh",          32),
    5: ("Tanya,_Part_V;_Kuntres_Acharon",             9),
}
from hadith_lookup import (
    get_hadith,
    parse_hadith_ref,
    resolve_collection,
    HADITH_COLLECTIONS,
    COLLECTION_DISPLAY,
)

DATA_DIR = Path(__file__).parent / "data"

# ── Book alias table ───────────────────────────────────────────────────────────
# Maps every reasonable abbreviation → canonical name used in JSON files.
# Add more as needed.

ALIASES: dict[str, str] = {
    # ── Old Testament ──────────────────────────────────────────────────────
    "gen": "Genesis", "ge": "Genesis", "gn": "Genesis",
    "ex": "Exodus", "exod": "Exodus",
    "lev": "Leviticus", "lv": "Leviticus",
    "num": "Numbers", "nu": "Numbers", "nm": "Numbers",
    "deut": "Deuteronomy", "dt": "Deuteronomy", "deu": "Deuteronomy",
    "josh": "Joshua", "jos": "Joshua",
    "judg": "Judges", "jdg": "Judges",
    "ruth": "Ruth", "rth": "Ruth",
    "1sam": "1 Samuel", "1 sam": "1 Samuel", "1sa": "1 Samuel", "i sam": "1 Samuel",
    "2sam": "2 Samuel", "2 sam": "2 Samuel", "2sa": "2 Samuel",
    "1kgs": "1 Kings", "1 kgs": "1 Kings", "1ki": "1 Kings",
    "2kgs": "2 Kings", "2 kgs": "2 Kings", "2ki": "2 Kings",
    "1chr": "1 Chronicles", "1 chr": "1 Chronicles", "1ch": "1 Chronicles",
    "2chr": "2 Chronicles", "2 chr": "2 Chronicles", "2ch": "2 Chronicles",
    "ezra": "Ezra",
    "neh": "Nehemiah",
    "esth": "Esther",
    "job": "Job",
    "ps": "Psalms", "psa": "Psalms", "psalm": "Psalms",
    "prov": "Proverbs", "pro": "Proverbs", "prv": "Proverbs",
    "eccl": "Ecclesiastes", "ecc": "Ecclesiastes", "qoh": "Ecclesiastes",
    "song": "Song of Solomon", "sos": "Song of Solomon", "ss": "Song of Solomon",
    "isa": "Isaiah",
    "jer": "Jeremiah",
    "lam": "Lamentations",
    "ezek": "Ezekiel", "eze": "Ezekiel",
    "dan": "Daniel",
    "hos": "Hosea",
    "joel": "Joel",
    "amos": "Amos",
    "obad": "Obadiah",
    "jonah": "Jonah", "jon": "Jonah",
    "mic": "Micah",
    "nah": "Nahum",
    "hab": "Habakkuk",
    "zeph": "Zephaniah", "zep": "Zephaniah",
    "hag": "Haggai",
    "zech": "Zechariah", "zec": "Zechariah",
    "mal": "Malachi",
    # ── New Testament ──────────────────────────────────────────────────────
    "matt": "Matthew", "mt": "Matthew",
    "mark": "Mark", "mrk": "Mark",
    "luke": "Luke", "lk": "Luke",
    "john": "John", "jn": "John",
    "acts": "Acts",
    "rom": "Romans",
    "1cor": "1 Corinthians", "1 cor": "1 Corinthians",
    "2cor": "2 Corinthians", "2 cor": "2 Corinthians",
    "gal": "Galatians",
    "eph": "Ephesians",
    "phil": "Philippians",
    "col": "Colossians",
    "1thess": "1 Thessalonians", "1 thess": "1 Thessalonians",
    "2thess": "2 Thessalonians", "2 thess": "2 Thessalonians",
    "1tim": "1 Timothy", "1 tim": "1 Timothy",
    "2tim": "2 Timothy", "2 tim": "2 Timothy",
    "titus": "Titus", "tit": "Titus",
    "phlm": "Philemon", "philem": "Philemon",
    "heb": "Hebrews",
    "jas": "James", "jam": "James",
    "1pet": "1 Peter", "1 pet": "1 Peter",
    "2pet": "2 Peter", "2 pet": "2 Peter",
    "1john": "1 John", "1 john": "1 John", "1jn": "1 John",
    "2john": "2 John", "2 john": "2 John",
    "3john": "3 John", "3 john": "3 John",
    "jude": "Jude",
    "rev": "Revelation", "apoc": "Revelation",
    # ── KJV Apocrypha ──────────────────────────────────────────────────────
    "1esd": "1 Esdras", "1 esd": "1 Esdras",
    "2esd": "2 Esdras", "2 esd": "2 Esdras",
    "tob": "Tobit",
    "jdt": "Judith",
    "addesth": "Additions to Esther", "add esth": "Additions to Esther",
    "add est": "Additions to Esther", "additions to esther": "Additions to Esther",
    "rest of esther": "Additions to Esther", "the rest of esther": "Additions to Esther",
    "greek esther": "Additions to Esther", "esther greek": "Additions to Esther", "gk esth": "Additions to Esther",
    "esg": "Additions to Esther",
    "wis": "Wisdom of Solomon", "wisd": "Wisdom of Solomon", "wisdom": "Wisdom of Solomon",
    "sir": "Sirach", "ecclus": "Sirach",
    "bar": "Baruch",
    "sg3": "Song of the Three Children",
    "sus": "Susanna",
    "bel": "Bel and the Dragon",
    "prmanas": "Prayer of Manasseh",
    "1macc": "1 Maccabees", "1 macc": "1 Maccabees",
    "2macc": "2 Maccabees", "2 macc": "2 Maccabees",
    # ── Brenton-only books ─────────────────────────────────────────────────
    "3macc": "3 Maccabees", "3 macc": "3 Maccabees",
    "4macc": "4 Maccabees", "4 macc": "4 Maccabees",
    "psssol": "Psalms of Solomon", "ps sol": "Psalms of Solomon", "pssol": "Psalms of Solomon",
    "odes": "Odes",
    "ps151": "Psalm 151", "psalm 151": "Psalm 151",
    "ps152": "Psalm 152", "psalm 152": "Psalm 152",
    "ps153": "Psalm 153", "psalm 153": "Psalm 153",
    "ps154": "Psalm 154", "psalm 154": "Psalm 154",
    "ps155": "Psalm 155", "psalm 155": "Psalm 155",
    # ── R.H. Charles ──────────────────────────────────────────────────────
    "enoch": "Book of Enoch", "1enoch": "Book of Enoch", "1 enoch": "Book of Enoch",
    "jub": "Book of Jubilees", "jubilees": "Book of Jubilees", "jub": "Book of Jubilees",
    # ── Apostolic Fathers (J.B. Lightfoot) ────────────────────────────────
    # 1 Clement — letter from the Roman church, ~96 AD
    "1clem": "1 Clement", "1 clem": "1 Clement", "1clement": "1 Clement",
    "i clem": "1 Clement", "i clement": "1 Clement",
    # 2 Clement — earliest surviving Christian homily, ~150 AD
    "2clem": "2 Clement", "2 clem": "2 Clement", "2clement": "2 Clement",
    "ii clem": "2 Clement", "ii clement": "2 Clement",
    # Ignatius of Antioch — seven letters, ~107 AD
    "ign eph": "Ignatius to the Ephesians",   "igneph": "Ignatius to the Ephesians",
    "ign mag": "Ignatius to the Magnesians",  "ignmag": "Ignatius to the Magnesians",
    "ign trall": "Ignatius to the Trallians", "igntrall": "Ignatius to the Trallians",
    "ign rom": "Ignatius to the Romans",      "ignrom": "Ignatius to the Romans",
    "ign phld": "Ignatius to the Philadelphians", "ignphld": "Ignatius to the Philadelphians",
    "ign smyrn": "Ignatius to the Smyrnaeans",    "ignsmyrn": "Ignatius to the Smyrnaeans",
    "ign pol": "Ignatius to Polycarp",        "ignpol": "Ignatius to Polycarp",
    # Polycarp
    "pol phil": "Polycarp to the Philippians", "polphil": "Polycarp to the Philippians",
    "pol": "Polycarp to the Philippians",      "polyp": "Polycarp to the Philippians",
    # Martyrdom of Polycarp
    "mart pol": "Martyrdom of Polycarp", "martpol": "Martyrdom of Polycarp",
    "mpol": "Martyrdom of Polycarp", "martyrdom": "Martyrdom of Polycarp",
    # Epistle of Barnabas
    "barn": "Epistle of Barnabas", "barnabas": "Epistle of Barnabas",
    "ep barn": "Epistle of Barnabas",
    # Didache (The Teaching of the Twelve Apostles)
    "did": "Didache", "didache": "Didache", "didach": "Didache",
    "teaching": "Didache",
    # Shepherd of Hermas
    "herm": "Shepherd of Hermas", "hermas": "Shepherd of Hermas",
    "shep herm": "Shepherd of Hermas", "shepherd": "Shepherd of Hermas",
    "herm vis": "Shepherd of Hermas", "hermvis": "Shepherd of Hermas",
    "herm man": "Shepherd of Hermas", "hermman": "Shepherd of Hermas",
    "herm sim": "Shepherd of Hermas", "hermsim": "Shepherd of Hermas",
    # ── Apocryphal Psalms ──────────────────────────────────────────────────
    "psalm 151": "Psalm 151", "ps 151": "Psalm 151",
    "psalm 152": "Psalm 152", "ps 152": "Psalm 152",
    "psalm 153": "Psalm 153", "ps 153": "Psalm 153",
    "psalm 154": "Psalm 154", "ps 154": "Psalm 154",
    "psalm 155": "Psalm 155", "ps 155": "Psalm 155",
    # ── Quran (Pickthall) ──────────────────────────────────────────────────
    "quran": "Quran", "qur": "Quran", "qran": "Quran",
    "sura": "Quran", "surah": "Quran",
    "koran": "Quran", "qur'an": "Quran",
    # ── Classical & Ancient Texts ───────────────────────────────────────────
    "golden verses": "Golden Verses of Pythagoras",
    "golden verses of pythagoras": "Golden Verses of Pythagoras",
    "gvp": "Golden Verses of Pythagoras",
    "pythagoras": "Golden Verses of Pythagoras",
    "orphic hymns": "Orphic Hymns",
    "orphic": "Orphic Hymns",
    "hymns of orpheus": "Orphic Hymns",
    "homeric hymns": "Homeric Hymns",
    "homeric": "Homeric Hymns",
    "corpus hermeticum": "Corpus Hermeticum",
    "hermeticum": "Corpus Hermeticum",
    "ch": "Corpus Hermeticum",
    "hermes": "Corpus Hermeticum",
    "asclepius": "Asclepius",
    "stobaean hermetica": "Hermetic Excerpts from Stobaeus", "stobaeus hermetica": "Hermetic Excerpts from Stobaeus",
    "hermetic excerpts": "Hermetic Excerpts from Stobaeus", "excerpts of stobaeus": "Hermetic Excerpts from Stobaeus",
    "stobaei hermetica": "Hermetic Excerpts from Stobaeus",
    "censorinus": "De Die Natali", "de die natali": "De Die Natali", "the birthday book": "De Die Natali",
    "nicomachus": "Introduction to Arithmetic", "introduction to arithmetic": "Introduction to Arithmetic",
    "arithmetic introduction": "Introduction to Arithmetic", "arith intr": "Introduction to Arithmetic",
    "nicomachus arithmetic": "Introduction to Arithmetic",
    "on the sublime": "On the Sublime", "longinus": "On the Sublime", "de sublimitate": "On the Sublime",
    "peri hypsous": "On the Sublime", "sublime": "On the Sublime",
    "life of polycarp": "Life of Polycarp", "pionius": "Life of Polycarp", "vita polycarpi": "Life of Polycarp",
    "history of the patriarchs of alexandria": "History of the Patriarchs of Alexandria",
    "history of the patriarchs": "History of the Patriarchs of Alexandria",
    "hist patr alex": "History of the Patriarchs of Alexandria",
    "severus of al ashmunein": "History of the Patriarchs of Alexandria",
    "singer": "Standard Prayer Book", "singer prayer book": "Standard Prayer Book",
    "authorised daily prayer book": "Standard Prayer Book", "authorized daily prayer book": "Standard Prayer Book",
    "daily prayer book": "Standard Prayer Book", "siddur": "Standard Prayer Book", "spb": "Standard Prayer Book",
    "chaldaean oracles": "Chaldaean Oracles",
    "chaldean oracles": "Chaldaean Oracles",
    "oracles of zoroaster": "Chaldaean Oracles",
    "coz": "Chaldaean Oracles",
    "theogony": "Theogony",
    "hesiod": "Theogony",
    "hesiod theogony": "Theogony",
    "gathas": "Gathas",
    "gatha": "Gathas",
    "gathas of zarathushtra": "Gathas",
    "gathas of zarathustra": "Gathas",
    # Zoroastrian (Avesta, Bundahishn)
    "videvdad": "Vendidad", "vendidad": "Vendidad", "yasht": "Yashts", "yashts": "Yashts", "yasts": "Yashts",
    "bundahis": "Bundahishn", "bundahishn": "Bundahishn", "bundahism": "Bundahishn",
    "visperad": "Visperad", "visparad": "Visperad", "vispered": "Visperad", "vispa ratavo": "Visperad",
    "sirozah": "Sirozahs", "sirozahs": "Sirozahs", "siroza": "Sirozahs", "sirozas": "Sirozahs", "si rozah": "Sirozahs",
    "nyayesh": "Nyayeshes", "nyayeshes": "Nyayeshes", "nyayis": "Nyayeshes", "nyaish": "Nyayeshes",
    "niyayesh": "Nyayeshes", "niyaishes": "Nyayeshes", "nyayish": "Nyayeshes",
    "afrinagan": "Afrinagans", "afrinagans": "Afrinagans", "afringan": "Afrinagans", "afringans": "Afrinagans",
    "gah": "Gahs", "gahs": "Gahs", "geh": "Gahs",
    "avesta fragments": "Avesta Fragments", "avestan fragments": "Avesta Fragments",
    "menog i khrad": "Menog-i Khrad", "menog-i khrad": "Menog-i Khrad", "mainyo i khard": "Menog-i Khrad",
    "mainyo-i-khard": "Menog-i Khrad", "dina i mainog i khirad": "Menog-i Khrad", "spirit of wisdom": "Menog-i Khrad",
    "dadestan i menog i khrad": "Menog-i Khrad", "menog": "Menog-i Khrad",
    "shikand gumanik vizar": "Shikand-gumanik Vizar", "shikand-gumanik vizar": "Shikand-gumanik Vizar",
    "sikand gumanik vigar": "Shikand-gumanik Vizar", "shikand gumanig wizar": "Shikand-gumanik Vizar",
    "shikand": "Shikand-gumanik Vizar",
    "bahman yasht": "Bahman Yasht", "bahman yast": "Bahman Yasht", "zand i wahman yasn": "Bahman Yasht",
    "zand-i vohuman yasht": "Bahman Yasht",
    "zadspram": "Selections of Zadspram", "zadsparam": "Selections of Zadspram", "zad sparam": "Selections of Zadspram",
    "selections of zadspram": "Selections of Zadspram", "wizidagiha i zadspram": "Selections of Zadspram",
    "dinkard": "Dinkard", "denkard": "Dinkard", "denkart": "Dinkard",
    "nahj al-balagha": "Nahj al-Balagha", "nahj al balagha": "Nahj al-Balagha", "nahjul balagha": "Nahj al-Balagha",
    "nahj al-balaghah": "Nahj al-Balagha", "nahj": "Nahj al-Balagha", "peak of eloquence": "Nahj al-Balagha",
    "way of eloquence": "Nahj al-Balagha", "sayings of ali": "Nahj al-Balagha",
    "sahifa sajjadiyya": "Sahifa Sajjadiyya", "sahifa": "Sahifa Sajjadiyya", "sahifa al-sajjadiyya": "Sahifa Sajjadiyya",
    "al-sahifa al-sajjadiyya": "Sahifa Sajjadiyya", "sahifat al-sajjadiyya": "Sahifa Sajjadiyya",
    "psalms of islam": "Sahifa Sajjadiyya", "sahifa kamila": "Sahifa Sajjadiyya",
    "al-jilwah": "Al-Jilwah", "al jilwah": "Al-Jilwah", "jilwah": "Al-Jilwah", "kitab al-jilwah": "Al-Jilwah",
    "kitab al jilwa": "Al-Jilwah", "book of revelation yazidi": "Al-Jilwah",
    "mashaf res": "Mashaf Res", "mashaf reš": "Mashaf Res", "meshefa resh": "Mashaf Res", "mishefa resh": "Mashaf Res",
    "mashaf resh": "Mashaf Res", "black book": "Mashaf Res", "yazidi black book": "Mashaf Res",
    "poem of sheikh adi": "Poem of Sheikh Adi", "sheikh adi": "Poem of Sheikh Adi", "hymn of sheikh adi": "Poem of Sheikh Adi",
    "yazidi prayer": "Yazidi Prayer", "yezidi prayer": "Yazidi Prayer",
    "yazidi articles of faith": "Yazidi Articles of Faith", "yezidi articles of faith": "Yazidi Articles of Faith",
    "sad dar": "Sad Dar", "saddar": "Sad Dar", "sad-dar": "Sad Dar", "hundred doors": "Sad Dar",
    "shayast la shayast": "Shayast-la-Shayast", "shayast-la-shayast": "Shayast-la-Shayast",
    "shayast ne shayast": "Shayast-la-Shayast", "shayast-ne-shayast": "Shayast-la-Shayast",
    "dadistan i dinik": "Dadistan-i Dinik", "dadistan-i dinik": "Dadistan-i Dinik", "dadestan i denig": "Dadistan-i Dinik",
    "dadestan-i denig": "Dadistan-i Dinik", "religious decisions": "Dadistan-i Dinik",
    "epistles of manuskihar": "Epistles of Manuskihar", "manuskihar": "Epistles of Manuskihar",
    "manushchihr": "Epistles of Manuskihar", "epistles of manushchihr": "Epistles of Manuskihar",
    "arda viraf": "Arda Viraf", "arda viraz": "Arda Viraf", "arda wiraz": "Arda Viraf", "ardaviraf": "Arda Viraf",
    "arda viraf namag": "Arda Viraf", "arda wiraz namag": "Arda Viraf", "book of arda viraf": "Arda Viraf",
    "shahnameh": "Shahnameh", "shahnama": "Shahnameh", "shah nameh": "Shahnameh", "shah namah": "Shahnameh",
    "shahname": "Shahnameh", "book of kings": "Shahnameh", "epic of kings": "Shahnameh", "ferdowsi": "Shahnameh",
    "firdausi": "Shahnameh", "firdowsi": "Shahnameh",
    # Sikh
    "granth": "Guru Granth Sahib", "guru granth": "Guru Granth Sahib", "adi granth": "Guru Granth Sahib",
    "sggs": "Guru Granth Sahib", "japji sahib": "Japji", "jap ji": "Japji", "jupji": "Japji", "jup": "Japji",
    # Jain
    "akaranga": "Akaranga Sutra", "acaranga": "Akaranga Sutra", "acaranga sutra": "Akaranga Sutra",
    "kalpa": "Kalpa Sutra", "uttaradhyayana": "Uttaradhyayana Sutra", "uttaradhyayana sutra": "Uttaradhyayana Sutra",
    "sutrakritanga sutra": "Sutrakritanga", "sutrakrtanga": "Sutrakritanga",
    # Shinto, Maya, Finnish, Welsh
    "nihon shoki": "Nihongi", "nihonshoki": "Nihongi", "popol wuj": "Popol Vuh",
    "mabinogi": "Mabinogion",
    # Chinese
    "chuang tzu": "Zhuangzi", "chuang-tzu": "Zhuangzi", "zhuang zi": "Zhuangzi", "kwang-dze": "Zhuangzi",
    "kwang dze": "Zhuangzi", "mengzi": "Mencius", "meng tzu": "Mencius", "da xue": "Great Learning",
    "ta hsueh": "Great Learning", "zhongyong": "Doctrine of the Mean", "zhong yong": "Doctrine of the Mean",
    "chung yung": "Doctrine of the Mean", "doctrine of mean": "Doctrine of the Mean",
    # Persian poetry
    "mathnawi": "Masnavi", "masnavi-i-ma'navi": "Masnavi", "rumi": "Masnavi", "khayyam": "Rubaiyat",
    "rubaiyat of omar khayyam": "Rubaiyat", "rubayyat": "Rubaiyat",
    # Buddhist
    "saddharma pundarika": "Lotus Sutra", "saddharma-pundarika": "Lotus Sutra", "lotus": "Lotus Sutra",
    "milinda": "Questions of King Milinda", "milindapanha": "Questions of King Milinda",
    "milinda panha": "Questions of King Milinda", "jatakas": "Jataka", "jataka tales": "Jataka",
    # Hindu
    "chandogya": "Chandogya Upanishad", "khandogya": "Chandogya Upanishad", "brihadaranyaka": "Brihadaranyaka Upanishad",
    "mundaka": "Mundaka Upanishad", "taittiriya": "Taittiriya Upanishad", "svetasvatara": "Svetasvatara Upanishad",
    "shvetashvatara": "Svetasvatara Upanishad", "prasna": "Prasna Upanishad", "prashna": "Prasna Upanishad",
    "maitri": "Maitrayana Upanishad", "maitrayani": "Maitrayana Upanishad", "kaushitaki": "Kaushitaki Upanishad",
    "manu": "Laws of Manu", "manusmriti": "Laws of Manu", "manava dharmashastra": "Laws of Manu",
    "yoga sutra": "Yoga Sutras", "yoga sutras of patanjali": "Yoga Sutras", "patanjali": "Yoga Sutras",
    # Christian mystics
    "cloud": "Cloud of Unknowing", "the cloud of unknowing": "Cloud of Unknowing",
    "julian of norwich": "Revelations of Divine Love", "showings": "Revelations of Divine Love",
    "brother lawrence": "Practice of the Presence of God", "practice of the presence": "Practice of the Presence of God",
    # Swedenborg, by the New Church's standard abbreviations
    "arcana": "Arcana Coelestia",                       # (not "ac": that's Acts) "arcana caelestia": "Arcana Coelestia", "secrets of heaven": "Arcana Coelestia",
    "hh": "Heaven and Hell", "dlw": "Divine Love and Wisdom", "dp": "Divine Providence",
    "tcr": "True Christian Religion", "true christianity": "True Christian Religion", "cl": "Conjugial Love",
    "marriage love": "Conjugial Love", "ar": "Apocalypse Revealed", "ae": "Apocalypse Explained",
    "eu": "Earths in the Universe", "other planets": "Earths in the Universe",
    "nj": "The New Jerusalem and its Heavenly Doctrine", "new jerusalem": "The New Jerusalem and its Heavenly Doctrine",
    "lj": "The Last Judgment", "last judgment": "The Last Judgment", "sd": "Spiritual Diary",
    "spiritual experiences": "Spiritual Diary", "wh": "The White Horse", "white horse": "The White Horse",
    "doctrine of the lord": "Doctrine of the Lord", "doctrine of sacred scripture": "Doctrine of the Sacred Scripture",
    "sacred scripture": "Doctrine of the Sacred Scripture", "doctrine of life": "Doctrine of Life",
    "doctrine of faith": "Doctrine of Faith", "brief exposition": "Brief Exposition of the Doctrine of the New Church",
    "soul and body": "Interaction of the Soul and Body", "charity": "Doctrine of Charity",
    # William Blake
    "thel": "The Book of Thel", "book of thel": "The Book of Thel", "mhh": "The Marriage of Heaven and Hell",
    "marriage of heaven and hell": "The Marriage of Heaven and Hell", "songs of innocence": "Songs of Innocence",
    "songs of experience": "Songs of Experience",
    # the Reformation ("Institutes" alone stays Cassian's, as it was before)
    "calvin's institutes": "Institutes of the Christian Religion", "calvins institutes": "Institutes of the Christian Religion",
    "calvin institutes": "Institutes of the Christian Religion", "inst": "Institutes of the Christian Religion",
    "95 theses": "Ninety-Five Theses", "ninety five theses": "Ninety-Five Theses", "theses": "Ninety-Five Theses",
    "heidelberg": "Heidelberg Catechism", "augsburg": "Augsburg Confession", "ac": "Augsburg Confession",
    "ap": "Apology of the Augsburg Confession", "apology of the augsburg confession": "Apology of the Augsburg Confession",
    "smalcald": "Smalcald Articles", "schmalkald articles": "Smalcald Articles",
    "luther's small catechism": "Small Catechism", "luther's large catechism": "Large Catechism",
    "epitome": "Formula of Concord, Epitome", "formula of concord": "Formula of Concord, Epitome",
    "solid declaration": "Formula of Concord, Solid Declaration",
    "power and primacy": "Treatise on the Power and Primacy of the Pope",
    "westminster confession": "Westminster Confession of Faith", "wcf": "Westminster Confession of Faith",
    "shorter catechism": "Westminster Shorter Catechism", "wsc": "Westminster Shorter Catechism",
    "larger catechism": "Westminster Larger Catechism", "wlc": "Westminster Larger Catechism",
    "39 articles": "Thirty-Nine Articles", "thirty nine articles": "Thirty-Nine Articles",
    "articles of religion": "Thirty-Nine Articles", "belgic": "Belgic Confession", "dort": "Canons of Dort",
    "canons of dordt": "Canons of Dort", "scots": "Scots Confession", "second helvetic": "Second Helvetic Confession",
    "1689": "Second London Baptist Confession", "london baptist confession": "Second London Baptist Confession",
    "1689 baptist confession": "Second London Baptist Confession",
    "bondage of the will": "The Bondage of the Will", "christian liberty": "A Treatise on Christian Liberty",
    "freedom of a christian": "A Treatise on Christian Liberty", "babylonian captivity": "The Babylonian Captivity of the Church",
    "to the christian nobility": "An Open Letter to the Christian Nobility", "christian nobility": "An Open Letter to the Christian Nobility",
    "good works": "Treatise on Good Works", "wittenberg sermons": "The Eight Wittenberg Sermons",
    "luther galatians": "Luther on Galatians", "luther's sermons": "Sermons of Martin Luther",
    "table talk": "Table Talk", "relics": "A Treatise on Relics",
    "first blast": "The First Blast of the Trumpet", "knox history": "The History of the Reformation in Scotland",
    "history of the reformation": "The History of the Reformation in Scotland",
    # the medieval and Catholic Reformation classics (scripts/build_catholic_classics.py, 2026-11-10)
    "martyrdom of apollonius": "Acts of Apollonius",
    "apology of apollonius": "Acts of Apollonius",
    "pascal": "Pensées", "pensees": "Pensées", "pascal pensees": "Pensées", "pascal's pensees": "Pensées",
    "trent": "Canons and Decrees of the Council of Trent", "council of trent": "Canons and Decrees of the Council of Trent",
    "canons of trent": "Canons and Decrees of the Council of Trent", "decrees of trent": "Canons and Decrees of the Council of Trent",
    "little flowers": "Little Flowers of St. Francis", "fioretti": "Little Flowers of St. Francis",
    "little flowers of st francis": "Little Flowers of St. Francis", "little flowers of saint francis": "Little Flowers of St. Francis",
    "stigmata": "Considerations on the Holy Stigmata", "friar juniper": "Life of Friar Juniper",
     "friar giles": "Sayings of Friar Giles", "brother giles": "Sayings of Friar Giles",
    "writings of st francis": "Writings of St. Francis", "writings of saint francis": "Writings of St. Francis",
    "francis of assisi": "Writings of St. Francis", "st francis": "Writings of St. Francis",
    "dark night": "Dark Night of the Soul", "dark night of the soul": "Dark Night of the Soul",
    "ascent": "Ascent of Mount Carmel", "ascent of carmel": "Ascent of Mount Carmel",
    "interior castle": "Interior Castle", "mansions": "Interior Castle",
    "life of teresa": "Life of St. Teresa", "teresa": "Life of St. Teresa", "teresa of avila": "Life of St. Teresa",
    "life of st teresa": "Life of St. Teresa", "life of saint teresa": "Life of St. Teresa",
    "devout life": "Introduction to the Devout Life", "philothea": "Introduction to the Devout Life",
    "francis de sales": "Introduction to the Devout Life", "de sales": "Introduction to the Devout Life",
    "spiritual exercises": "Spiritual Exercises", "ignatius": "Spiritual Exercises",
    "ignatius of loyola": "Spiritual Exercises", "catherine": "Dialogue of Catherine of Siena",
    "catherine of siena": "Dialogue of Catherine of Siena", "dialogue of catherine": "Dialogue of Catherine of Siena",
    "eckhart": "Sermons of Meister Eckhart", "meister eckhart": "Sermons of Meister Eckhart",
    "bonaventure": "The Mind's Road to God", "itinerarium": "The Mind's Road to God", "minds road": "The Mind's Road to God",
    "mind's road": "The Mind's Road to God", "mind's road to god": "The Mind's Road to God",
    "bernard": "On Loving God", "de diligendo deo": "On Loving God", "on the love of god": "On Loving God",
    "proslogion": "Proslogium", "monologion": "Monologium", "gaunilo": "In Behalf of the Fool",
    "pro insipiente": "In Behalf of the Fool", "reply to gaunilo": "Anselm's Apologetic", "anselm": "Proslogium",
    "latimer": "Sermons of Hugh Latimer", "herbert": "The Temple", "the temple herbert": "The Temple",
    "andrewes": "Private Devotions of Lancelot Andrewes", "serious call": "A Serious Call to a Devout and Holy Life",
    "wesley": "Sermons of John Wesley", "wesley's sermons": "Sermons of John Wesley", "wesley sermons": "Sermons of John Wesley",
    "wesley's journal": "The Journal of John Wesley", "wesley journal": "The Journal of John Wesley",
    "christian perfection": "A Plain Account of Christian Perfection",
    "hooker": "Laws of Ecclesiastical Polity", "ecclesiastical polity": "Laws of Ecclesiastical Polity",
    "of the laws of ecclesiastical polity": "Laws of Ecclesiastical Polity",
    "homilies": "The Book of Homilies, First Book", "book of homilies": "The Book of Homilies, First Book",
    "first book of homilies": "The Book of Homilies, First Book", "cranmer's homilies": "The Book of Homilies, First Book",
    "cranmers homilies": "The Book of Homilies, First Book", "second book of homilies": "The Book of Homilies, Second Book",
    "homilies 2": "The Book of Homilies, Second Book", "bonner": "Bonner's Homilies", "bonners homilies": "Bonner's Homilies",
    "donne": "Donne's LXXX Sermons", "lxxx sermons": "Donne's LXXX Sermons", "donne's sermons": "Donne's LXXX Sermons",
    "fifty sermons": "Donne's Fifty Sermons", "xxvi sermons": "Donne's XXVI Sermons", "holy sonnets": "Holy Sonnets",
    "donne holy sonnets": "Holy Sonnets",
    # John Bunyan
    "pilgrims progress": "Pilgrim's Progress", "pilgrim's progress part one": "Pilgrim's Progress",
    "pilgrim's progress part two": "Pilgrim's Progress, Part Two", "pilgrim's progress part 2": "Pilgrim's Progress, Part Two",
    "pilgrims progress part two": "Pilgrim's Progress, Part Two", "pilgrims progress part 2": "Pilgrim's Progress, Part Two",
    "pilgrim's progress 2": "Pilgrim's Progress, Part Two", "christiana": "Pilgrim's Progress, Part Two",
    # John Milton
    "pl": "Paradise Lost", "paradise regain'd": "Paradise Regained", "pr": "Paradise Regained",
    "samson": "Samson Agonistes", "sa": "Samson Agonistes",
    # Kitáb-i-Aqdas
    "kitab-i-aqdas": "Kitab-i-Aqdas",
    "kitab i aqdas": "Kitab-i-Aqdas",
    "aqdas": "Kitab-i-Aqdas",
    "kitab": "Kitab-i-Aqdas",
    "most holy book": "Kitab-i-Aqdas",
    # Hidden Words
    "hidden words arabic": "The Hidden Words (Arabic)",
    "the hidden words arabic": "The Hidden Words (Arabic)",
    "hidden words (arabic)": "The Hidden Words (Arabic)",
    "hidden words persian": "The Hidden Words (Persian)",
    "the hidden words persian": "The Hidden Words (Persian)",
    "hidden words (persian)": "The Hidden Words (Persian)",
    "hidden words": "The Hidden Words (Arabic)",
    # Gleanings
    "gleanings": "Gleanings from the Writings of Baha'u'llah",
    "gleanings from the writings of bahaullah": "Gleanings from the Writings of Baha'u'llah",
    "gwb": "Gleanings from the Writings of Baha'u'llah",
    # Prayers and Meditations
    "prayers and meditations": "Prayers and Meditations",
    "prayers and meditations by bahaullah": "Prayers and Meditations",
    "pm": "Prayers and Meditations",
    # Some Answered Questions
    "some answered questions": "Some Answered Questions",
    "answered questions": "Some Answered Questions",
    "saq": "Some Answered Questions",
    # the rest of the Bahá'í writings (scripts/build_bahai.py), by their usual names and abbreviations
    "selections from the writings of the bab": "Selections from the Writings of the Bab",
    "writings of the bab": "Selections from the Writings of the Bab", "swb": "Selections from the Writings of the Bab",
    "selections bab": "Selections from the Writings of the Bab",
    "persian bayan": "Persian Bayan", "bayan": "Persian Bayan", "bayan-i-farsi": "Persian Bayan",
    "bayan i farsi": "Persian Bayan", "the persian bayan": "Persian Bayan",
    "god passes by": "God Passes By", "gpb": "God Passes By",
    "advent of divine justice": "The Advent of Divine Justice", "the advent of divine justice": "The Advent of Divine Justice",
    "adj": "The Advent of Divine Justice",
    "promised day is come": "The Promised Day Is Come", "the promised day is come": "The Promised Day Is Come",
    "pdc": "The Promised Day Is Come",
    "world order of bahaullah": "The World Order of Baha'u'llah", "world order of baha'u'llah": "The World Order of Baha'u'llah",
    "the world order of bahaullah": "The World Order of Baha'u'llah", "wob": "The World Order of Baha'u'llah",
    "bahai administration": "Baha'i Administration", "baha'i administration": "Baha'i Administration",
    "ba": "Baha'i Administration",
    "citadel of faith": "Citadel of Faith", "cf": "Citadel of Faith",
    "decisive hour": "The Decisive Hour", "the decisive hour": "The Decisive Hour",
    "questions and answers": "Questions and Answers (Aqdas)", "q&a": "Questions and Answers (Aqdas)",
    "aqdas questions and answers": "Questions and Answers (Aqdas)", "qa": "Questions and Answers (Aqdas)",
    "questions and answers (aqdas)": "Questions and Answers (Aqdas)", "the bab": "Selections from the Writings of the Bab",
    "call of the divine beloved": "Call of the Divine Beloved", "cdb": "Call of the Divine Beloved",
    "seven valleys": "Call of the Divine Beloved", "four valleys": "Call of the Divine Beloved",
    "gems of divine mysteries": "Gems of Divine Mysteries", "gdm": "Gems of Divine Mysteries",
    "javahirul asrar": "Gems of Divine Mysteries",
    "summons of the lord of hosts": "Summons of the Lord of Hosts", "summons": "Summons of the Lord of Hosts",
    "slh": "Summons of the Lord of Hosts", "suriy-i-haykal": "Summons of the Lord of Hosts",
    "suriy i haykal": "Summons of the Lord of Hosts", "surih of the temple": "Summons of the Lord of Hosts",
    "tablets of bahaullah": "Tablets of Baha'u'llah", "tablets of baha'u'llah": "Tablets of Baha'u'llah",
    "tb": "Tablets of Baha'u'llah",
    "tabernacle of unity": "Tabernacle of Unity", "tu": "Tabernacle of Unity",
    "days of remembrance": "Days of Remembrance", "dor": "Days of Remembrance",
    "additional tablets of bahaullah": "Additional Tablets of Baha'u'llah",
    "additional tablets of baha'u'llah": "Additional Tablets of Baha'u'llah",
    "additional prayers of bahaullah": "Additional Prayers of Baha'u'llah",
    "additional prayers of baha'u'llah": "Additional Prayers of Baha'u'llah",
    "selections from the writings of abdul-baha": "Selections from the Writings of Abdu'l-Baha",
    "selections from the writings of abdu'l-baha": "Selections from the Writings of Abdu'l-Baha",
    "selections from the writings of abdul baha": "Selections from the Writings of Abdu'l-Baha",
    "swab": "Selections from the Writings of Abdu'l-Baha",
    "secret of divine civilization": "Secret of Divine Civilization", "sdc": "Secret of Divine Civilization",
    "the secret of divine civilization": "Secret of Divine Civilization",
    "a travelers narrative": "A Traveler's Narrative", "travelers narrative": "A Traveler's Narrative",
    "traveller's narrative": "A Traveler's Narrative", "traveler's narrative": "A Traveler's Narrative",
    "memorials of the faithful": "Memorials of the Faithful", "mf": "Memorials of the Faithful",
    "light of the world": "Light of the World", "lw": "Light of the World",
    "tablets of the divine plan": "Tablets of the Divine Plan", "tdp": "Tablets of the Divine Plan",
    "tablets to the hague": "Tablets to The Hague", "tablet to the hague": "Tablets to The Hague",
    "tablet to auguste forel": "Tablet to Auguste Forel", "tablet to forel": "Tablet to Auguste Forel",
    "will and testament of abdul-baha": "Will and Testament of Abdu'l-Baha",
    "will and testament of abdu'l-baha": "Will and Testament of Abdu'l-Baha",
    "will and testament": "Will and Testament of Abdu'l-Baha", "wt": "Will and Testament of Abdu'l-Baha",
    "additional tablets of abdul-baha": "Additional Tablets of Abdu'l-Baha",
    "additional tablets of abdu'l-baha": "Additional Tablets of Abdu'l-Baha",
    "additional prayers of abdul-baha": "Additional Prayers of Abdu'l-Baha",
    "additional prayers of abdu'l-baha": "Additional Prayers of Abdu'l-Baha",
    "paris talks": "Paris Talks", "pt": "Paris Talks",
    "promulgation of universal peace": "Promulgation of Universal Peace",
    "the promulgation of universal peace": "Promulgation of Universal Peace", "pup": "Promulgation of Universal Peace",
    "promulgation": "Promulgation of Universal Peace",
    "twelve table talks": "Twelve Table Talks",            # (not "table talks": Luther's Table Talk has it)
    "bahai prayers": "Baha'i Prayers", "baha'i prayers": "Baha'i Prayers", "bahá'í prayers": "Baha'i Prayers",
    # Kitáb-i-Íqán
    "kitab-i-iqan": "Kitab-i-Iqan",
    "kitab i iqan": "Kitab-i-Iqan",
    "iqan": "Kitab-i-Iqan",
    "book of certitude": "Kitab-i-Iqan",
    # Epistle to the Son of the Wolf
    "epistle to the son of the wolf": "Epistle to the Son of the Wolf",
    "son of the wolf": "Epistle to the Son of the Wolf",
    "esw": "Epistle to the Son of the Wolf",
    # Dead Sea Scrolls sectarian texts (Open Dead Sea machine-draft translations)
    "hodayot": "Hodayot",
    "thanksgiving hymns": "Hodayot",
    "thanksgiving scroll": "Hodayot",
    "1qha": "Hodayot",
    "damascus document": "Damascus Document",
    "cd": "Damascus Document",
    "community rule": "Community Rule",
    "manual of discipline": "Community Rule",
    "1qs": "Community Rule",
    "war scroll": "War Scroll",
    "1qm": "War Scroll",
    "pesher habakkuk": "Pesher Habakkuk",
    "habakkuk commentary": "Pesher Habakkuk",
    "1qphab": "Pesher Habakkuk",
    "rule of the congregation": "Rule of the Congregation",
    "1qsa": "Rule of the Congregation",
    "rule of blessings": "Rule of Blessings",
    "1qsb": "Rule of Blessings",
    # Ginza Rba
    "ginza rba": "Ginza Rba",
    "ginza": "Ginza Rba",
    "ginza rba - the canonical prayerbook of the mandaeans": "Ginza Rba",
    "mandaean prayerbook": "Ginza Rba",
    "ginza rabba": "Ginza Rba",
    # Mandaean Book of John
    "mandaean book of john": "Book of John",
    "mjohn": "Book of John",
    "mandaean john": "Book of John",
    "drasha d-yahya": "Book of John",
    "drasha dyahya": "Book of John",
    # Hymns of Proclus
    "proclus": "Proclus",
    "hymns of proclus": "Proclus",
    "proclus hymns": "Proclus",
    # Aeneid
    "aeneid": "Aeneid",
    "the aeneid": "Aeneid",
    "virgil": "Aeneid",
    "vergil": "Aeneid",
    # Plato dialogues
    "euthyphro": "Euthyphro",
    "apology": "Apology",
    "apology of socrates": "Apology",
    "crito": "Crito",
    "phaedo": "Phaedo",
    "cratylus": "Cratylus",
    "theaetetus": "Theaetetus",
    "sophist": "Sophist",
    "statesman": "Statesman",
    "politicus": "Statesman",
    "parmenides": "Parmenides",
    "philebus": "Philebus",
    "symposium": "Symposium",
    "phaedrus": "Phaedrus",
    "alcibiades i": "Alcibiades I",
    "alcibiades 1": "Alcibiades I",
    "first alcibiades": "Alcibiades I",
    "alcibiades ii": "Alcibiades II",
    "alcibiades 2": "Alcibiades II",
    "second alcibiades": "Alcibiades II",
    "hipparchus": "Hipparchus",
    "rival lovers": "Rival Lovers",
    "theages": "Theages",
    "charmides": "Charmides",
    "laches": "Laches",
    "lysis": "Lysis",
    "euthydemus": "Euthydemus",
    "protagoras": "Protagoras",
    "gorgias": "Gorgias",
    "meno": "Meno",
    "greater hippias": "Greater Hippias",
    "hippias major": "Greater Hippias",
    "lesser hippias": "Lesser Hippias",
    "hippias minor": "Lesser Hippias",
    "ion": "Ion",
    "menexenus": "Menexenus",
    "cleitophon": "Cleitophon",
    "clitophon": "Cleitophon",
    "republic": "Republic",
    "the republic": "Republic",
    "timaeus": "Timaeus",
    "critias": "Critias",
    "minos": "Minos",
    "laws": "Laws",
    "the laws": "Laws",
    "epinomis": "Epinomis",
    "letters": "Letters",
    "platonic letters": "Letters",
    "axiochus": "Axiochus",
    "eryxias": "Eryxias",
    # ── Homer ──────────────────────────────────────────────────────────────────
    "iliad": "Iliad",
    "homer iliad": "Iliad",
    "odyssey": "Odyssey",
    "homer odyssey": "Odyssey",
    # ── Aristotle ──────────────────────────────────────────────────────────────
    "aristotle": "Nicomachean Ethics",  # default to most famous
    "nicomachean ethics": "Nicomachean Ethics",
    "nic eth": "Nicomachean Ethics",
    "en": "Nicomachean Ethics",
    "eudemian ethics": "Eudemian Ethics",
    "eud eth": "Eudemian Ethics",
    "ee": "Eudemian Ethics",
    "metaphysics": "Metaphysics",
    "met": "Metaphysics",
    "physics": "Physics",
    "phys": "Physics",
    "on the soul": "On the Soul",
    "de anima": "On the Soul",
    "politics": "Politics",
    "aristotle politics": "Politics",      # ("pol" is Polycarp, as in "Pol Phil 2:1")
    "rhetoric": "Rhetoric",
    "rhet": "Rhetoric",
    "poetics": "Poetics",
    "economics": "Economics",
    "categories": "Categories",
    "cat": "Categories",
    "on interpretation": "On Interpretation",
    "de int": "On Interpretation",
    "prior analytics": "Prior Analytics",
    "posterior analytics": "Posterior Analytics",
    "topics": "Topics",
    "on the heavens": "On the Heavens",
    "de caelo": "On the Heavens",
    "meteorology": "Meteorology",
    "on generation and corruption": "On Generation and Corruption",
    "history of animals": "History of Animals",
    "on the parts of animals": "On the Parts of Animals",
    "on the generation of animals": "On the Generation of Animals",
    "on memory": "On Memory and Reminiscence",
    "on memory and reminiscence": "On Memory and Reminiscence",
    "on dreams": "On Dreams",
    "on sleep": "On Sleep and Sleeplessness",
    "on prophesying by dreams": "On Prophesying by Dreams",
    "on sense": "On Sense and the Sensible",
    "on the motion of animals": "On the Motion of Animals",
    "on the gait of animals": "On the Gait of Animals",
    "athenian constitution": "Athenian Constitution",
    "ath const": "Athenian Constitution",
    "on longevity": "On Longevity and Shortness of Life",
    "on youth": "On Youth, Old Age, Life and Death",
    "on sophistical refutations": "On Sophistical Refutations",
    # ── Plotinus ───────────────────────────────────────────────────────────────
    "plotinus": "Enneads",
    "enneads": "Enneads",
    "rig veda": "Rig Veda", "rigveda": "Rig Veda", "rig": "Rig Veda",
    "yajur veda": "Yajur Veda", "yajurveda": "Yajur Veda", "yajur": "Yajur Veda",
    "sama veda": "Sama Veda", "samaveda": "Sama Veda", "sama": "Sama Veda",
    "2 enoch": "2 Enoch", "secrets of enoch": "2 Enoch", "book of the secrets of enoch": "2 Enoch",
    "slavonic enoch": "2 Enoch", "ii enoch": "2 Enoch",
    # (a machine translation of the Hebrew, Vatican MS Ebr. 228: scripts/build_3enoch.py)
    "3 enoch": "3 Enoch", "3enoch": "3 Enoch", "iii enoch": "3 Enoch", "hebrew enoch": "3 Enoch",
    "hebrew book of enoch": "3 Enoch", "sefer hekhalot": "3 Enoch", "sefer heikhalot": "3 Enoch",
    "sepher hekhaloth": "3 Enoch", "book of palaces": "3 Enoch", "metatron": "3 Enoch",
    # (the same manuscript's next three pieces: scripts/build_hekhalot.py)
    "heikhalot rabbati": "Hekhalot Rabbati", "hekhaloth rabbati": "Hekhalot Rabbati",
    "hekhalot rabbathi": "Hekhalot Rabbati", "greater hekhalot": "Hekhalot Rabbati",
    "greater palaces": "Hekhalot Rabbati", "the greater palaces": "Hekhalot Rabbati",
    "sar ha-torah": "Sar Torah", "sar hatorah": "Sar Torah", "prince of the torah": "Sar Torah",
    "rabbi nehuniah": "Chapter of Rabbi Nehuniah", "nehuniah": "Chapter of Rabbi Nehuniah",
    "chapter of rabbi nehuniah ben ha-kanah": "Chapter of Rabbi Nehuniah",
    "protevangelium": "The Protevangelium of James", "protoevangelium": "The Protevangelium of James",
    "protevangelium of james": "The Protevangelium of James", "gospel of james": "The Protevangelium of James",
    "infancy gospel of james": "The Protevangelium of James",
    "pseudo-matthew": "The Gospel of Pseudo-Matthew", "gospel of pseudo-matthew": "The Gospel of Pseudo-Matthew",
    "nativity of mary": "The Gospel of the Nativity of Mary",
    "joseph the carpenter": "The History of Joseph the Carpenter",
    "history of joseph the carpenter": "The History of Joseph the Carpenter",
    "infancy gospel of thomas": "Gospel of Thomas: First Greek Form", "infancy thomas": "Gospel of Thomas: First Greek Form",
    "arabic infancy gospel": "The Arabic Gospel of the Infancy of the Saviour",
    "history of the blessed virgin mary": "History of the Blessed Virgin Mary", "history of the virgin": "History of the Blessed Virgin Mary",
    "history of the virgin mary": "History of the Blessed Virgin Mary", "syriac history of the virgin": "History of the Blessed Virgin Mary",
    "hist virg": "History of the Blessed Virgin Mary", "budge history of the virgin": "History of the Blessed Virgin Mary",
    "acts of pilate": "Acts of Pilate: First Greek Form", "gospel of nicodemus": "Acts of Pilate: First Greek Form",
    "nicodemus": "Acts of Pilate: First Greek Form",
    "descent into hell": "Descent of Christ into Hell: Greek Form",
    "acts of paul and thecla": "Acts of Paul and Thecla", "paul and thecla": "Acts of Paul and Thecla",
    "thecla": "Acts of Paul and Thecla",
    "acts of thomas": "Acts of Thomas", "acts of philip": "The Acts of Philip",    # (James's whole text, not ANF's)
    "2 baruch": "2 Baruch", "ii baruch": "2 Baruch", "syriac apocalypse of baruch": "2 Baruch",
    "syriac baruch": "2 Baruch", "apocalypse of baruch": "2 Baruch", "3 baruch": "3 Baruch", "iii baruch": "3 Baruch",
    "greek apocalypse of baruch": "3 Baruch", "greek baruch": "3 Baruch",
    "biblical antiquities": "Biblical Antiquities", "pseudo-philo": "Biblical Antiquities", "pseudo philo": "Biblical Antiquities",
    "liber antiquitatum biblicarum": "Biblical Antiquities", "biblical antiquities of philo": "Biblical Antiquities",
    "1 meqabyan": "1 Meqabyan", "2 meqabyan": "2 Meqabyan", "3 meqabyan": "3 Meqabyan", "meqabyan": "1 Meqabyan",
    "i meqabyan": "1 Meqabyan", "ii meqabyan": "2 Meqabyan", "iii meqabyan": "3 Meqabyan",
    "1 ethiopian maccabees": "1 Meqabyan", "2 ethiopian maccabees": "2 Meqabyan", "3 ethiopian maccabees": "3 Meqabyan",
    "1 makabian": "1 Meqabyan", "2 makabian": "2 Meqabyan", "3 makabian": "3 Meqabyan",
    "4 baruch": "4 Baruch", "iv baruch": "4 Baruch", "paraleipomena jeremiou": "4 Baruch",
    "paralipomena of jeremiah": "4 Baruch", "rest of the words of baruch": "4 Baruch",
    "jasher": "Book of Jasher", "book of jasher": "Book of Jasher", "sefer hayashar": "Book of Jasher",
    "sefer ha-yashar": "Book of Jasher", "georgian book of adam": "Georgian Book of Adam", "book of adam": "Georgian Book of Adam",
    "slavonic life of adam and eve": "Slavonic Life of Adam and Eve", "slavonic adam and eve": "Slavonic Life of Adam and Eve",
    "slavonic vita adae": "Slavonic Life of Adam and Eve", "slavonic adam": "Slavonic Life of Adam and Eve",
    "words of gad the seer": "Words of Gad the Seer", "gad the seer": "Words of Gad the Seer",
    "words of gad": "Words of Gad the Seer",
    "joseph and aseneth": "Joseph and Aseneth", "joseph and asenath": "Joseph and Aseneth", "aseneth": "Joseph and Aseneth",
    "asenath": "Joseph and Aseneth", "joseph & aseneth": "Joseph and Aseneth",
    "longer asenath": "Joseph and Asenath (Longer Text)", "asenath longer": "Joseph and Asenath (Longer Text)",
    "brooks asenath": "Joseph and Asenath (Longer Text)", "joseph and asenath longer": "Joseph and Asenath (Longer Text)",
    "apocalypse of abraham": "Apocalypse of Abraham", "revelation of abraham": "Apocalypse of Abraham",
    "testament of job": "Testament of Job", "lives of the prophets": "Lives of the Prophets",
    "vitae prophetarum": "Lives of the Prophets", "apocalypse of zephaniah": "Apocalypse of Zephaniah",
    "apocalypse of sophonias": "Apocalypse of Zephaniah", "apocalypse of elijah": "Apocalypse of Elijah",
    "apocalypse of elias": "Apocalypse of Elijah", "coptic apocalypse of elijah": "Apocalypse of Elijah",
    "kebra nagast": "Kebra Nagast", "kebra negast": "Kebra Nagast", "kebra negest": "Kebra Nagast",
    "glory of kings": "Kebra Nagast", "the glory of kings": "Kebra Nagast",
    "cave of treasures": "Cave of Treasures", "the cave of treasures": "Cave of Treasures",
    "book of the cave of treasures": "Cave of Treasures", "mearath gazze": "Cave of Treasures",
    "book of the bee": "Book of the Bee", "the book of the bee": "Book of the Bee",
    "epistle of the apostles": "Epistle of the Apostles", "epistula apostolorum": "Epistle of the Apostles",
    "laodiceans": "Epistle to the Laodiceans", "epistle to the laodiceans": "Epistle to the Laodiceans",
    "paul and seneca": "Correspondence of Paul and Seneca", "letters of paul and seneca": "Correspondence of Paul and Seneca",
    "gospel of marcion": "Gospel of Marcion", "marcion's gospel": "Gospel of Marcion", "marcions gospel": "Gospel of Marcion",
    "marcion gospel": "Gospel of Marcion", "evangelion": "Gospel of Marcion", "gospel of the lord": "Gospel of Marcion",
    "gospel of the hebrews": "Gospel according to the Hebrews", "gospel according to the hebrews": "Gospel according to the Hebrews",
    "hebrews gospel": "Gospel according to the Hebrews", "gospel of the nazoreans": "Gospel of the Nazoreans",
    "gospel of the nazarenes": "Gospel of the Nazoreans", "nazoreans": "Gospel of the Nazoreans",
    "gospel of the ebionites": "Gospel of the Ebionites", "ebionites": "Gospel of the Ebionites",
    "gospel of the egyptians": "Gospel according to the Egyptians", "gospel according to the egyptians": "Gospel according to the Egyptians",
    "egerton gospel": "Egerton Gospel", "egerton": "Egerton Gospel", "papyrus egerton 2": "Egerton Gospel",
    "oxyrhynchus 840": "Oxyrhynchus Gospel 840", "p. oxy. 840": "Oxyrhynchus Gospel 840", "poxy 840": "Oxyrhynchus Gospel 840",
    "oxyrhynchus 1224": "Oxyrhynchus Gospel 1224", "p. oxy. 1224": "Oxyrhynchus Gospel 1224", "poxy 1224": "Oxyrhynchus Gospel 1224",
    "fayoum fragment": "Fayoum Gospel Fragment", "fayyum fragment": "Fayoum Gospel Fragment", "fayoum": "Fayoum Gospel Fragment",
    "fayyum": "Fayoum Gospel Fragment", "preaching of peter": "Preaching of Peter", "kerygma petrou": "Preaching of Peter",
    "muratorian canon": "Muratorian Canon", "muratorian fragment": "Muratorian Canon", "muratorian": "Muratorian Canon",
    "canon muratorianus": "Muratorian Canon", "marcionite prologues": "Marcionite Prologues",
    "testament of our lord": "Testament of Our Lord", "testamentum domini": "Testament of Our Lord",
    "testament of our lord jesus christ": "Testament of Our Lord", "test dom": "Testament of Our Lord",
    "gelasian decree": "Gelasian Decree", "decretum gelasianum": "Gelasian Decree", "decree of gelasius": "Gelasian Decree",
    "the gelasian decree": "Gelasian Decree", "decr gel": "Gelasian Decree",
    "anti-marcionite prologues": "Anti-Marcionite Prologues", "anti marcionite prologues": "Anti-Marcionite Prologues",
    "abercius": "Inscription of Abercius", "inscription of abercius": "Inscription of Abercius",
    "epitaph of abercius": "Inscription of Abercius", "scillitan martyrs": "Passion of the Scillitan Martyrs",
    "acts of the scillitan martyrs": "Passion of the Scillitan Martyrs", "scillitans": "Passion of the Scillitan Martyrs",
    "passion of the scillitan martyrs": "Passion of the Scillitan Martyrs",
    "apocalypse of sedrach": "The Apocalypse of Sedrach", "sedrach": "The Apocalypse of Sedrach",
    "history of the rechabites": "The Narrative of Zosimus", "rechabites": "The Narrative of Zosimus",
    "acts of judas thomas": "Acts of Thomas", "hymn of the pearl": "Acts of Thomas", "hymn of the soul": "Acts of Thomas",
    "acts of john": "Acts of John", "virtues of john": "Virtues of John", "virtutes iohannis": "Virtues of John",
    "acts of andrew": "Acts of Andrew", "acts of paul": "Acts of Paul", "martyrdom of paul": "Acts of Paul",
    "third corinthians": "Third Corinthians", "3 corinthians": "Third Corinthians", "iii corinthians": "Third Corinthians",
    "3 cor": "Third Corinthians", "acts of peter": "Acts of Peter", "vercelli acts": "Acts of Peter",
    "peters daughter": "Acts of Peter: Peter's Daughter", "peter's daughter": "Acts of Peter: Peter's Daughter",
    "questions of bartholomew": "Questions of Bartholomew", "gospel of bartholomew": "Questions of Bartholomew",
    "apocalypse of thomas": "Apocalypse of Thomas", "revelation of thomas": "Apocalypse of Thomas",
    "ethiopic apocalypse of peter": "Ethiopic Apocalypse of Peter", "ethiopic peter": "Ethiopic Apocalypse of Peter",
    "letter to theodore": "Letter to Theodore", "secret mark": "Letter to Theodore",
    "secret gospel of mark": "Letter to Theodore", "mar saba letter": "Letter to Theodore",
    "acts of barnabas": "The Acts of Barnabas",
    "apocalypse of paul": "Revelation of Paul", "revelation of paul": "Revelation of Paul",
    "revelation of moses": "Revelation of Moses",     # (Charles's "Apocalypse of Moses" is a separate book)
    "works and days": "Works and Days", "erga": "Works and Days", "op": "Works and Days",
    "shield of heracles": "Shield of Heracles", "shield": "Shield of Heracles",
    "meditations": "Meditations", "marcus aurelius": "Meditations", "med": "Meditations",
    "enchiridion of epictetus": "Enchiridion of Epictetus", "epictetus": "Enchiridion of Epictetus",   # ("enchiridion" is Augustine's)
    "imitation of christ": "Imitation of Christ", "imitation": "Imitation of Christ",
    "a kempis": "Imitation of Christ", "kempis": "Imitation of Christ",
    "rule of benedict": "Rule of Benedict", "rule of st benedict": "Rule of Benedict",
    "rule of saint benedict": "Rule of Benedict", "benedict": "Rule of Benedict", "rb": "Rule of Benedict",
    "inferno": "Inferno", "inf": "Inferno", "purgatorio": "Purgatorio", "purgatory": "Purgatorio",
    "purg": "Purgatorio", "paradiso": "Paradiso", "paradise": "Paradiso",
    "bhagavad gita": "Bhagavad Gita", "gita": "Bhagavad Gita", "bg": "Bhagavad Gita",
    "bhagavadgita": "Bhagavad Gita", "geeta": "Bhagavad Gita", "bhagavad geeta": "Bhagavad Gita",
    # ("Isa" alone is Isaiah)
    "isa upanishad": "Isa Upanishad", "isha upanishad": "Isa Upanishad", "isavasya": "Isa Upanishad",
    "isha": "Isa Upanishad",
    "katha upanishad": "Katha Upanishad", "katha": "Katha Upanishad", "kathopanishad": "Katha Upanishad",
    "kena upanishad": "Kena Upanishad", "kena": "Kena Upanishad",
    "dhammapada": "Dhammapada", "dhp": "Dhammapada",
    "diamond sutra": "Diamond Sutra", "vajracchedika": "Diamond Sutra",
    "gospel of thomas": "Gospel of Thomas", "gthom": "Gospel of Thomas", "coptic thomas": "Gospel of Thomas",
    "thomas": "Gospel of Thomas",
    "apocryphon of john": "The Secret Book of John", "secret book of john": "The Secret Book of John",
    "secret revelation of john": "The Secret Book of John", "apocjn": "The Secret Book of John",
    "the secret book of john": "The Secret Book of John",
    "gospel of truth": "The Gospel of Truth", "the gospel of truth": "The Gospel of Truth", "evangelium veritatis": "The Gospel of Truth",
    "gospel of philip": "The Gospel of Philip", "the gospel of philip": "The Gospel of Philip", "gphil": "The Gospel of Philip",
    "first apocalypse of james": "The First Apocalypse of James", "1 apocalypse of james": "The First Apocalypse of James",
    "the first apocalypse of james": "The First Apocalypse of James", "1 apoc james": "The First Apocalypse of James",
    "pistis sophia": "Pistis Sophia", "faith wisdom": "Pistis Sophia", "askew codex": "Pistis Sophia",
    "manichaean hymns": "Manichaean Hymns and Fragments", "manichaean hymns and fragments": "Manichaean Hymns and Fragments",
    "turfan hymns": "Manichaean Hymns and Fragments", "manichaean fragments": "Manichaean Hymns and Fragments",
    "mani's parables": "Manichaean Hymns and Fragments", "kephalaia": "Manichaean Hymns and Fragments",
    "mandaean prayers": "Mandaean Prayers", "mandaean hymns": "Mandaean Prayers",
    "valentinus": "Fragments of Valentinus", "fragments of valentinus": "Fragments of Valentinus",
    "summer harvest": "Fragments of Valentinus", "heracleon": "Fragments of Heracleon",
    "fragments of heracleon": "Fragments of Heracleon", "ptolemy on john": "Ptolemy's Commentary on John",
    "ptolemys commentary on john": "Ptolemy's Commentary on John", "secret supper": "The Secret Supper",
    "the secret supper": "The Secret Supper", "interrogatio iohannis": "The Secret Supper",
    "interrogatio johannis": "The Secret Supper", "questions of john": "The Secret Supper",
    "book of the two principles": "Book of the Two Principles", "two principles": "Book of the Two Principles",
    "cathar ritual": "Cathar Ritual", "lyon ritual": "Cathar Ritual",
    "haran gawaita": "Haran Gawaita", "haran gawaitha": "Haran Gawaita",
    "hypostasis of the archons": "The Substance of the Archons", "reality of the rulers": "The Substance of the Archons",
    "holy book of the great invisible spirit": "The Sacred Book of the Great Unseen Spirit",
    "concept of our great power": "The Idea of Our Great Power", "authoritative teaching": "The Authentic Logos",
    "gospel of mary": "Gospel of Mary", "gospel of mary magdalene": "Gospel of Mary", "gmary": "Gospel of Mary",
    "untitled text": "Untitled Text of the Bruce Codex", "bruce codex": "Untitled Text of the Bruce Codex",
    "untitled text of the bruce codex": "Untitled Text of the Bruce Codex",
    "first book of ieou": "First Book of Ieou", "1 ieou": "First Book of Ieou", "books of jeu": "First Book of Ieou",
    "first book of jeu": "First Book of Ieou", "1 jeu": "First Book of Ieou", "ieou": "First Book of Ieou",
    "letter to flora": "Ptolemy's Letter to Flora", "ptolemy to flora": "Ptolemy's Letter to Flora",
    "ptolemys letter to flora": "Ptolemy's Letter to Flora", "flora": "Ptolemy's Letter to Flora",
    "basilides": "Fragments of Basilides", "fragments of basilides": "Fragments of Basilides",
    "epiphanes": "Epiphanes, On Righteousness", "on righteousness": "Epiphanes, On Righteousness",
    "naassene psalm": "The Naassene Psalm", "naassene hymn": "The Naassene Psalm",
    "excerpts from theodotus": "Excerpts from Theodotus", "excerpta ex theodoto": "Excerpts from Theodotus",
    "excerpts of theodotus": "Excerpts from Theodotus", "theodotus": "Excerpts from Theodotus",
    "enuma elish": "Enuma Elish", "enuma": "Enuma Elish", "enuma elis": "Enuma Elish",
    "seven tablets of creation": "Enuma Elish",
    "sutta nipata": "Sutta Nipata", "suttanipata": "Sutta Nipata", "snp": "Sutta Nipata",
    "sutta-nipata": "Sutta Nipata",
    "first book of adam and eve": "First Book of Adam and Eve", "1 adam and eve": "First Book of Adam and Eve",
    "conflict of adam and eve": "First Book of Adam and Eve",
    "second book of adam and eve": "Second Book of Adam and Eve", "2 adam and eve": "Second Book of Adam and Eve",
    "odes of solomon": "Odes of Solomon",   # ("odes" is the Septuagint book) "ode of solomon": "Odes of Solomon",
    "tao te ching": "Tao Te Ching", "daodejing": "Tao Te Ching", "dao de jing": "Tao Te Ching",
    "tao teh king": "Tao Te Ching", "ttc": "Tao Te Ching", "laozi": "Tao Te Ching", "lao tzu": "Tao Te Ching",
    "analects": "Analects", "lunyu": "Analects", "confucius": "Analects",
    "divan of hafiz": "Divan of Hafiz", "hafiz": "Divan of Hafiz", "hafez": "Divan of Hafiz",
    "divan": "Divan of Hafiz", "diwan": "Divan of Hafiz",
    "alchemy of happiness": "Alchemy of Happiness", "kimiya-yi saadat": "Alchemy of Happiness",
    "kimiya": "Alchemy of Happiness", "niche for lights": "Niche for Lights", "mishkat al-anwar": "Niche for Lights",
    "mishkat": "Niche for Lights", "niche of lights": "Niche for Lights",
    "bird parliament": "Bird Parliament", "conference of the birds": "Bird Parliament",
    "mantiq al-tayr": "Bird Parliament", "bustan": "Bustan", "bostan": "Bustan", "the orchard": "Bustan",
    "gospel of barnabas": "Gospel of Barnabas", "barnabas gospel": "Gospel of Barnabas",
    "kashf al-mahjub": "Kashf al-Mahjub", "kashf al mahjub": "Kashf al-Mahjub", "kashf": "Kashf al-Mahjub",
    "revelation of the mystery": "Kashf al-Mahjub", "unveiling of the veiled": "Kashf al-Mahjub",
    "hujwiri": "Kashf al-Mahjub", "hujviri": "Kashf al-Mahjub",
    "ismaili treatise": "An Ismaili Treatise", "an ismaili treatise": "An Ismaili Treatise",
    "isma'ili treatise": "An Ismaili Treatise", "risala of al-jufi": "Risala of al-Jufi", "risala of al jufi": "Risala of al-Jufi",
    "jufi": "Risala of al-Jufi", "al-jufi": "Risala of al-Jufi", "khalid ibn zayd": "Risala of al-Jufi",
    "dua kumayl": "Dua Kumayl", "dua komail": "Dua Kumayl", "kumayl": "Dua Kumayl", "call of kumayl": "Dua Kumayl",
    "dua abu hamza": "Dua Abu Hamza", "abu hamza": "Dua Abu Hamza", "prayer of abu hamzah": "Dua Abu Hamza",
    "adages of imam ali": "Adages of Imam Ali", "adages of ali": "Adages of Imam Ali", "ghurar al-hikam": "Adages of Imam Ali",
    "battle of karbala": "The Battle of Karbala", "karbala": "The Battle of Karbala", "the battle of karbala": "The Battle of Karbala",
    "sahifa alawiyya": "Sahifa Alawiyya", "alawite book": "Sahifa Alawiyya", "al-sahifa al-alawiyya": "Sahifa Alawiyya",
    "salaman and absal": "Salaman and Absal", "salaman": "Salaman and Absal",
    "secret rose garden": "Secret Rose Garden", "gulshan-i raz": "Secret Rose Garden", "gulshan i raz": "Secret Rose Garden",
    "rose garden of mystery": "Secret Rose Garden", "scroll of wisdom": "Scroll of Wisdom", "pand-nama": "Scroll of Wisdom",
    "pandnama": "Scroll of Wisdom", "gulistan": "Gulistan", "golestan": "Gulistan", "the rose garden": "Gulistan",
    "tarjuman al-ashwaq": "Tarjuman al-Ashwaq", "tarjuman": "Tarjuman al-Ashwaq",
    "interpreter of desires": "Tarjuman al-Ashwaq", "hadiqat al-haqiqat": "Hadiqat al-Haqiqat",
    "hadiqa": "Hadiqat al-Haqiqat", "enclosed garden of the truth": "Hadiqat al-Haqiqat",
    "i ching": "I Ching", "yijing": "I Ching", "yi jing": "I Ching", "iching": "I Ching", "yi king": "I Ching",
    "atharva veda": "Atharva Veda", "atharvaveda": "Atharva Veda", "atharva": "Atharva Veda",
    "divine names": "Divine Names", "the divine names": "Divine Names",
    "mystical theology": "Mystical Theology", "mystic theology": "Mystical Theology",
    "heavenly hierarchy": "On the Heavenly Hierarchy",
    "on the heavenly hierarchy": "On the Heavenly Hierarchy",
    "celestial hierarchy": "On the Heavenly Hierarchy",
    "ecclesiastical hierarchy": "On the Ecclesiastical Hierarchy",
    "on the ecclesiastical hierarchy": "On the Ecclesiastical Hierarchy",
    "letters of dionysius": "Letters of Dionysius",
    "liturgy of st dionysius": "Liturgy of St. Dionysius",
    "liturgy of dionysius": "Liturgy of St. Dionysius",
    "the enneads": "Enneads",
    "six enneads": "Enneads",
    "enn": "Enneads",
    # ── Porphyry ───────────────────────────────────────────────────────────────
    "porphyry": "On Abstinence",  # default to longest work
    "on abstinence": "On Abstinence",
    "de abstinentia": "On Abstinence",
    "porphyry life of pythagoras": "Life of Pythagoras",
    "porphyry pythagoras": "Life of Pythagoras",
    "cave of the nymphs": "On the Cave of the Nymphs",
    "cave of nymphs": "On the Cave of the Nymphs",
    "de antro": "On the Cave of the Nymphs",
    "auxiliaries": "Auxiliaries to the Intelligibles",
    "sententiae": "Auxiliaries to the Intelligibles",
    "letter to marcella": "Letter to Marcella",
    "marcella": "Letter to Marcella",
    # ── Iamblichus ─────────────────────────────────────────────────────────────
    "iamblichus": "On the Mysteries",  # default to most famous
    "on the mysteries": "On the Mysteries",
    "de mysteriis": "On the Mysteries",
    "iamblichus mysteries": "On the Mysteries",
    "iamblichus life of pythagoras": "Life of Pythagoras",
    "iamblichus pythagoras": "Life of Pythagoras",
    # ── Philo ──────────────────────────────────────────────────────────────────
    "philo": "On the Creation",  # default
    "philo judaeus": "On the Creation",
    "on the creation": "On the Creation",
    "de opificio": "On the Creation",
    "allegorical interpretation": "Allegorical Interpretation I",
    "allegorical interpretation i": "Allegorical Interpretation I",
    "allegorical interpretation ii": "Allegorical Interpretation II",
    "allegorical interpretation iii": "Allegorical Interpretation III",
    "on the cherubim": "On the Cherubim",
    "on abraham": "On Abraham",
    "on joseph": "On Joseph",
    "on the life of moses": "On the Life of Moses I",
    "life of moses": "On the Life of Moses I",
    "the decalogue": "The Decalogue",
    "decalogue": "The Decalogue",
    "on the embassy to gaius": "On the Embassy to Gaius",
    "embassy to gaius": "On the Embassy to Gaius",
    "flaccus": "Flaccus",
    "every good man is free": "Every Good Man is Free",
    "on the contemplative life": "On the Contemplative Life",
    "questions on genesis": "Questions on Genesis I",
    "questions on genesis i": "Questions on Genesis I",
    "questions on genesis ii": "Questions on Genesis II",
    "questions on genesis iii": "Questions on Genesis III",
    "on dreams i": "On Dreams I", "on dreams ii": "On Dreams II", "philo on dreams": "On Dreams I",
    "de somniis": "On Dreams I", "hypothetica": "Hypothetica", "apology for the jews": "Hypothetica",
    "on providence i": "On Providence I", "on providence ii": "On Providence II",
    "philo on providence": "On Providence II", "fragments of philo": "Fragments of Philo",
    # ── Josephus ───────────────────────────────────────────────────────────────
    "josephus": "Jewish Antiquities",  # default
    "jewish antiquities": "Jewish Antiquities",
    "antiquities": "Jewish Antiquities",
    "ant": "Jewish Antiquities",
    "agrapha": "Agrapha", "agraphon": "Agrapha", "unwritten sayings": "Agrapha",
    "unknown sayings of jesus": "Agrapha", "lost sayings of jesus": "Agrapha",
    "toledot yeshu": "Toledot Yeshu", "toledoth yeshu": "Toledot Yeshu", "toldoth jeshu": "Toledot Yeshu",
    "toledot": "Toledot Yeshu", "toldot yeshu": "Toledot Yeshu", "sepher toldoth jeshu": "Toledot Yeshu",
    "jewish life of christ": "Toledot Yeshu", "toledot yeshu strasbourg": "Toledot Yeshu: Strasbourg Manuscript",
    "strasbourg toledot": "Toledot Yeshu: Strasbourg Manuscript",
    "josippon": "Josippon", "yosippon": "Josippon", "jossipon": "Josippon", "sefer yosippon": "Josippon",
    "josephus gorionides": "Josippon", "joseph ben gorion": "Josippon", "zena ayhud": "Josippon",
    # (chapters are the letters' Igros Kodesh numbers; not "iggeret hakodesh": that is Tanya part IV)
    "igros kodesh": "Igros Kodesh", "igrot kodesh": "Igros Kodesh", "iggros kodesh": "Igros Kodesh",
    "iggrot kodesh": "Igros Kodesh", "iggerot kodesh": "Igros Kodesh", "igros": "Igros Kodesh", "igrot": "Igros Kodesh",
    "igros kodesh of the rebbe": "Igros Kodesh", "i will write it in their hearts": "Igros Kodesh",
    "letters of the rebbe": "Igros Kodesh", "rebbe's letters": "Igros Kodesh", "rebbe letters": "Igros Kodesh",
    "letters of the lubavitcher rebbe": "Igros Kodesh", "lubavitcher rebbe letters": "Igros Kodesh",
    "sirat rasul allah": "Sirat Rasul Allah", "sira": "Sirat Rasul Allah", "sirah": "Sirat Rasul Allah",
    "seerah": "Sirat Rasul Allah", "ibn ishaq": "Sirat Rasul Allah", "ibn hisham": "Sirat Rasul Allah",
    "sira of ibn ishaq": "Sirat Rasul Allah", "life of muhammad": "Sirat Rasul Allah",
    "life of the prophet": "Sirat Rasul Allah", "sirat rasulullah": "Sirat Rasul Allah",
    "stories of the prophets": "Stories of the Prophets", "qisas al-anbiya": "Stories of the Prophets",
    "qisas al anbiya": "Stories of the Prophets", "qasas al-anbiya": "Stories of the Prophets",
    "ibn kathir stories of the prophets": "Stories of the Prophets",
    "christ in islam": "Christ in Islam", "sayings of jesus in islam": "Christ in Islam",
    "islamic sayings of jesus": "Christ in Islam", "muslim jesus": "Christ in Islam",
    "jewish war": "Jewish War",
    "war": "Jewish War",
    "bj": "Jewish War",
    "against apion": "Against Apion",
    "apion": "Against Apion",
    "life of josephus": "Life",
    "josephus life": "Life",
    # ── Julian ─────────────────────────────────────────────────────────────────
    "julian": "Hymn to King Helios",  # default
    "emperor julian": "Hymn to King Helios",
    "julian the apostate": "Hymn to King Helios",
    "hymn to king helios": "Hymn to King Helios",
    "hymn to helios": "Hymn to King Helios",
    "oration to the sun": "Hymn to King Helios",
    "hymn to the mother of gods": "Hymn to the Mother of Gods",
    "hymn to the mother of the gods": "Hymn to the Mother of Gods",
    "hymn to cybele": "Hymn to the Mother of Gods",
    "against the galilaeans": "Against the Galilaeans",
    "against the galileans": "Against the Galilaeans",
    "against the christians": "Against the Galilaeans",
    # ── Sallustius ─────────────────────────────────────────────────────────────
    "sallustius": "On the Gods and the World",
    "sallust": "On the Gods and the World",
    "on the gods and the world": "On the Gods and the World",
    "on the gods": "On the Gods and the World",
    "peri theon": "On the Gods and the World",
    # ── Proclus (theology) ─────────────────────────────────────────────────────
    "theology of plato": "Theology of Plato",
    "platonic theology": "Theology of Plato",
    "proclus theology": "Theology of Plato",
    "elements of theology": "Elements of Theology",
    "elements of theology proclus": "Elements of Theology",
    "proclus elements": "Elements of Theology",
    "stoicheiosis": "Elements of Theology",
    "stoicheiosis theologike": "Elements of Theology",
    "institutio theologica": "Elements of Theology",
    # ── Hierocles ──────────────────────────────────────────────────────────────
    "hierocles": "Commentary on the Golden Verses",
    "commentary on the golden verses": "Commentary on the Golden Verses",
    "hierocles commentary": "Commentary on the Golden Verses",
    # ── Marinus ────────────────────────────────────────────────────────────────
    "marinus": "Life of Proclus",
    "life of proclus": "Life of Proclus",
    "marinus life of proclus": "Life of Proclus",
    "on happiness": "Life of Proclus",
    # ── Pythagorean Sentences ──────────────────────────────────────────────────
    "pythagorean sentences": "Select Sentences of Sextus the Pythagorean",
    "sentences of sextus": "Select Sentences of Sextus the Pythagorean",
    "sextus pythagorean": "Select Sentences of Sextus the Pythagorean",
    "sextus": "Select Sentences of Sextus the Pythagorean",
    "demophilus": "Pythagorean Sentences of Demophilus",
    "sentences of demophilus": "Pythagorean Sentences of Demophilus",
    "democrates": "Golden Sentences of Democrates",
    "golden sentences": "Golden Sentences of Democrates",
    "sentences of democrates": "Golden Sentences of Democrates",
    "pythagorean sentences from stobaeus": "Pythagorean Sentences from Stobaeus",
    "stobaeus pythagorean": "Pythagorean Sentences from Stobaeus",
    "symbols of pythagoras": "Symbols of Pythagoras",
    "pythagorean symbols": "Symbols of Pythagoras",
    "similitudes of demophilus": "Similitudes of Demophilus",
    "pythagorean sentences from iamblichus": "Pythagorean Sentences from Iamblichus",
    # ── Porphyry additions ─────────────────────────────────────────────────────
    "life of plotinus": "Life of Plotinus",
    "porphyry life of plotinus": "Life of Plotinus",
    # Astrology: Ptolemy (by book.chapter) and Lilly
    "tetrabiblos": "Tetrabiblos", "quadripartite": "Tetrabiblos", "ptolemy tetrabiblos": "Tetrabiblos",
    "centiloquy": "Centiloquy", "centiloquium": "Centiloquy", "ptolemy centiloquy": "Centiloquy",
    # Cato: the elder's farming book, Cicero's dialogue named for him, and the medieval schoolbook under his name
    "cato the elder": "On Agriculture", "cato the censor": "On Agriculture", "marcus porcius cato": "On Agriculture",
    "de agricultura": "On Agriculture", "de agri cultura": "On Agriculture", "cato on agriculture": "On Agriculture",
    "cato maior": "On Old Age", "cato major": "On Old Age", "de senectute": "On Old Age",
    "cato maior de senectute": "On Old Age", "cicero on old age": "On Old Age",
    "zosimus": "New History", "zosimus new history": "New History", "historia nova": "New History",
    "new history of zosimus": "New History",
    "hanno": "The Periplus of Hanno", "periplus of hanno": "The Periplus of Hanno",
    "life of apollonius": "Life of Apollonius of Tyana", "apollonius of tyana": "Life of Apollonius of Tyana", "philostratus": "Life of Apollonius of Tyana",
    "diodorus": "Library of History", "diodorus siculus": "Library of History", "bibliotheca historica": "Library of History",
    "historical library": "Library of History", "library of history (diodorus)": "Library of History",
    "arrian": "Anabasis of Alexander", "anabasis alexandri": "Anabasis of Alexander", "arrian anabasis": "Anabasis of Alexander",
    "dio": "Roman History (Dio)", "dio cassius": "Roman History (Dio)", "cassius dio": "Roman History (Dio)",
    "dio's roman history": "Roman History (Dio)",
    "aegyptiaca": "Manetho", "history of egypt (manetho)": "Manetho", "manetho history of egypt": "Manetho",
    "book of sothis": "The Book of Sothis", "sothis": "The Book of Sothis", "pseudo-manetho": "Pseudo-Manetho",
    "old chronicle": "The Old Chronicle", "eratosthenes": "Eratosthenes' List of Theban Kings",
    "nonnus": "Dionysiaca", "dionysiaca of nonnus": "Dionysiaca",
    "phenomena": "Phaenomena", "aratus phaenomena": "Phaenomena",
    "anthology": "Greek Anthology", "palatine anthology": "Greek Anthology", "anthologia graeca": "Greek Anthology",
    "anthologia palatina": "Greek Anthology",
    "solinus": "Polyhistor", "collectanea rerum memorabilium": "Polyhistor", "de mirabilibus mundi": "Polyhistor",
    "melito": "On Pascha", "peri pascha": "On Pascha", "on the passover": "On Pascha", "melito on pascha": "On Pascha",
    "gregory of tours": "History of the Franks", "historia francorum": "History of the Franks",
    "ten books of histories": "History of the Franks",
    "jerahmeel": "Chronicles of Jerahmeel", "chronicle of jerahmeel": "Chronicles of Jerahmeel",
    "sefer ha-zikhronot": "Chronicles of Jerahmeel", "book of memory": "Chronicles of Jerahmeel",
    "didascalia": "Didascalia Apostolorum", "didascalia apostolorum": "Didascalia Apostolorum",
    "syriac didascalia": "Didascalia Apostolorum", "teaching of the apostles (didascalia)": "Didascalia Apostolorum",
    "sinodos": "Statutes of the Apostles",
    "ethiopic statutes": "Statutes of the Apostles", "apostolic church order": "Statutes of the Apostles",
    "apostolic church ordinances": "Statutes of the Apostles", "ecclesiastical canons of the apostles": "Statutes of the Apostles",
    "book of the resurrection": "The Book of the Resurrection of Christ by Bartholomew",
    "book of the resurrection of christ": "The Book of the Resurrection of Christ by Bartholomew",
    "resurrection of christ by bartholomew": "The Book of the Resurrection of Christ by Bartholomew",
    "repose of saint john": "The Repose of Saint John the Evangelist", "repose of john": "The Repose of Saint John the Evangelist",
    "mysteries of saint john": "The Mysteries of Saint John and the Holy Virgin",
    "mysteries of john": "The Mysteries of Saint John and the Holy Virgin",
    "life of pisentius": "The Life of Pisentius", "pisentius": "The Life of Pisentius",
    "encomium on john the baptist": "Encomium on John the Baptist",
    "instructions of pachomius": "The Instructions of Apa Pachomius",
    "instructions of apa pachomius": "The Instructions of Apa Pachomius",
    "chronicle of eusebius": "Chronicle (Eusebius)", "eusebius chronicle": "Chronicle (Eusebius)",
    "chronicon eusebius": "Chronicle (Eusebius)", "eusebius chronicon": "Chronicle (Eusebius)",
    "chronicle eusebius": "Chronicle (Eusebius)",
    "stephen gobar": "Bibliotheca, Codex 232 (Stephen Gobar)", "stephanus gobarus": "Bibliotheca, Codex 232 (Stephen Gobar)",
    "gobar": "Bibliotheca, Codex 232 (Stephen Gobar)", "gobarus": "Bibliotheca, Codex 232 (Stephen Gobar)",
    "photius codex 232": "Bibliotheca, Codex 232 (Stephen Gobar)", "bibliotheca codex 232": "Bibliotheca, Codex 232 (Stephen Gobar)",
    "codex 232": "Bibliotheca, Codex 232 (Stephen Gobar)",
    "zachariah of mitylene": "Syriac Chronicle (Zachariah of Mitylene)", "zacharias rhetor": "Syriac Chronicle (Zachariah of Mitylene)",
    "zachariah rhetor": "Syriac Chronicle (Zachariah of Mitylene)", "pseudo-zachariah": "Syriac Chronicle (Zachariah of Mitylene)",
    "ps-zacharias rhetor": "Syriac Chronicle (Zachariah of Mitylene)", "syriac chronicle": "Syriac Chronicle (Zachariah of Mitylene)",
    "onomasticon eusebius": "Onomasticon", "eusebius onomasticon": "Onomasticon",
    "de finibus": "On the Chief Good and Evil", "finibus": "On the Chief Good and Evil", "de fin": "On the Chief Good and Evil",
    "on ends": "On the Chief Good and Evil", "academica": "Academic Questions", "acad": "Academic Questions",
    "tusculans": "Tusculan Disputations", "tusculan disputations": "Tusculan Disputations", "tusc": "Tusculan Disputations",
    "nature of the gods": "On the Nature of the Gods", "de natura deorum": "On the Nature of the Gods",
    "theocritus": "Idylls (Theocritus)", "idylls of theocritus": "Idylls (Theocritus)",
    "peace": "Peace (Aristophanes)", "peace aristophanes": "Peace (Aristophanes)", "aristophanes peace": "Peace (Aristophanes)",
    "assemblywomen": "Ecclesiazusae", "women in council": "Ecclesiazusae", "wealth": "Plutus",
    "heliodorus": "Ethiopics", "aethiopica": "Ethiopics", "ethiopian story": "Ethiopics", "theagenes and chariclea": "Ethiopics",
    "longus": "Daphnis and Chloe", "achilles tatius": "Clitophon and Leucippe", "leucippe and clitophon": "Clitophon and Leucippe",
    "ptahhotep": "The Instruction of Ptah-hotep", "ptah-hotep": "The Instruction of Ptah-hotep",
    "instruction of ptahhotep": "The Instruction of Ptah-hotep",
    "records of the past 1": "Records of the Past I", "records of the past 2": "Records of the Past II",
    "records of the past 3": "Records of the Past III", "records of the past 4": "Records of the Past IV",
    "rp i": "Records of the Past I", "rp ii": "Records of the Past II", "rp iii": "Records of the Past III",
    "rp iv": "Records of the Past IV", "kagemni": "The Instruction of Ke'gemni",
    "kegemni": "The Instruction of Ke'gemni", "amenemhet": "The Instruction of Amenemhe'et",
    "instruction of amenemhat": "The Instruction of Amenemhe'et",
    "disticha catonis": "Distichs of Cato", "dicta catonis": "Distichs of Cato", "distichs": "Distichs of Cato",
    "catonis disticha": "Distichs of Cato",
    "varro": "On Farming", "de re rustica": "On Farming", "res rusticae": "On Farming",
    "rerum rusticarum": "On Farming", "varro on farming": "On Farming",
    # Seneca (scripts/build_latin.py): the dialogues by their Latin titles, the letters, the tragedies
    "de providentia": "On Providence", "seneca on providence": "On Providence",
    "de constantia sapientis": "On the Firmness of the Wise Man", "de constantia": "On the Firmness of the Wise Man",
    "de ira": "On Anger", "seneca on anger": "On Anger", "de clementia": "On Clemency",
    "ad marciam": "To Marcia, On Consolation", "consolation to marcia": "To Marcia, On Consolation",
    "ad helviam": "To Helvia, On Consolation", "consolation to helvia": "To Helvia, On Consolation",
    "ad polybium": "To Polybius, On Consolation", "consolation to polybius": "To Polybius, On Consolation",
    "de vita beata": "On the Happy Life", "de otio": "On Leisure", "de tranquillitate animi": "On Peace of Mind",
    "on tranquillity of mind": "On Peace of Mind", "de brevitate vitae": "On the Shortness of Life",
    "de beneficiis": "On Benefits", "naturales quaestiones": "Natural Questions",
    "quaestiones naturales": "Natural Questions", "moral letters": "Moral Letters to Lucilius",
    "epistulae morales": "Moral Letters to Lucilius", "epistulae morales ad lucilium": "Moral Letters to Lucilius",
    "letters to lucilius": "Moral Letters to Lucilius", "seneca letters": "Moral Letters to Lucilius",
    "seneca's letters": "Moral Letters to Lucilius", "epistles of seneca": "Moral Letters to Lucilius",
    "seneca agamemnon": "Agamemnon (Seneca)", "seneca medea": "Medea (Seneca)",
    "seneca phoenissae": "Phoenissae (Seneca)", "seneca oedipus": "Oedipus", "seneca phaedra": "Phaedra",
    "seneca thyestes": "Thyestes", "seneca troades": "Troades", "seneca trojan women": "Troades",
    "hercules on oeta": "Hercules Oetaeus", "mad hercules": "Hercules Furens", "hercules mad": "Hercules Furens",
    # Pliny the Younger, Petronius, Ovid, Statius, Valerius Flaccus
    "pliny letters": "Letters of Pliny", "letters of pliny the younger": "Letters of Pliny",
    "pliny the younger": "Letters of Pliny", "pliny's letters": "Letters of Pliny",
    "pliny the elder": "Natural History", "naturalis historia": "Natural History",
    "historia naturalis": "Natural History", "pliny natural history": "Natural History",
    "pliny's natural history": "Natural History",
    "pliny and trajan": "Correspondence with Trajan", "letters to trajan": "Correspondence with Trajan",
    "pliny to trajan": "Correspondence with Trajan",
    "petronius": "Satyricon", "satyrica": "Satyricon", "satyricon of petronius": "Satyricon",
    "satires of juvenal": "Juvenal", "juvenal satires": "Juvenal", "juvenal's satires": "Juvenal",
    "juvenalis": "Juvenal", "satires of persius": "Persius", "persius satires": "Persius",
    "persius's satires": "Persius", "persius flaccus": "Persius", "epigrams of martial": "Martial", "martial epigrams": "Martial",
    "martial's epigrams": "Martial", "martialis": "Martial",
    "ovid fasti": "Fasti", "statius thebaid": "Thebaid", "thebais": "Thebaid", "achilleis": "Achilleid",
    "statius achilleid": "Achilleid", "valerius flaccus": "Argonautica", "argonautica of valerius flaccus": "Argonautica",
    # Hyginus, Fulgentius, and the Trojan War "eyewitnesses"
    "hyginus": "Fabulae", "hyginus fabulae": "Fabulae", "genealogiae": "Fabulae", "fables of hyginus": "Fabulae",
    "hyginus astronomica": "Astronomica", "de astronomia": "Astronomica", "poetic astronomy": "Astronomica",
    "dares": "The Fall of Troy", "dares phrygius": "The Fall of Troy", "de excidio troiae": "The Fall of Troy",
    "de excidio troiae historia": "The Fall of Troy", "history of the fall of troy": "The Fall of Troy",
    "dictys": "Journal of the Trojan War", "dictys cretensis": "Journal of the Trojan War",
    "ephemeris belli troiani": "Journal of the Trojan War",
    "fulgentius": "Mythologies", "mitologiae": "Mythologies", "mythologiae": "Mythologies",
    "fulgentius mythologies": "Mythologies",
    # the Poetic Edda (Bellows's 1923 spellings, "Hovamol"): the usual Old Norse spellings, with and without accents,
    # and English titles (the owner, 2026-11-07: "havamal")
    **{key: poem for poem, keys in {
        "Voluspo": ["völuspá", "voluspa", "völuspa", "the prophecy of the seeress", "prophecy of the seeress",
                    "the seeress's prophecy", "the wise-woman's prophecy", "the sibyl's prophecy"],
        "Hovamol": ["hávamál", "havamal", "hávamal", "havamál", "sayings of the high one", "the sayings of the high one",
                    "words of the high one", "sayings of odin", "the ballad of the high one"],
        "Vafthruthnismol": ["vafþrúðnismál", "vafthrudnismal", "vafthruthnismal", "the lay of vafthruthnir",
                            "sayings of vafthrudnir", "vafthrudnir's sayings", "the ballad of vafthrudnir"],
        "Grimnismol": ["grímnismál", "grimnismal", "the ballad of grimnir", "sayings of grimnir", "the lay of grimnir"],
        "Skirnismol": ["skírnismál", "skirnismal", "the ballad of skirnir", "the journey of skirnir", "skirnir's journey"],
        "Harbarthsljoth": ["hárbarðsljóð", "harbardsljod", "harbarthsljod", "the poem of harbarth", "harbard's song",
                           "the lay of harbard"],
        "Hymiskvitha": ["hymiskviða", "hymiskvida", "hymiskvitha", "the lay of hymir", "hymir's poem"],
        "Lokasenna": ["lokasenna", "loki's quarrel", "lokis quarrel", "the flyting of loki", "loki's wrangling",
                      "loki's flyting", "the insolence of loki"],
        "Thrymskvitha": ["þrymskviða", "thrymskvida", "thrymskvitha", "the lay of thrym", "thrym's poem"],
        "Alvissmol": ["alvíssmál", "alvissmal", "the ballad of alvis", "sayings of alvis", "the lay of alvis"],
        "Baldrs Draumar": ["baldrs draumar", "balders draumar", "baldr's dreams", "baldrs dreams", "balder's dreams",
                           "vegtamskvida", "vegtamskviða"],
        "Rigsthula": ["rígsþula", "rigsthula", "rigsthula", "rigsþula", "the song of rig", "the lay of rig", "rig's list"],
        "Hyndluljoth": ["hyndluljóð", "hyndluljod", "hyndluljoth", "the poem of hyndla", "the lay of hyndla",
                        "hyndla's poem",
                        # (the "Short Völuspá", which Bellows prints inside it, stanzas 29-44)
                        "völuspá en skamma", "völuspá hin skamma", "voluspa en skamma", "voluspa hin skamma",
                        "the short voluspa", "short voluspa", "the short prophecy of the seeress"],
        "Svipdagsmol": ["svipdagsmál", "svipdagsmal", "the ballad of svipdag", "the lay of svipdag",
                        # (its two halves, often printed apart: Groa's spell and Fjolsvith's sayings)
                        "grógaldr", "gróagaldr", "grougaldr", "groagaldr", "grogaldr", "the spell of groa",
                        "fjölsvinnsmál", "fjolsvinnsmal", "fjölsviðsmál", "fjolsvidsmal"],
        "Völundarkvitha": ["völundarkviða", "volundarkvida", "volundarkvitha", "the lay of volund", "the lay of wayland",
                           "wayland the smith", "the lay of weland"],
        "Helgakvitha Hjorvarthssonar": ["helgakviða hjörvarðssonar", "helgakvida hjorvardssonar",
                                        "the lay of helgi the son of hjorvarth", "lay of helgi hjorvardsson"],
        "Helgakvitha Hundingsbana I": ["helgakviða hundingsbana i", "helgakvida hundingsbana i",
                                       "the first lay of helgi hundingsbane", "first lay of helgi"],
        "Helgakvitha Hundingsbana II": ["helgakviða hundingsbana ii", "helgakvida hundingsbana ii",
                                        "the second lay of helgi hundingsbane", "second lay of helgi"],
        "Fra Dautha Sinfjotla": ["frá dauða sinfjötla", "fra dauda sinfjotla", "the death of sinfjotli",
                                 "of sinfjotli's death"],
        "Gripisspo": ["grípisspá", "gripisspa", "gripir's prophecy", "the prophecy of gripir"],
        "Reginsmol": ["reginsmál", "reginsmal", "the ballad of regin", "the lay of regin"],
        "Fafnismol": ["fáfnismál", "fafnismal", "the ballad of fafnir", "the lay of fafnir"],
        "Sigrdrifumol": ["sigrdrífumál", "sigrdrifumal", "the ballad of the victory-bringer", "the lay of sigrdrifa",
                         "sigrdrifa's sayings"],
        "Brot af Sigurtharkvithu": ["brot af sigurðarkviðu", "brot af sigurdarkvidu", "fragment of a sigurth lay",
                                    "fragment of a sigurd lay"],
        "Guthrunarkvitha I": ["guðrúnarkviða i", "gudrunarkvida i", "the first lay of guthrun",
                              "first lay of gudrun"],
        "Sigurtharkvitha en Skamma": ["sigurðarkviða hin skamma", "sigurdarkvida hin skamma",
                                      "the short lay of sigurth", "the short lay of sigurd"],
        "Helreith Brynhildar": ["helreið brynhildar", "helreid brynhildar", "brynhild's hell-ride",
                                "brynhild's ride to hel"],
        "Drap Niflunga": ["dráp niflunga", "drap niflunga", "the slaying of the niflungs", "the fall of the niflungs"],
        "Guthrunarkvitha II": ["guðrúnarkviða ii", "gudrunarkvida ii", "the second lay of guthrun",
                               "second lay of gudrun", "the old lay of gudrun"],
        "Guthrunarkvitha III": ["guðrúnarkviða iii", "gudrunarkvida iii", "the third lay of guthrun",
                                "third lay of gudrun"],
        "Oddrunargratr": ["oddrúnargrátr", "oddrunargratr", "oddrun's lament", "the lament of oddrun",
                          "oddrun's plaint"],
        "Atlakvitha en Gronlenzka": ["atlakviða", "atlakvida", "atlakviða in grænlenzka", "the greenland lay of atli",
                                     "the lay of atli"],
        "Atlamol en Gronlenzku": ["atlamál", "atlamal", "atlamál in grænlenzku", "the greenland ballad of atli",
                                  "the ballad of atli"],
        "Guthrunarhvot": ["guðrúnarhvöt", "gudrunarhvot", "guthrun's inciting", "gudrun's inciting",
                          "the whetting of gudrun"],
        "Hamthesmol": ["hamðismál", "hamdismal", "hamthesmal", "the ballad of hamther", "the lay of hamdir"],
    }.items() for key in keys if key != poem.lower()},
    # Hollander's Old Norse Poems (1936; scripts/build_old_norse_poems.py): the eddic and skaldic poems outside the
    # Poetic Edda, by their Old Norse names as he spells them, the usual spellings, and his English titles
    **{key: poem for poem, keys in {
        "Biarkamol": ["bjarkamál", "bjarkamal", "biarkamál", "biarkamal", "bjarkamál hin fornu", "biarkamol hin fornu",
                      "the old lay of biarki", "old lay of biarki", "the lay of bjarki"],
        "Vikarsbalkr": ["víkarsbálkr", "vikarsbalkr", "the lay of vikar", "lay of vikar"],
        "Hervararkvitha": ["hervararkviða", "hervararkvida", "the lay of hervor", "lay of hervor",
                           "the waking of angantyr", "the waking of angantýr"],
        "Hlothskvitha": ["hlöðskviða", "hlodskvida", "hlothskvida", "the lay of hloth and angantyr",
                         "the battle of the huns", "the battle of the goths and huns"],
        "Haraldskvaethi": ["haraldskvæði", "haraldskvaedi", "hrafnsmál", "hrafnsmal", "hrafnsmol", "the lay of harold",
                           "the raven's song"],
        "Eiriksmol": ["eiríksmál", "eiriksmal", "eiríksmól", "the lay of eric", "the lay of eirik", "lay of eric"],
        "Hakonarmol": ["hákonarmál", "hakonarmal", "hákonarmól", "the lay of hakon", "the lay of hákon",
                       "lay of hakon"],
        "Darratharlioth": ["darraðarljóð", "darradarljod", "darrathlioth", "the song of the valkyries",
                           "the spear song", "the web of war"],
        "Buslubaen": ["buslubæn", "buslubaen", "buslubœn", "the curse of busla", "busla's curse", "busla's prayer"],
        "Heithreksgatur": ["heiðreksgátur", "heidreksgatur", "heithreksgatur", "gátur gestumblinda",
                           "gatur gestumblinda", "the riddles of king heithrek", "the riddles of heidrek",
                           "riddles of heidrek", "heidrek's riddles", "the riddles of gestumblindi",
                           "gestumblindi's riddles", "gestumblindi", "odin's riddles", "riddles"],
        "Solarlioth": ["sólarljóð", "solarljod", "solarlioth", "the sun song", "the song of the sun", "sun song"],
        "Hialmar's Death Song": ["hjálmar's death song", "hjalmar's death song", "hialmars death song",
                                 "hjalmar's death-song"],
        "Hildibrand's Death Song": ["hildibrands death song", "the death song of hildibrand"],
    }.items() for key in keys if key != poem.lower()},
    # the Norse prose (scripts/build_norse_prose.py): Snorri's Heimskringla (Laing), his Prose Edda (Brodeur), the
    # Völsunga saga (Morris & Magnússon); the usual spellings and English names
    **{key: book for book, keys in {
        "Ynglinga Saga": ["ynglingasaga", "yngling saga", "ynglinga", "the ynglinga saga", "saga of the ynglings",
                          "heimskringla", "the heimskringla"],
        "Halfdan the Black's Saga": ["halfdan the black", "saga of halfdan the black", "halfdanar saga svarta"],
        "Harald Harfager's Saga": ["harald harfager", "harald fairhair's saga", "harald fairhair",
                                   "saga of harald fairhair", "haralds saga hárfagra", "haralds saga harfagra"],
        "Hakon the Good's Saga": ["hakon the good", "saga of hakon the good", "hákonar saga góða",
                                  "hakonar saga goda"],
        "Harald Grafeld's Saga": ["harald grafeld", "harald greycloak's saga", "harald greycloak",
                                  "saga of harald greycloak"],
        "Olaf Trygvason's Saga": ["olaf trygvason", "olaf tryggvason", "olaf tryggvason's saga",
                                  "saga of olaf tryggvason", "óláfs saga tryggvasonar", "olafs saga tryggvasonar"],
        "Olaf Haraldson's Saga": ["olaf haraldson", "olaf haraldsson", "saint olaf's saga", "st olaf's saga",
                                  "saga of saint olaf", "saga of st olaf", "óláfs saga helga", "olafs saga helga"],
        "Magnus the Good's Saga": ["magnus the good", "saga of magnus the good", "magnúss saga góða"],
        "Harald Hardrade's Saga": ["harald hardrade", "harald hardrada", "harald hardrada's saga",
                                   "saga of harald hardrada", "haralds saga sigurðarsonar"],
        "Olaf Kyrre's Saga": ["olaf kyrre", "olaf the peaceful", "saga of olaf the peaceful"],
        "Magnus Barefoot's Saga": ["magnus barefoot", "magnus barelegs", "saga of magnus barefoot"],
        "Sigurd the Crusader's Saga": ["sigurd the crusader", "sigurd jorsalafari", "saga of sigurd the crusader",
                                       "saga of the sons of magnus"],
        "Magnus the Blind's Saga": ["magnus the blind", "saga of magnus the blind", "saga of harald gille"],
        "The Sons of Harald's Saga": ["sons of harald's saga", "saga of the sons of harald",
                                      "saga of sigurd, inge and eystein"],
        "Hakon Herdebreid's Saga": ["hakon herdebreid", "hakon the broad-shouldered", "hakon broadshoulder",
                                    "saga of hakon the broad-shouldered"],
        "Magnus Erlingson's Saga": ["magnus erlingson", "magnus erlingsson", "saga of magnus erlingsson"],
        "Prologue to the Prose Edda": ["prose edda prologue", "the prologue to the prose edda",
                                       "prologue of the prose edda"],
        "Gylfaginning": ["the beguiling of gylfi", "beguiling of gylfi", "the deluding of gylfi", "gylfi's beguiling",
                         "prose edda", "the prose edda", "younger edda", "the younger edda", "snorri's edda",
                         "snorra edda"],
        "Skaldskaparmal": ["skáldskaparmál", "skaldskaparmál", "skáldskaparmal", "the language of poetry",
                           "the poetic diction", "poetical diction"],
        "Volsunga Saga": ["völsunga saga", "volsungasaga", "the volsunga saga", "the story of the volsungs",
                          "story of the volsungs", "saga of the volsungs", "the saga of the volsungs", "volsungs"],
    }.items() for key in keys if key != book.lower()},
    "ginzberg": "Legends of the Jews", "legends": "Legends of the Jews", "jewish legends": "Legends of the Jews",
    "ginzberg legends": "Legends of the Jews",
    # the Historia Augusta's lives, Frontinus, Velleius and Florus (scripts/build_latin.py, from LacusCurtius). A life
    # by its emperor's name where nothing else has it: "tacitus" is the historian, "claudius" Suetonius's life,
    # "marcus aurelius" the Meditations
    **{key: f"Historia Augusta: {life}" for life, keys in {
        "Hadrian": ["hadrian", "historia augusta", "scriptores historiae augustae", "augustan history"],
        "Aelius": ["aelius", "aelius caesar", "lucius aelius"],
        "Antoninus Pius": ["antoninus pius"],
        "Marcus Aurelius": ["life of marcus aurelius", "historia augusta marcus aurelius", "ha marcus aurelius",
                            "marcus antoninus"],
        "Lucius Verus": ["lucius verus", "verus"],
        "Avidius Cassius": ["avidius cassius"],
        "Commodus": ["commodus"], "Pertinax": ["pertinax"], "Didius Julianus": ["didius julianus", "julianus"],
        "Septimius Severus": ["septimius severus", "severus"],
        "Pescennius Niger": ["pescennius niger", "niger"], "Clodius Albinus": ["clodius albinus", "albinus"],
        "Caracalla": ["caracalla"], "Geta": ["geta"], "Opellius Macrinus": ["macrinus", "opilius macrinus"],
        "Diadumenianus": ["diadumenianus", "diadumenian"],
        "Elagabalus": ["elagabalus", "heliogabalus", "antoninus elagabalus"],
        "Severus Alexander": ["severus alexander", "alexander severus"],
        "The Two Maximini": ["maximini duo", "two maximini", "maximinus", "maximinus thrax"],
        "The Three Gordians": ["gordiani tres", "three gordians", "gordians", "gordian"],
        "Maximus and Balbinus": ["maximus et balbinus", "maximus and balbinus", "balbinus", "pupienus"],
        "The Two Valerians": ["valeriani duo", "two valerians", "valerian"],
        "The Two Gallieni": ["gallieni duo", "two gallieni", "gallienus"],
        "The Thirty Pretenders": ["tyranni triginta", "thirty pretenders", "thirty tyrants", "tyranni xxx"],
        "The Deified Claudius": ["deified claudius", "divus claudius", "claudius gothicus", "life of claudius"],
        "Aurelian": ["aurelian"], "Tacitus": ["life of tacitus", "tacitus the emperor", "emperor tacitus"],
        "Probus": ["probus"],
        "Firmus, Saturninus, Proculus and Bonosus": ["firmus", "saturninus", "proculus", "bonosus",
                                                     "four tyrants", "quadrigae tyrannorum"],
        "Carus, Carinus and Numerian": ["carus", "carinus", "numerian", "carus carinus and numerian"],
    }.items() for key in keys},
    **{f"{prefix} {life}": f"Historia Augusta: {life_title}" for prefix in ("ha", "sha", "life of", "historia augusta")
       for life, life_title in (("hadrian", "Hadrian"), ("aelius", "Aelius"), ("antoninus pius", "Antoninus Pius"),
                                ("lucius verus", "Lucius Verus"), ("commodus", "Commodus"), ("pertinax", "Pertinax"),
                                ("septimius severus", "Septimius Severus"), ("caracalla", "Caracalla"),
                                ("geta", "Geta"), ("macrinus", "Opellius Macrinus"), ("elagabalus", "Elagabalus"),
                                ("severus alexander", "Severus Alexander"), ("aurelian", "Aurelian"),
                                ("tacitus", "Tacitus"), ("probus", "Probus"), ("claudius", "The Deified Claudius"))},
    "frontinus": "Stratagems", "strategemata": "Stratagems", "stratagemata": "Stratagems",
    "frontinus stratagems": "Stratagems", "stratagems of frontinus": "Stratagems",
    "aqueducts": "The Aqueducts of Rome", "aqueducts of rome": "The Aqueducts of Rome", "de aquis": "The Aqueducts of Rome",
    "de aquaeductu": "The Aqueducts of Rome", "de aquaeductu urbis romae": "The Aqueducts of Rome",
    "de aquis urbis romae": "The Aqueducts of Rome", "frontinus aqueducts": "The Aqueducts of Rome",
    "on the water supply of rome": "The Aqueducts of Rome", "water supply of rome": "The Aqueducts of Rome",
    "velleius": "Roman History", "velleius paterculus": "Roman History", "paterculus": "Roman History",
    "historiae romanae": "Roman History", "velleius roman history": "Roman History",
    "florus": "Epitome of Roman History", "epitome of florus": "Epitome of Roman History",
    "florus epitome": "Epitome of Roman History", "epitome rerum romanarum": "Epitome of Roman History",
    "epitoma de tito livio": "Epitome of Roman History", "epitome of roman history": "Epitome of Roman History",
    # magic and esotericism (data/esoteric)
    "agrippa": "Three Books of Occult Philosophy", "occult philosophy": "Three Books of Occult Philosophy",
    "de occulta philosophia": "Three Books of Occult Philosophy", "three books": "Three Books of Occult Philosophy",
    "fourth book": "Fourth Book of Occult Philosophy", "agrippa's fourth book": "Fourth Book of Occult Philosophy",
    "arbatel": "Arbatel of Magic", "arbatel de magia veterum": "Arbatel of Magic",
    "abramelin": "The Book of Abramelin", "book of abramelin": "The Book of Abramelin",
    "sacred magic of abramelin": "The Book of Abramelin", "abra-melin": "The Book of Abramelin",
    "heptameron": "Heptameron", "magical elements": "Heptameron", "peter de abano": "Heptameron",
    "key of solomon": "The Key of Solomon", "greater key of solomon": "The Key of Solomon",
    "clavicula salomonis": "The Key of Solomon", "clavicle of solomon": "The Key of Solomon",
    "goetia": "Goetia", "ars goetia": "Goetia", "lemegeton": "Goetia", "lesser key of solomon": "Goetia",
    "theurgia": "Theurgia Goetia", "theurgia-goetia": "Theurgia Goetia", "paulina": "Ars Paulina",
    "art pauline": "Ars Paulina", "almadel": "Ars Almadel", "notoria": "Ars Notoria",
    "notory art": "Ars Notoria", "notory art of solomon": "Ars Notoria",
    "testament of solomon": "Testament of Solomon", "sword of moses": "The Sword of Moses",
    "pseudomonarchia": "Pseudomonarchia Daemonum", "pseudomonarchia daemonum": "Pseudomonarchia Daemonum",
    "weyer": "Pseudomonarchia Daemonum", "wier": "Pseudomonarchia Daemonum",
    "raziel": "Sepher Raziel", "sefer raziel": "Sepher Raziel", "book of raziel": "Sepher Raziel",
    "heptarchia": "De Heptarchia Mystica", "heptarchia mystica": "De Heptarchia Mystica",
    "monad": "The Hieroglyphic Monad", "hieroglyphic monad": "The Hieroglyphic Monad",
    "monas hieroglyphica": "The Hieroglyphic Monad", "dee's letter": "A Letter Apologeticall",
    "letter apologeticall": "A Letter Apologeticall",
    "demotic magical papyrus": "The Demotic Magical Papyrus", "demotic papyrus": "The Demotic Magical Papyrus",
    "magical papyrus": "The Demotic Magical Papyrus", "leiden papyrus": "The Demotic Magical Papyrus",
    "leyden papyrus": "The Demotic Magical Papyrus", "papyrus of london and leiden": "The Demotic Magical Papyrus",
    "demotic papyrus verso": "The Demotic Magical Papyrus, Verso",
    "demotic magical papyrus verso": "The Demotic Magical Papyrus, Verso",
    "magical papyrus verso": "The Demotic Magical Papyrus, Verso",
    "oration on the dignity of man": "Oration on the Dignity of Man", "dignity of man": "Oration on the Dignity of Man",
    "pico": "Oration on the Dignity of Man", "pico della mirandola": "Oration on the Dignity of Man",
    "de hominis dignitate": "Oration on the Dignity of Man",
    "mithraic ritual": "A Mithraic Ritual", "a mithraic ritual": "A Mithraic Ritual",
    "mithras liturgy": "A Mithraic Ritual", "mithraic liturgy": "A Mithraic Ritual", "mithriac ritual": "A Mithraic Ritual",
    "three books on life": "Three Books on Life", "de vita": "Three Books on Life", "ficino": "Three Books on Life",
    "de vita libri tres": "Three Books on Life", "marsilio ficino": "Three Books on Life",
    "ficino's apology": "Ficino's Apology", "antidote against epidemics": "Antidote against Epidemics",
    "ficino on the plague": "Antidote against Epidemics", "tranquillity of life": "On the Tranquillity of Life",
    # the alchemists (data/esoteric/alchemy.json)
    "turba": "Turba Philosophorum", "turba philosophorum": "Turba Philosophorum",
    "triumphal chariot": "The Triumphal Chariot of Antimony", "chariot of antimony": "The Triumphal Chariot of Antimony",
    "golden chain of homer": "The Golden Chain of Homer", "aurea catena homeri": "The Golden Chain of Homer",
    "coelum": "Coelum Philosophorum", "coelum philosophorum": "Coelum Philosophorum",
    "aurora of the philosophers": "The Aurora of the Philosophers", "tincture of the philosophers":
    "The Tincture of the Philosophers", "treasure of treasures": "The Treasure of Treasures for Alchemists",
    "sophic hydrolith": "The Sophic Hydrolith", "lambspring": "The Book of Lambspring",
    "book of lambspring": "The Book of Lambspring", "golden tripod": "The Golden Tripod",
    "twelve keys": "The Golden Tripod", "ordinal of alchemy": "The Ordinal of Alchemy",
    "new chemical light": "The New Chemical Light", "open entrance": "An Open Entrance to the Closed Palace of the King",
    "glory of the world": "The Glory of the World", "golden tractate": "The Golden Tractate of Hermes Trismegistus",
    "six keys of eudoxus": "The Six Keys of Eudoxus", "hermetic arcanum": "The Hermetic Arcanum",
    "mirror of alchemy": "The Mirror of Alchemy", "bosom book": "The Bosom Book of Sir George Ripley",
    "alkahest": "The Secret of the Immortal Liquor Called Alkahest", "golden calf": "Helvetius' Golden Calf",
    "kelly's stone": "The Stone of the Philosophers", "alchemical mass": "An Alchemical Mass",
    "celestial ruby": "A Brief Guide to the Celestial Ruby", "fount of chemical truth": "The Fount of Chemical Truth",
    "metamorphosis of metals": "The Metamorphosis of Metals", "all-wise doorkeeper": "The All-Wise Doorkeeper",
    # the author's name alone, in any of its forms, is his main work here
    "ptolemy": "Tetrabiblos", "claudius ptolemy": "Tetrabiblos", "claudius ptolemaeus": "Tetrabiblos",
    "ptolemaeus": "Tetrabiblos", "claudius ptolemy tetrabiblos": "Tetrabiblos",
    "lilly": "Lilly's Introduction to Astrology", "william lilly": "Lilly's Introduction to Astrology",
    "christian astrology": "Lilly's Introduction to Astrology",
    "introduction to astrology": "Lilly's Introduction to Astrology",
    "lilly appendix": "Lilly's Introduction to Astrology, Appendix",
    "sepharial": "Sepharial's Astrology", "sepharial astrology": "Sepharial's Astrology",
    # Aesop (Townsend), one chapter a fable
    "aesop": "Aesop's Fables", "aesops fables": "Aesop's Fables", "aesop's fables": "Aesop's Fables",
    "fables": "Aesop's Fables", "fables of aesop": "Aesop's Fables", "aesop fables": "Aesop's Fables",
    # The Arthurian legend (scripts/build_arthurian.py)
    "malory": "Le Morte d'Arthur",
    "morte d'arthur": "Le Morte d'Arthur",
    "morte darthur": "Le Morte d'Arthur",
    "le morte darthur": "Le Morte d'Arthur",
    "the morte d'arthur": "Le Morte d'Arthur",
    "erec": "Erec and Enide",
    "erec et enide": "Erec and Enide",
    "cliges": "Cligès",
    "cligès": "Cligès",
    "yvain": "Yvain, the Knight with the Lion",
    "knight with the lion": "Yvain, the Knight with the Lion",
    "the knight with the lion": "Yvain, the Knight with the Lion",
    "lancelot": "Lancelot, the Knight of the Cart",
    "knight of the cart": "Lancelot, the Knight of the Cart",
    "the knight of the cart": "Lancelot, the Knight of the Cart",
    "parsifal": "Parzival",
    "wolfram": "Parzival",
    "high history": "The High History of the Holy Graal",
    "high history of the holy graal": "The High History of the Holy Graal",
    "perlesvaus": "The High History of the Holy Graal",
    "queste": "The Quest of the Holy Grail",
    "quest of the holy grail": "The Quest of the Holy Grail",
    "queste del saint graal": "The Quest of the Holy Grail",
    "the quest": "The Quest of the Holy Grail",
    "tristan": "Tristan and Iseult",
    "tristan and isolde": "Tristan and Iseult",
    "romance of tristan and iseult": "Tristan and Iseult",
    "bedier": "Tristan and Iseult",
    "gawain": "Sir Gawain and the Green Knight",
    "sggk": "Sir Gawain and the Green Knight",
    "gawain and the green knight": "Sir Gawain and the Green Knight",
    "green knight": "Sir Gawain and the Green Knight",
    "marie de france": "Lays of Marie de France",
    "lais of marie de france": "Lays of Marie de France",
    "lays": "Lays of Marie de France",
    "geoffrey of monmouth": "Geoffrey of Monmouth, History of the Kings of Britain",
    "geoffrey": "Geoffrey of Monmouth, History of the Kings of Britain",
    "history of the kings of britain": "Geoffrey of Monmouth, History of the Kings of Britain",
    "historia regum britanniae": "Geoffrey of Monmouth, History of the Kings of Britain",
    "wace": "Wace, Roman de Brut",
    "roman de brut": "Wace, Roman de Brut",
    "layamon": "Layamon's Brut",
    "lawman": "Layamon's Brut",
    "layamon's brut": "Layamon's Brut",
    "nennius": "Nennius, History of the Britons",
    "historia brittonum": "Nennius, History of the Britons",
    "history of the britons": "Nennius, History of the Britons",
    "libeaus": "Sir Libeaus Desconus",
    "libeaus desconus": "Sir Libeaus Desconus",
    "fair unknown": "Sir Libeaus Desconus",
    "launfal": "Sir Launfal",
    "tarn wadeling": "The Adventures of Arthur at the Tarn Wadeling",
    "awntyrs": "The Adventures of Arthur at the Tarn Wadeling",
    # ...and in Middle English (scripts/build_english.py), cited by line
    "lancelot of the laik": "Lancelot of the Laik", "laik": "Lancelot of the Laik",
    "tristrem": "Sir Tristrem", "sir tristrem": "Sir Tristrem",
    "arthour and merlin": "Of Arthour and of Merlin", "of arthour and merlin": "Of Arthour and of Merlin",
    "arthour": "Of Arthour and of Merlin",
    "gawayn": "Sir Gawayn and the Grene Knyȝt", "sir gawayn": "Sir Gawayn and the Grene Knyȝt",
    "gawayne": "Sir Gawayn and the Grene Knyȝt", "grene knyght": "Sir Gawayn and the Grene Knyȝt",
    "sir gawayn and the grene knyght": "Sir Gawayn and the Grene Knyȝt",
    "gawain middle english": "Sir Gawayn and the Grene Knyȝt",
    # Medieval English poetry (scripts/build_english.py; the Faerie Queene and the Canterbury Tales from
    # scripts/build_arthurian.py), cited by line ("Sir Orfeo 233", "Troilus 3:1")
    "canterbury tales": "The Canterbury Tales", "canterbury": "The Canterbury Tales",
    "chaucer": "The Canterbury Tales",
    "troilus": "Troilus and Criseyde", "troilus and criseyde": "Troilus and Criseyde",
    "house of fame": "The House of Fame", "hous of fame": "The House of Fame",
    "legend of good women": "The Legend of Good Women", "lgw": "The Legend of Good Women",
    "romaunt of the rose": "The Romaunt of the Rose", "romaunt": "The Romaunt of the Rose",
    "book of the duchess": "The Book of the Duchess", "book of the duchesse": "The Book of the Duchess",
    "parliament of fowls": "The Parliament of Fowls", "parlement of foules": "The Parliament of Fowls",
    "anelida": "Anelida and Arcite",
    "chaucer's shorter poems": "Chaucer's Shorter Poems", "chaucer shorter poems": "Chaucer's Shorter Poems",
    "chaucer minor poems": "Chaucer's Shorter Poems", "chaucers shorter poems": "Chaucer's Shorter Poems",
    "faerie queene": "The Faerie Queene", "faerie queen": "The Faerie Queene", "fairy queen": "The Faerie Queene",
    "spenser": "The Faerie Queene",
    "confessio amantis": "Confessio Amantis", "confessio": "Confessio Amantis", "gower": "Confessio Amantis",
    "in praise of peace": "In Praise of Peace",
    "piers plowman": "Piers Plowman", "piers ploughman": "Piers Plowman", "langland": "Piers Plowman",
    "vision of piers plowman": "Piers Plowman",
    "plowman's crede": "Pierce the Ploughman's Crede", "ploughman's crede": "Pierce the Ploughman's Crede",
    "creed of piers ploughman": "Pierce the Ploughman's Crede", "plowmans crede": "Pierce the Ploughman's Crede",
    "the pearl": "Pearl", "purity": "Cleanness",
    "havelok": "Havelok the Dane", "lay of havelok": "Havelok the Dane",
    "horn": "King Horn",
    "sowdone": "The Sowdone of Babylone", "sowdone of babylone": "The Sowdone of Babylone",
    "sultan of babylon": "The Sowdone of Babylone",
    "torrent": "Torrent of Portyngale", "torrent of portugal": "Torrent of Portyngale",
    "wright's chaste wife": "The Wright's Chaste Wife", "wrights chaste wife": "The Wright's Chaste Wife",
    "chaste wife": "The Wright's Chaste Wife",
    "orfeo": "Sir Orfeo",
    "dancers of colbek": "The Dancers of Colbek", "handlyng synne": "The Dancers of Colbek",
    "york harrowing of hell": "The York Play of the Harrowing of Hell",
    "york play": "The York Play of the Harrowing of Hell",
    "towneley noah": "The Towneley Play of Noah", "towneley play": "The Towneley Play of Noah",
    "wakefield noah": "The Towneley Play of Noah",
    "minot": "Political Poems",
    "middle english lyrics": "Middle English Lyrics", "me lyrics": "Middle English Lyrics",
    "bruce": "The Bruce", "barbour": "The Bruce", "the brus": "The Bruce",
    "blind hary": "Wallace", "the wallace": "Wallace",
    "plowman's tale": "The Plowman's Tale", "plowmans tale": "The Plowman's Tale",
    "letter of cupid": "The Letter of Cupid", "hoccleve": "The Letter of Cupid",
    "black knight": "The Complaint of the Black Knight", "lydgate": "The Complaint of the Black Knight",
    "complaint of the black knight": "The Complaint of the Black Knight",
    "belle dame sans mercy": "La Belle Dame sans Mercy", "la belle dame": "La Belle Dame sans Mercy",
    "testament of cresseid": "The Testament of Cresseid", "henryson": "The Testament of Cresseid",
    "cuckoo and the nightingale": "The Cuckoo and the Nightingale", "clanvowe": "The Cuckoo and the Nightingale",
    "flower and the leaf": "The Flower and the Leaf", "assembly of ladies": "The Assembly of Ladies",
    "court of love": "The Court of Love", "chaucerian shorter poems": "Chaucerian Shorter Poems",
    # the N-Town plays, Lydgate, the Tudor poets, the Scots makars
    "ludus coventriae": "Ludus Coventriae", "n-town plays": "Ludus Coventriae", "n town plays": "Ludus Coventriae",
    "ntown": "Ludus Coventriae", "coventry mysteries": "Ludus Coventriae", "n-town": "Ludus Coventriae",
    "disguising at hertford": "The Disguising at Hertford", "hertford": "The Disguising at Hertford",
    "skelton": "Skelton's Shorter Poems", "skeltons shorter poems": "Skelton's Shorter Poems",
    "bowge of courte": "The Bowge of Courte", "phyllyp sparowe": "Phyllyp Sparowe", "philip sparrow": "Phyllyp Sparowe",
    "elynour rummynge": "Elynour Rummynge", "elinor rumming": "Elynour Rummynge", "ware the hauke": "Ware the Hauke",
    "magnyfycence": "Magnyfycence", "magnificence": "Magnyfycence", "colyn cloute": "Colyn Cloute",
    "colin clout": "Colyn Cloute", "garlande of laurell": "The Garlande of Laurell",
    "garland of laurel": "The Garlande of Laurell", "speke parrot": "Speke, Parrot", "speak parrot": "Speke, Parrot",
    "why come ye nat to courte": "Why Come Ye Nat to Courte", "why come ye not to court": "Why Come Ye Nat to Courte",
    "replycacion": "A Replycacion", "duke of albany": "How the Douty Duke of Albany Ran Away",
    "pastime of pleasure": "The Pastime of Pleasure", "hawes": "The Pastime of Pleasure",
    "example of vertu": "The Example of Vertu", "example of virtue": "The Example of Vertu",
    "hawes's shorter poems": "Hawes's Shorter Poems", "hawes shorter poems": "Hawes's Shorter Poems",
    "conversion of swearers": "Hawes's Shorter Poems", "comfort of lovers": "Hawes's Shorter Poems",
    "cocke lorelles bote": "Cocke Lorelles Bote", "cock lorell": "Cocke Lorelles Bote",
    "cocke lorell": "Cocke Lorelles Bote",
    # (plain "methodius" is Methodius of Olympus's Banquet; this is the "Pseudo-Methodius" prophecy in English verse)
    "revelations of methodius": "The Revelations of Methodius", "pseudo-methodius": "The Revelations of Methodius",
    # ("pseudo-methodius" stays the verse, as announced; the prose Apocalypse itself, Greek and Latin, is in charles)
    "pseudo methodius": "The Revelations of Methodius", "methodius revelations": "The Revelations of Methodius",
    "apocalypse of methodius": "Apocalypse of Pseudo-Methodius", "greek pseudo-methodius": "Apocalypse of Pseudo-Methodius",
    "latin pseudo-methodius": "Apocalypse of Pseudo-Methodius (Latin)",
    "apocalypse of pseudo-methodius latin": "Apocalypse of Pseudo-Methodius (Latin)",
    "metrical methodius": "The Revelations of Methodius",
    "lyndsay": "Lyndsay's Poems", "lindsay": "Lyndsay's Poems", "david lyndsay": "Lyndsay's Poems",
    "thrie estaitis": "Lyndsay's Poems", "bellenden": "Bellenden's Poems", "james v": "Poems of King James V",
    "peblis to the play": "Poems of King James V", "christis kirk": "Poems of King James V",
    "maitland": "Maitland's Poems", "alexander scott": "Alexander Scott's Poems",
    "montgomerie": "Montgomerie's Poems", "cherrie and the slae": "Montgomerie's Poems",
    # Shakespeare (scripts/build_shakespeare.py); his Julius Caesar is named for him, as Suetonius has the title
    "julius caesar shakespeare": "Shakespeare: Julius Caesar", "shakespeare julius caesar": "Shakespeare: Julius Caesar",
    "shakespeare's julius caesar": "Shakespeare: Julius Caesar", "jc": "Shakespeare: Julius Caesar",
    "pericles prince of tyre": "Pericles, Prince of Tyre", "pericles, prince of tyre": "Pericles, Prince of Tyre",
    "lear": "King Lear", "r&j": "Romeo and Juliet", "romeo": "Romeo and Juliet", "romeo & juliet": "Romeo and Juliet",
    "antony & cleopatra": "Antony and Cleopatra", "tempest": "The Tempest", "midsummer": "A Midsummer Night's Dream",
    "midsummer night's dream": "A Midsummer Night's Dream", "a midsummer nights dream": "A Midsummer Night's Dream",
    "midsummer nights dream": "A Midsummer Night's Dream", "mnd": "A Midsummer Night's Dream",
    "merchant of venice": "The Merchant of Venice", "merry wives": "The Merry Wives of Windsor",
    "merry wives of windsor": "The Merry Wives of Windsor", "taming of the shrew": "The Taming of the Shrew",
    "the shrew": "The Taming of the Shrew", "comedy of errors": "The Comedy of Errors",
    "two gentlemen of verona": "The Two Gentlemen of Verona", "two noble kinsmen": "The Two Noble Kinsmen",
    "winter's tale": "The Winter's Tale", "winters tale": "The Winter's Tale", "the winters tale": "The Winter's Tale",
    "much ado": "Much Ado About Nothing", "alls well that ends well": "All's Well That Ends Well",
    "all's well": "All's Well That Ends Well", "loves labors lost": "Love's Labor's Lost",
    "love's labour's lost": "Love's Labor's Lost", "loves labours lost": "Love's Labor's Lost",
    "1 henry iv": "Henry IV, Part 1", "2 henry iv": "Henry IV, Part 2", "henry iv part 1": "Henry IV, Part 1",
    "henry iv part 2": "Henry IV, Part 2", "1 henry vi": "Henry VI, Part 1", "2 henry vi": "Henry VI, Part 2",
    "3 henry vi": "Henry VI, Part 3", "henry vi part 1": "Henry VI, Part 1", "henry vi part 2": "Henry VI, Part 2",
    "henry vi part 3": "Henry VI, Part 3", "henry 5": "Henry V", "henry 8": "Henry VIII", "richard 2": "Richard II",
    "richard 3": "Richard III", "timon of athens": "Timon of Athens",
    "troilus and cressida": "Troilus and Cressida", "sonnets": "Shakespeare's Sonnets",
    "shakespeare's sonnets": "Shakespeare's Sonnets", "shakespeares sonnets": "Shakespeare's Sonnets",
    "sonnet": "Shakespeare's Sonnets", "rape of lucrece": "Lucrece", "the rape of lucrece": "Lucrece",
    "phoenix and the turtle": "The Phoenix and Turtle", "the phoenix and the turtle": "The Phoenix and Turtle",
    "phoenix and turtle": "The Phoenix and Turtle",
    # the Auchinleck manuscript
    "beues": "Sir Beues of Hamtoun", "bevis": "Sir Beues of Hamtoun", "bevis of hampton": "Sir Beues of Hamtoun",
    "sir bevis": "Sir Beues of Hamtoun", "guy": "Guy of Warwick", "guy of warwick": "Guy of Warwick",
    "amis": "Amis and Amiloun", "amis and amiloun": "Amis and Amiloun", "degare": "Sir Degare",
    "floris": "Floris and Blancheflour", "floris and blancheflour": "Floris and Blancheflour",
    "le freine": "Lay le Freine", "lai le freine": "Lay le Freine", "freine": "Lay le Freine",
    "seven sages": "The Seven Sages of Rome", "seven sages of rome": "The Seven Sages of Rome",
    "king of tars": "The King of Tars", "otuel": "Otuel a Knight", "roland and vernagu": "Roland and Vernagu",
    "reinbrun": "Reinbroun", "horn childe": "Horn Childe and Maiden Rimnild",
    "richard coer de lyon": "King Richard", "simonie": "The Simonie",
    "short metrical chronicle": "The Short English Metrical Chronicle",
    "speculum gy": "Speculum Gy de Warewyke", "thrush and the nightingale": "The Thrush and the Nightingale",
    "body and soul": "The Debate of the Body and the Soul",
    "debate of the body and the soul": "The Debate of the Body and the Soul",
    "kyng alisaunder": "Kyng Alisaunder", "king alisaunder": "Kyng Alisaunder", "alisaunder": "Kyng Alisaunder",
    "pope gregory": "The Legend of Pope Gregory", "seynt katerine": "Seynt Katerine",
    "seynt mergrete": "Seynt Mergrete", "peniworth of witt": "A Peniworth of Witt",
    "four foes of mankind": "The Four Foes of Mankind", "st patrick's purgatory": "St Patrick's Purgatory",
    # Two books of beasts (scripts/build_beasts.py)
    "bestiary": "Physiologus", "the physiologus": "Physiologus",
    "reynard": "Reynard the Fox", "history of reynard the fox": "Reynard the Fox", "reynart": "Reynard the Fox",
    # Percy's Reliques (scripts/build_percy.py), a chapter a poem
    "percy": "Percy's Reliques", "percys reliques": "Percy's Reliques", "percy reliques": "Percy's Reliques",
    "reliques": "Percy's Reliques", "reliques of ancient english poetry": "Percy's Reliques",
    "percy's reliques of ancient english poetry": "Percy's Reliques",
    # More fables (scripts/build_fables.py), one chapter a fable
    "fables of phaedrus": "Fables of Phaedrus", "phaedrus fables": "Fables of Phaedrus",   # ("phaedrus": Plato's)
    "la fontaine": "Fables of La Fontaine", "lafontaine": "Fables of La Fontaine",
    "fables of la fontaine": "Fables of La Fontaine", "bidpai": "Fables of Bidpai", "pilpay": "Fables of Bidpai",
    "hitopadesa": "Fables from the Hitopadesa", "krylov": "Fables of Krylov", "krilof": "Fables of Krylov",
    "yriarte": "Fables of Yriarte", "iriarte": "Fables of Yriarte",
    # The Grimms' Household Tales (Hunt), one chapter a tale
    "grimm": "Grimm's Household Tales", "grimms": "Grimm's Household Tales", "grimm's": "Grimm's Household Tales",
    "grimms fairy tales": "Grimm's Household Tales", "grimm's fairy tales": "Grimm's Household Tales",
    "household tales": "Grimm's Household Tales", "grimm's household tales": "Grimm's Household Tales",
    "grimms household tales": "Grimm's Household Tales", "kinder und hausmarchen": "Grimm's Household Tales",
    # 36 Lessons of Vivec
    "vivec": "Vivec",
    "lessons of vivec": "Vivec",
    "36 lessons of vivec": "Vivec",
    "sermons of vivec": "Vivec",
    # Delphi
    "delphic maxims": "Delphic Maxims",
    "delphi maxims": "Delphic Maxims",
    "maxims": "Delphic Maxims",
    "delphic oracles": "Oracular Statements",
    "delphi oracles": "Oracular Statements",
    "oracular statements": "Oracular Statements",
    "pythia": "Oracular Statements",
    "pythian oracles": "Oracular Statements",
    # ── Church Fathers (patristics) ────────────────────────────────────────────
    # the councils (church_councils.json)
    "council of nicea": "Council of Nicaea", "first council of nicaea": "Council of Nicaea", "nicaea": "Council of Nicaea",
    "nicene canons": "Canons of Nicaea", "canons of nicea": "Canons of Nicaea",
    "constantinople i": "First Council of Constantinople", "first council of constantinople": "First Council of Constantinople",
    "constantinople ii": "Second Council of Constantinople", "constantinople iii": "Third Council of Constantinople",
    "chalcedon": "Council of Chalcedon", "ephesus": "Council of Ephesus",
    "council in trullo": "Canons of the Council in Trullo", "canons of trullo": "Canons of the Council in Trullo",
    "quinisext": "Canons of the Council in Trullo", "quinisext council": "Canons of the Council in Trullo",
    "african code": "Canons of Carthage", "code of canons of the african church": "Canons of Carthage",
    "second council of nicea": "Second Council of Nicaea", "nicaea ii": "Second Council of Nicaea",
    "seventh ecumenical council": "Second Council of Nicaea",
    "apostolical canons": "Apostolic Canons", "canons of the apostles": "Apostolic Canons",
    # ANF 7-9 additions
    "constitutions of the holy apostles": "Apostolic Constitutions",
    "liturgy of james": "Liturgy of St. James", "liturgy of st james": "Liturgy of St. James",
    "liturgy of mark": "Liturgy of St. Mark", "liturgy of st mark": "Liturgy of St. Mark",
    "addai and mari": "Liturgy of Addai and Mari", "anaphora of addai and mari": "Liturgy of Addai and Mari",
    "doctrine of addai": "Doctrine of Addai", "addai": "Doctrine of Addai", "chronicle of edessa": "Chronicle of Edessa", "chronicon edessenum": "Chronicle of Edessa", "teaching of addai": "The Teaching of Addaeus the Apostle",
    "mara bar serapion": "Letter of Mara, Son of Serapion", "letter of mara bar serapion": "Letter of Mara, Son of Serapion",
    "testament of abraham": "The Testament of Abraham: First Version",
    "nativity hymns": "Hymns on the Nativity", "epiphany hymns": "Hymns for the Feast of the Epiphany",
    # Budge's Paradise of the Holy Fathers, Vol. II (desert_fathers.json)
    "desert fathers": "Sayings of the Desert Fathers", "sayings of the fathers": "Sayings of the Desert Fathers",
    "sayings of the holy fathers": "Sayings of the Desert Fathers", "apophthegmata": "Sayings of the Desert Fathers",
    "apophthegmata patrum": "Sayings of the Desert Fathers", "paradise of the fathers": "Sayings of the Desert Fathers",
    "paradise of the holy fathers": "Sayings of the Desert Fathers",
    "paradise of palladius": "The Paradise of Palladius",
    "rule of pachomius": "The Rule of Pachomius", "pachomian rule": "The Rule of Pachomius",
    "history of the monks": "The History of the Monks of Egypt", "historia monachorum": "The History of the Monks of Egypt",
    "history of the monks of egypt": "The History of the Monks of Egypt",
    # the Philokalia (philokalia.json)
    "chapters on love": "Four Hundred Texts on Love", "four hundred chapters on love": "Four Hundred Texts on Love",
    "on prayer evagrios": "On Prayer: One Hundred and Fifty-Three Texts (Evagrios the Solitary)",
    "on the spiritual law": "On the Spiritual Law: Two Hundred Texts",
    "on watchfulness and holiness": "On Watchfulness and Holiness (Hesychios the Priest)",
    "gnomic anthology": "A Gnomic Anthology (Ilias the Presbyter)",
    "treasury of divine knowledge": "A Treasury of Divine Knowledge",
    "hagioretic tome": "The Declaration of the Holy Mountain in Defense of Those who Devoutly Practice A Life of Stillness",
    "exhortation to the heathen": "Exhortation to the Heathen",
    "protrepticus": "Exhortation to the Heathen",
    "the instructor": "The Instructor",
    "paedagogus": "The Instructor",
    "stromateis": "Stromateis", "stromata": "Stromateis", "miscellanies": "Stromateis",
    "eclogae propheticae": "Selections from the Prophetic Scriptures", "prophetic eclogues": "Selections from the Prophetic Scriptures",
    "prophetic selections": "Selections from the Prophetic Scriptures", "eclogae": "Selections from the Prophetic Scriptures",
    "apologeticum": "Apology",
    "on the prescription of heretics": "On the Prescription of Heretics",
    "de praescriptione": "On the Prescription of Heretics",
    "against marcion": "Against Marcion", "adversus marcionem": "Against Marcion",
    "de anima tert": "On the Soul",
    "on the resurrection of the flesh": "On the Resurrection of the Flesh",
    "on baptism": "On Baptism", "on repentance": "On Repentance",
    "scorpiace": "Scorpiace", "against hermogenes": "Against Hermogenes",
    "against praxeas": "Against Praxeas",
    "de principiis": "De Principiis", "on first principles": "De Principiis",
    "peri archon": "De Principiis",
    "against celsus": "Against Celsus", "contra celsum": "Against Celsus",
    "philocalia": "Philocalia",
    "on the incarnation": "On the Incarnation", "de incarnatione": "On the Incarnation",
    "discourses against the arians": "Discourses Against the Arians",
    "orations against the arians": "Discourses Against the Arians",
    "life of antony": "Life of Antony", "vita antonii": "Life of Antony",
    "on the decrees of nicaea": "On the Decrees of Nicaea",
    "de decretis": "On the Decrees of Nicaea",
    "letters of athanasius": "Letters of Athanasius",
    "hexaemeron": "Hexaemeron", "on the six days": "Hexaemeron",
    "de spiritu sancto": "On the Holy Spirit",
    "letters of basil": "Letters of Basil",
    "address to young men": "Address to Young Men",
    "on the soul and the resurrection": "On the Soul and the Resurrection",
    "the great catechism": "The Great Catechism",
    "oratio catechetica": "The Great Catechism",
    "on the making of man": "On the Making of Man",
    "de opificio hominis": "On the Making of Man",
    "life of macrina": "Life of Macrina",
    "against eunomius": "Against Eunomius",
    "letters of gregory of nyssa": "Letters of Gregory of Nyssa",
    "orations": "Orations", "theological orations": "Orations",
    "orations against julian": "Orations Against Julian",
    "letters of gregory nazianzen": "Letters of Gregory Nazianzen",
    "homilies on matthew": "Homilies on Matthew",
    "homilies on john": "Homilies on John",
    "homilies on acts": "Homilies on Acts",
    "homilies on romans": "Homilies on Romans",
    "homilies on 1 corinthians": "Homilies on 1 Corinthians",
    "homilies on 2 corinthians": "Homilies on 2 Corinthians",
    "homilies on ephesians": "Homilies on Ephesians",
    "homilies on philippians": "Homilies on Philippians",
    "homilies on colossians": "Homilies on Colossians",
    "homilies on hebrews": "Homilies on Hebrews",
    "homilies on the statues": "Homilies on the Statues",
    "on the priesthood": "On the Priesthood", "de sacerdotio": "On the Priesthood",
    "confessiones": "Confessions",
    "city of god": "City of God", "de civitate dei": "City of God",
    "on christian doctrine": "On Christian Doctrine",
    "de doctrina christiana": "On Christian Doctrine",
    "enchiridion": "Enchiridion",
    "letters of augustine": "Letters of Augustine",
    "on nature and grace": "On Nature and Grace",
    "on the spirit and the letter": "On the Spirit and the Letter",
    "de spiritu et littera": "On the Spirit and the Letter",
    "on the morals of the catholic church": "On the Morals of the Catholic Church",
    "letters of jerome": "Letters",
    "lives of illustrious men": "Lives of Illustrious Men",
    "de viris illustribus": "Lives of Illustrious Men",
    "against jovinianus": "Against Jovinianus",
    "adversus jovinianum": "Against Jovinianus",
    "commentary on daniel": "Commentary on Daniel",
    "against nestorius": "Against Nestorius",
    "adversus nestorii blasphemias": "Against Nestorius",
    "commentary on luke": "Commentary on Luke",
    "that christ is one": "That Christ is One",
    "quod unus sit christus": "That Christ is One",
    "scholia on the incarnation": "Scholia on the Incarnation",
    "sermons of leo": "Sermons",
    "letters of leo": "Letters of Leo",
    "tome to flavian": "Letters of Leo", "tome": "Letters of Leo",
    "exposition of the orthodox faith": "Exposition of the Orthodox Faith",
    "orthodox faith": "Exposition of the Orthodox Faith",
    "de fide orthodoxa": "Exposition of the Orthodox Faith",
    "discourses to hypatius": "Discourses to Hypatius",
    "against mani": "Against Mani",
    "nisibene hymns": "Nisibene Hymns",
    "dialogues": "Dialogues",
    "pastoral rule": "Pastoral Rule", "regula pastoralis": "Pastoral Rule",
    # The Glossa Ordinaria, a book a book of the Bible (scripts/build_glossa.py)
    "glossa jonah": "Glossa Ordinaria on Jonah", "glossa ordinaria jonah": "Glossa Ordinaria on Jonah",
    "glossa on jonah": "Glossa Ordinaria on Jonah",
    "glossa hosea": "Glossa Ordinaria on Hosea", "glossa ordinaria hosea": "Glossa Ordinaria on Hosea",
    "glossa on hosea": "Glossa Ordinaria on Hosea", "glossa osee": "Glossa Ordinaria on Hosea",
    "glossa joel": "Glossa Ordinaria on Joel", "glossa ordinaria joel": "Glossa Ordinaria on Joel",
    "glossa on joel": "Glossa Ordinaria on Joel",
    "glossa amos": "Glossa Ordinaria on Amos", "glossa ordinaria amos": "Glossa Ordinaria on Amos",
    "glossa on amos": "Glossa Ordinaria on Amos",
    "glossa obadiah": "Glossa Ordinaria on Obadiah", "glossa ordinaria obadiah": "Glossa Ordinaria on Obadiah",
    "glossa on obadiah": "Glossa Ordinaria on Obadiah", "glossa abdias": "Glossa Ordinaria on Obadiah",
    "glossa micah": "Glossa Ordinaria on Micah", "glossa ordinaria micah": "Glossa Ordinaria on Micah",
    "glossa on micah": "Glossa Ordinaria on Micah", "glossa micheas": "Glossa Ordinaria on Micah",
    "glossa nahum": "Glossa Ordinaria on Nahum", "glossa ordinaria nahum": "Glossa Ordinaria on Nahum",
    "glossa on nahum": "Glossa Ordinaria on Nahum", "glossa naum": "Glossa Ordinaria on Nahum",
    "glossa habakkuk": "Glossa Ordinaria on Habakkuk", "glossa ordinaria habakkuk": "Glossa Ordinaria on Habakkuk",
    "glossa on habakkuk": "Glossa Ordinaria on Habakkuk", "glossa habacuc": "Glossa Ordinaria on Habakkuk",
    "glossa zephaniah": "Glossa Ordinaria on Zephaniah", "glossa ordinaria zephaniah": "Glossa Ordinaria on Zephaniah",
    "glossa on zephaniah": "Glossa Ordinaria on Zephaniah", "glossa sophonias": "Glossa Ordinaria on Zephaniah",
    "glossa haggai": "Glossa Ordinaria on Haggai", "glossa ordinaria haggai": "Glossa Ordinaria on Haggai",
    "glossa on haggai": "Glossa Ordinaria on Haggai", "glossa aggeus": "Glossa Ordinaria on Haggai",
    "glossa zechariah": "Glossa Ordinaria on Zechariah", "glossa ordinaria zechariah": "Glossa Ordinaria on Zechariah",
    "glossa on zechariah": "Glossa Ordinaria on Zechariah", "glossa zacharias": "Glossa Ordinaria on Zechariah",
    "glossa malachi": "Glossa Ordinaria on Malachi", "glossa ordinaria malachi": "Glossa Ordinaria on Malachi",
    "glossa on malachi": "Glossa Ordinaria on Malachi", "glossa malachias": "Glossa Ordinaria on Malachi",
    "glossa ruth": "Glossa Ordinaria on Ruth", "glossa ordinaria ruth": "Glossa Ordinaria on Ruth",
    "glossa on ruth": "Glossa Ordinaria on Ruth",
    **{f"{p} {b}": "Glossa Ordinaria on Esther" for p in ("glossa", "glossa ordinaria", "glossa on") for b in ("esther", "hester")},
    **{f"{p} {b}": "Glossa Ordinaria on Genesis" for p in ("glossa", "glossa ordinaria", "glossa on") for b in ("genesis", "gen", "gn", "ge")},
    # (the KJV's names first, as the shelf has them; the Latin Bible's where they don't clash: its 1-4 Kings are the
    # KJV's 1-2 Samuel and 1-2 Kings, its 1 Esdras the KJV's Ezra, its 3-4 Esdras the KJV's 1-2 Esdras)
    **{f"{p} {b}": f"Glossa Ordinaria on {book}" for p in ("glossa", "glossa ordinaria", "glossa on")
       for book, names in (("Exodus", ("exodus", "exod", "ex")), ("Leviticus", ("leviticus", "lev", "lv")),
                           ("Numbers", ("numbers", "num", "nm")), ("Deuteronomy", ("deuteronomy", "deut", "dt")),
                           ("Joshua", ("joshua", "josh", "josue", "jos")), ("Judges", ("judges", "judg", "jdg")),
                           ("1 Samuel", ("1 samuel", "1 sam", "1sam", "1 sm", "first samuel")),
                           ("2 Samuel", ("2 samuel", "2 sam", "2sam", "2 sm", "second samuel")),
                           ("1 Kings", ("1 kings", "1 kgs", "1kgs", "3 kings", "first kings")),
                           ("2 Kings", ("2 kings", "2 kgs", "2kgs", "4 kings", "second kings")),
                           ("1 Chronicles", ("1 chronicles", "1 chron", "1 chr", "1 paralipomenon", "1 par")),
                           ("2 Chronicles", ("2 chronicles", "2 chron", "2 chr", "2 paralipomenon", "2 par")),
                           ("Prayer of Manasseh", ("prayer of manasseh", "prayer of manasses", "manasseh", "manasses",
                                                   "pr man", "prman")),
                           ("Ezra", ("ezra", "ezr")), ("Nehemiah", ("nehemiah", "neh", "nehemias")),
                           ("1 Esdras", ("1 esdras", "1 esd", "3 esdras")), ("2 Esdras", ("2 esdras", "2 esd", "4 esdras")),
                           ("Tobit", ("tobit", "tob", "tobias", "tb")), ("Judith", ("judith", "jdt")),
                           ("Jeremiah", ("jeremiah", "jer", "jeremias")), ("Baruch", ("baruch", "bar")),
                           ("Ezekiel", ("ezekiel", "ezek", "eze", "ezechiel")), ("Daniel", ("daniel", "dan", "dn")),
                           ("Song of the Three Children", ("song of the three children", "song of the three",
                                                           "prayer of azariah", "prayer of azarias", "sg3")),
                           ("Susanna", ("susanna", "sus")), ("Bel and the Dragon", ("bel and the dragon", "bel")),
                           ("1 Maccabees", ("1 maccabees", "1 macc", "1 mac", "1 machabees")),
                           ("2 Maccabees", ("2 maccabees", "2 macc", "2 mac", "2 machabees")),
                           ("Matthew", ("matthew", "matt", "mt", "mat")), ("Mark", ("mark", "mk", "mrk", "mar")),
                           ("Luke", ("luke", "lk", "luk")),
                           ("John", ("john", "jn", "jhn", "joh")),
                           ("Acts", ("acts", "acts of the apostles", "act")),
                           ("Romans", ("romans", "rom", "rm")),
                           ("1 Corinthians", ("1 corinthians", "1 cor", "1cor", "first corinthians")),
                           ("2 Corinthians", ("2 corinthians", "2 cor", "2cor", "second corinthians")),
                           ("Galatians", ("galatians", "gal")), ("Ephesians", ("ephesians", "eph")),
                           ("Philippians", ("philippians", "phil", "php")), ("Colossians", ("colossians", "col")),
                           ("1 Thessalonians", ("1 thessalonians", "1 thess", "1 thes", "1thess")),
                           ("2 Thessalonians", ("2 thessalonians", "2 thess", "2 thes", "2thess")),
                           ("1 Timothy", ("1 timothy", "1 tim", "1tim")), ("2 Timothy", ("2 timothy", "2 tim", "2tim")),
                           ("Titus", ("titus", "tit")), ("Philemon", ("philemon", "phlm", "philem")),
                           ("Hebrews", ("hebrews", "heb")), ("James", ("james", "jas")),
                           ("1 Peter", ("1 peter", "1 pet", "1pet")), ("2 Peter", ("2 peter", "2 pet", "2pet")),
                           ("1 John", ("1 john", "1 jn", "1jn")), ("2 John", ("2 john", "2 jn", "2jn")),
                           ("3 John", ("3 john", "3 jn", "3jn")), ("Jude", ("jude", "jud")),
                           ("Revelation", ("revelation", "rev", "apocalypse", "apoc", "revelations")))
       for b in names},
    **{f"{p} {b}": "Glossa Ordinaria on Job" for p in ("glossa", "glossa ordinaria", "glossa on") for b in ("job", "jb", "iob")},
    **{f"{p} {b}": "Glossa Ordinaria on Proverbs" for p in ("glossa", "glossa ordinaria", "glossa on") for b in ("proverbs", "prov", "prv", "pr")},
    **{f"{p} {b}": "Glossa Ordinaria on Wisdom of Solomon" for p in ("glossa", "glossa ordinaria", "glossa on")
       for b in ("wisdom", "wisdom of solomon", "wis", "wisd", "book of wisdom")},
    **{f"{p} {b}": "Glossa Ordinaria on Sirach" for p in ("glossa", "glossa ordinaria", "glossa on")
       for b in ("sirach", "ecclesiasticus", "sir", "ecclus", "ben sira", "wisdom of sirach")},
    **{f"{p} {b}": "Glossa Ordinaria on Song of Solomon" for p in ("glossa", "glossa ordinaria", "glossa on")
       for b in ("song", "song of songs", "song of solomon", "canticles", "canticle of canticles")},
    **{f"{p} {b}": "Glossa Ordinaria on Ecclesiastes" for p in ("glossa", "glossa ordinaria", "glossa on")
       for b in ("ecclesiastes", "eccl", "eccles", "qoheleth", "qohelet", "ecclesiastes or the preacher")},
    **{f"{p} {b}": "Glossa Ordinaria on Lamentations" for p in ("glossa", "glossa ordinaria", "glossa on")
       for b in ("lamentations", "lam", "threni", "lamentationes")},
    **{f"{p} {b}": "Glossa Ordinaria on Isaiah" for p in ("glossa", "glossa ordinaria", "glossa on")
       for b in ("isaiah", "isa", "is", "isaias", "esaias")},
    # The Breviary's readings from the Fathers (scripts/build_breviary.py)
    "breviary": "Readings from the Breviary", "breviary readings": "Readings from the Breviary",
    "readings from the roman breviary": "Readings from the Breviary", "matins readings": "Readings from the Breviary",
    # Aquinas's Catena Aurea (scripts/build_catena_aurea.py): a book a Gospel
    **{f"{pre} {g.lower()}": f"Catena Aurea on {g}" for g in ("Matthew", "Mark", "Luke", "John")
       for pre in ("catena aurea", "catena aurea on", "golden chain", "golden chain on", "aquinas on", "catena aurea in")},
    # (not bare "moralia", which is Plutarch's, nor "morals", Augustine's "On the Morals of...")
    "morals on job": "Morals on the Book of Job", "moralia in job": "Morals on the Book of Job",
    "moralia in iob": "Morals on the Book of Job", "gregory on job": "Morals on the Book of Job",
    "letters of gregory the great": "Letters of Gregory the Great",

    # ── Extended Patristics (from epub extraction) ─────────────────────────────
    # Ambrose
    "ambrose": "On the Christian Faith (De fide)",
    "de fide": "On the Christian Faith (De fide)",
    "on the christian faith": "On the Christian Faith (De fide)",
    "on the mysteries ambrose": "On the Mysteries",
    "on repentance ambrose": "On Repentance",
    "on the duties of the clergy": "On the Duties of the Clergy",
    "de officiis": "On the Duties of the Clergy",
    "concerning virgins": "Concerning Virgins",
    "concerning widows": "Concerning Widows",
    "on the holy spirit ambrose": "On the Holy Spirit",
    # Aphrahat
    "aphrahat": "Demonstrations",
    "demonstrations": "Demonstrations",
    "persian sage": "Demonstrations",
    # Athenagoras
    "athenagoras": "A Plea for the Christians",
    "a plea for the christians": "A Plea for the Christians",
    "legatio": "A Plea for the Christians",
    "the resurrection of the dead": "The Resurrection of the Dead",
    # Clement of Rome
    "first epistle clement": "First Epistle",     # ("1clement" is 1 Clement, in the Apostolic Fathers)
    "clementine homilies": "Clementine Homilies",
    "recognitions of clement": "Recognitions",
    # Cyprian
    "cyprian": "The Treatises of Cyprian",
    "treatises of cyprian": "The Treatises of Cyprian",
    "the seventh council of carthage": "The Seventh Council of Carthage",
    # Cyril of Jerusalem
    "cyril of jerusalem": "Catechetical Lectures",
    "catechetical lectures": "Catechetical Lectures",
    "mystagogical catecheses": "Catechetical Lectures",
    # Eusebius
    "eusebius": "Church History",
    "ecclesiastical history eusebius": "Church History",
    "historia ecclesiastica": "Church History",
    "church history eusebius": "Church History",
    "life of constantine": "Life of Constantine",
    # Gregory Thaumaturgus
    "gregory thaumaturgus": "The Oration and Panegyric Addressed to Origen",
    "gregory the wonderworker": "The Oration and Panegyric Addressed to Origen",
    "panegyric to origen": "The Oration and Panegyric Addressed to Origen",
    # Hermas
    "the shepherd": "Shepherd of Hermas",
    "pastor of hermas": "Shepherd of Hermas",
    # Hilary of Poitiers
    "hilary": "On the Trinity",
    "hilary of poitiers": "On the Trinity",
    "on the trinity hilary": "On the Trinity",
    "on the councils": "On the Councils, or the Faith of the Easterns",
    "de synodis hilary": "On the Councils, or the Faith of the Easterns",
    # Hippolytus
    "hippolytus": "The Refutation of All Heresies",
    "refutation of all heresies": "The Refutation of All Heresies",
    "philosophumena": "The Refutation of All Heresies",
    "the antichrist hippolytus": "The Antichrist",
    "on the antichrist": "The Antichrist",
    # Ignatius of Antioch (epub versions)
    "epistle to the ephesians ignatius": "Epistle to the Ephesians",
    "epistle to the magnesians": "Epistle to the Magnesians",
    "epistle to the trallians": "Epistle to the Trallians",
    "epistle to the romans ignatius": "Epistle to the Romans",
    "epistle to the philadelphians": "Epistle to the Philadelphians",
    "epistle to the smyrnaeans": "Epistle to the Smyrnæans",
    "epistle to polycarp": "Epistle to Polycarp",
    # Irenaeus
    "irenaeus": "Against Heresies",
    "against heresies": "Against Heresies",
    "adversus haereses": "Against Heresies",
    "adv haer": "Against Heresies",
    "adv. haer.": "Against Heresies",
    "irenaeus against heresies": "Against Heresies",
    # John Cassian
    "john cassian": "Institutes",
    "cassian": "Institutes",
    "institutes cassian": "Institutes",
    "conferences cassian": "Conferences",
    "the conferences": "Conferences",
    "collationes": "Conferences",
    "de incarnatione cassian": "On the Incarnation of the Lord (Against Nestorius)",
    # Justin Martyr
    "justin": "First Apology",
    "justin martyr": "First Apology",
    "first apology justin": "First Apology",
    "second apology justin": "Second Apology",
    "dialogue with trypho": "Dialogue with Trypho",
    "trypho": "Dialogue with Trypho",
    # Lactantius
    "lactantius": "The Divine Institutes",
    "divine institutes": "The Divine Institutes",
    "institutiones divinae": "The Divine Institutes",
    "on the anger of god": "On the Anger of God",
    "de ira dei": "On the Anger of God",
    "on the workmanship of god": "On the Workmanship of God",
    "de opificio dei": "On the Workmanship of God",
    "manner of persecution": "Of the Manner In Which the Persecutors Died",
    "de mortibus persecutorum": "Of the Manner In Which the Persecutors Died",
    # Mathetes / Diognetus
    "mathetes": "Epistle to Diognetus",
    "epistle to diognetus": "Epistle to Diognetus",
    "diognetus": "Epistle to Diognetus",
    "to diognetus": "Epistle to Diognetus",
    # Methodius
    "methodius": "The Banquet of the Ten Virgins",
    "banquet of the ten virgins": "The Banquet of the Ten Virgins",
    "symposium methodius": "The Banquet of the Ten Virgins",
    # Minucius Felix
    "minucius felix": "Octavius",
    "octavius": "Octavius",
    # Novatian
    "novatian": "Treatise Concerning the Trinity",
    "novatian trinity": "Treatise Concerning the Trinity",
    "on the jewish meats": "On the Jewish Meats",
    # Polycarp (epub)
    "polycarp": "Epistle to the Philippians",
    "epistle to the philippians polycarp": "Epistle to the Philippians",
    "martyrdom of polycarp": "The Martyrdom of Polycarp",
    # Socrates Scholasticus
    "socrates scholasticus": "Ecclesiastical History",
    "ecclesiastical history socrates": "Ecclesiastical History",
    # Sozomen
    "sozomen": "Ecclesiastical History",
    "ecclesiastical history sozomen": "Ecclesiastical History",
    # Sulpitius Severus
    "sulpitius severus": "On the Life of St. Martin",
    "life of st martin": "On the Life of St. Martin",
    "life of martin": "On the Life of St. Martin",
    # Tatian
    "tatian": "Address to the Greeks",
    "address to the greeks": "Address to the Greeks",
    "oratio ad graecos": "Address to the Greeks",
    "diatessaron": "The Diatessaron",
    "the diatessaron": "The Diatessaron",
    # Theodoret
    "theodoret": "Ecclesiastical History",
    "ecclesiastical history theodoret": "Ecclesiastical History",
    "letters of theodoret": "Letters",
    "dialogues theodoret": 'Dialogues ("Eranistes" or "Polymorphus")',
    "eranistes": 'Dialogues ("Eranistes" or "Polymorphus")',
    # Theophilus
    "theophilus": "Theophilus to Autolycus",
    "theophilus to autolycus": "Theophilus to Autolycus",
    "ad autolycum": "Theophilus to Autolycus",
    # Victorinus
    "victorinus": "Commentary on the Apocalypse of the Blessed John",
    "commentary on the apocalypse": "Commentary on the Apocalypse of the Blessed John",
    "on the creation of the world victorinus": "On the Creation of the World",
    # Vincent of Lerins
    "vincent of lerins": "Commonitory for the Antiquity and Universality of the Catholic Faith",
    "commonitory": "Commonitory for the Antiquity and Universality of the Catholic Faith",
    "vincentian canon": "Commonitory for the Antiquity and Universality of the Catholic Faith",
    "commonitorium": "Commonitory for the Antiquity and Universality of the Catholic Faith",
    # Eusebius
    "life of constantine": "Life of Constantine",
    "vita constantini": "Life of Constantine",
    # Origen extensions
    "commentary on john origen": "Commentary on the Gospel of John",
    "commentary on matthew origen": "Commentary on the Gospel of Matthew",
    # Augustine extensions  
    "on the trinity augustine": "On the Holy Trinity",
    "on grace and free will": "On Grace and Free Will",
    "on baptism augustine": "On Baptism, Against the Donatists",
    "tractates on john": "Tractates on the Gospel of John",
    "expositions on the psalms": "The Enarrations, or Expositions, on the Psalms",
    "enarrations on the psalms": "The Enarrations, or Expositions, on the Psalms",
    "harmony of the gospels": "The Harmony of the Gospels",
    "on the sermon on the mount": "Our Lord's Sermon on the Mount",
    # Chrysostom extensions
    "commentary on galatians": "Commentary on Galatians",
    "on the priesthood": "On the Priesthood",
    # Jerome extensions
    "against jovinianus": "Against Jovinianus",
    "against vigilantius": "Against Vigilantius",
    "life of malchus": "The Life of Malchus, the Captive Monk",
    "life of hilarion": "The Life of S. Hilarion",
    "life of paul the hermit": "The Life of Paulus the First Hermit",
    "against the pelagians jerome": "Against the Pelagians",


    # ── Pearse corpus — new authors ───────────────────────────────────────────
    # Agapius of Hierapolis
    "agapius": "Universal History",
    "agapius of hierapolis": "Universal History",
    "universal history agapius": "Universal History",
    # Asterius of Amasea
    "asterius": "Sermons",
    "asterius of amasea": "Sermons",
    "sermons asterius": "Sermons",
    # Cosmas Indicopleustes
    "cosmas": "The Christian Topography",
    "cosmas indicopleustes": "The Christian Topography",
    "christian topography": "The Christian Topography",
    # Dioscorus of Alexandria
    "dioscorus": "Letter to Shenouda",
    "dioscorus of alexandria": "Letter to Shenouda",
    # Epiphanius of Salamis
    "epiphanius": "On Weights and Measures",
    "epiphanius of salamis": "On Weights and Measures",
    "weights and measures": "On Weights and Measures",
    # Eunomius of Cyzicus
    "eunomius": "The First Apology",
    "eunomius of cyzicus": "The First Apology",
    "first apology eunomius": "The First Apology",
    # Evagrius Scholasticus
    "evagrius": "Ecclesiastical History",
    "evagrius scholasticus": "Ecclesiastical History",
    "ecclesiastical history evagrius": "Ecclesiastical History",
    # Gildas
    "gildas": "The Ruin of Britain",
    "gildas the wise": "The Ruin of Britain",
    "ruin of britain": "The Ruin of Britain",
    "de excidio": "The Ruin of Britain",
    # Hermias
    "hermias": "Derision of Gentile Philosophers",
    "hermias the philosopher": "Derision of Gentile Philosophers",
    "derision of gentile philosophers": "Derision of Gentile Philosophers",
    "irrisio": "Derision of Gentile Philosophers",
    # Isidore of Seville
    "isidore": "Chronicon",
    "isidore of seville": "Chronicon",
    "chronicon isidore": "Chronicon",
    # John bar Penkaye
    "john bar penkaye": "Summary History of the World (Book 15: Rise of Islam)",
    "bar penkaye": "Summary History of the World (Book 15: Rise of Islam)",
    "resh melle": "Summary History of the World (Book 15: Rise of Islam)",
    # John of Ephesus
    "john of ephesus": "Ecclesiastical History (Third Part)",
    "ecclesiastical history john of ephesus": "Ecclesiastical History (Third Part)",
    # Leontius of Byzantium
    "leontius": "Against the Frauds of the Apollinarists",
    "leontius of byzantium": "Against the Frauds of the Apollinarists",
    "against the apollinarists": "Against the Frauds of the Apollinarists",
    # Macarius Magnes
    "macarius magnes": "Apocriticus",
    "macarius": "Apocriticus",
    "apocriticus": "Apocriticus",
    # Nestorius
    "nestorius": "The Bazaar of Heracleides",
    "bazaar of heracleides": "The Bazaar of Heracleides",
    "heracleides": "The Bazaar of Heracleides",
    # Optatus of Milevis
    "optatus": "Against the Donatists",
    "optatus of milevis": "Against the Donatists",
    "against the donatists": "Against the Donatists",
    # Pacian of Barcelona
    "pacian": "Letters to Sympronian",
    "pacian of barcelona": "Letters to Sympronian",
    "paraenesis pacian": "Paraenesis on Penance",
    "discourse on baptism pacian": "Discourse on Baptism",
    # Palladius
    "palladius": "The Lausiac History",
    "lausiac history": "The Lausiac History",
    "historia lausiaca": "The Lausiac History",
    "dialogue on chrysostom": "Dialogue on the Life of St. John Chrysostom",
    # Philostorgius
    "philostorgius": "Ecclesiastical History (Epitome)",
    "ecclesiastical history philostorgius": "Ecclesiastical History (Epitome)",
    # Philoxenus of Hierapolis
    "philoxenus": "13 Ascetic Discourses",
    "philoxenus of hierapolis": "13 Ascetic Discourses",
    "ascetic discourses philoxenus": "13 Ascetic Discourses",
    # Photius
    "photius": "Bibliotheca (Codices 1-165)",
    "photius of constantinople": "Bibliotheca (Codices 1-165)",
    "bibliotheca": "Bibliotheca (Codices 1-165)",
    "myriobiblion": "Bibliotheca (Codices 1-165)",
    # Possidius
    "possidius": "Life of St. Augustine",
    "life of st augustine": "Life of St. Augustine",
    "vita augustini": "Life of St. Augustine",
    # Pseudo-Hegesippus
    "pseudo hegesippus": "On the Ruin of Jerusalem",
    "hegesippus": "On the Ruin of Jerusalem",
    "on the ruin of jerusalem": "On the Ruin of Jerusalem",
    "de excidio hierosolymitano": "On the Ruin of Jerusalem",
    # Salvian
    "salvian": "On the Government of God",
    "on the government of god": "On the Government of God",
    "de gubernatione dei": "On the Government of God",
    # Severus of Antioch
    "severus of antioch": "Letters",
    "severus antioch": "Letters",
    # Sidonius Apollinaris
    "sidonius": "Letters",
    "sidonius apollinaris": "Letters",
    "letters sidonius": "Letters",
    # Theodore of Mopsuestia
    "theodore of mopsuestia": "Commentary on the Nicene Creed",
    "theodore mopsuestia": "Commentary on the Nicene Creed",
    "commentary nicene creed theodore": "Commentary on the Nicene Creed",
    "lords prayer sacraments": "Commentary on the Lord's Prayer and Sacraments",
    # Timothy I
    "timothy i": "Apology for Christianity to Caliph Al-Mahdi",
    # Definitions of Hermes
    "definitions of hermes": "Definitions of Hermes Trismegistus to Asclepius",
    "definitiones hermetis": "Definitions of Hermes Trismegistus to Asclepius",
    "emerald tablet": "The Emerald Tablet",
    "tabula smaragdina": "The Emerald Tablet",
    "hermetic definitions": "Definitions of Hermes Trismegistus to Asclepius",
    "definitions hermes asclepius": "Definitions of Hermes Trismegistus to Asclepius",

    # Bede
    "bede": "Ecclesiastical History of the English People",
    "venerable bede": "Ecclesiastical History of the English People",
    "bede ecclesiastical history": "Ecclesiastical History of the English People",
    "ecclesiastical history england": "Ecclesiastical History of the English People",
    "historia ecclesiastica bede": "Ecclesiastical History of the English People",
    "historia ecclesiastica gentis anglorum": "Ecclesiastical History of the English People",

    # Golden Legend
    "golden legend": "The Golden Legend",
    "legenda aurea": "The Golden Legend",
    "voragine": "The Golden Legend",
    "jacobus de voragine": "The Golden Legend",
    "lives of the saints": "The Golden Legend",
    # Athanasius's and Basil's letters; Aristotle filled in (scripts/build_library_gaps.py)
    "festal letters": "Festal Letters of Athanasius",
    "athanasius festal letters": "Festal Letters of Athanasius",
    "festal letter": "Festal Letters of Athanasius",
    "athanasius letters": "Letters of Athanasius",
    "basil letters": "Letters of Basil",
    "basil's letters": "Letters of Basil",
    "generation of animals": "On the Generation of Animals",
    "de generatione animalium": "On the Generation of Animals",
    "on youth and old age": "On Youth, Old Age, Life and Death",
    "youth and old age": "On Youth, Old Age, Life and Death",
    "on life and death": "On Youth, Old Age, Life and Death",
    "on breathing": "On Youth, Old Age, Life and Death",
    "patriarch timothy": "Apology for Christianity to Caliph Al-Mahdi",
    "timothy apology": "Apology for Christianity to Caliph Al-Mahdi",
    "apology to al-mahdi": "Apology for Christianity to Caliph Al-Mahdi",
    # Pearse supplements to existing authors
    "proof of apostolic preaching": "The Proof of the Apostolic Preaching",
    "epideixis": "The Proof of the Apostolic Preaching",
    "demonstratio evangelica": "Demonstratio Evangelica",
    "proof of the gospel": "Demonstratio Evangelica",
    "praeparatio evangelica": "Praeparatio Evangelica",
    "preparation of the gospel": "Praeparatio Evangelica", "preparation for the gospel": "Praeparatio Evangelica",
    "callimachus": "Hymns (Callimachus)", "hymns of callimachus": "Hymns (Callimachus)",
    "callimachus hymns": "Hymns (Callimachus)",
    "argonautica of apollonius": "Argonautica of Apollonius", "apollonius": "Argonautica of Apollonius",
    "apollonius of rhodes": "Argonautica of Apollonius", "apollonios of rhodes": "Argonautica of Apollonius",
    "apollonius rhodius": "Argonautica of Apollonius", "apollonios of rhodes argonautika": "Argonautica of Apollonius",
    "apollonius argonautica": "Argonautica of Apollonius", "argonautika": "Argonautica of Apollonius",
    "apoll rhod": "Argonautica of Apollonius", "ap rhod": "Argonautica of Apollonius",
    "history of the wars": "History of the Wars", "procopius": "History of the Wars", "procopius wars": "History of the Wars",
    "wars of justinian": "History of the Wars", "de bellis": "History of the Wars", "proc bell": "History of the Wars",
    "epitome of pompeius trogus": "Epitome of Pompeius Trogus", "justin epitome": "Epitome of Pompeius Trogus",
    "epitome of trogus": "Epitome of Pompeius Trogus", "trogus": "Epitome of Pompeius Trogus", "pompeius trogus": "Epitome of Pompeius Trogus",
    "justin epit": "Epitome of Pompeius Trogus", "justinus": "Epitome of Pompeius Trogus", "philippic histories": "Epitome of Pompeius Trogus",
    "silvae": "Silvae", "statius silvae": "Silvae", "stat silv": "Silvae", "silv": "Silvae", "sylvae": "Silvae",
    "on the senses": "On the Senses", "de sensibus": "On the Senses", "theophrastus de sensibus": "On the Senses",
    "hieroglyphics": "Hieroglyphics", "horapollo": "Hieroglyphics", "hieroglyphica": "Hieroglyphics",
    "horapollo hieroglyphics": "Hieroglyphics", "hieroglyphics of horapollo": "Hieroglyphics", "horap": "Hieroglyphics",
    "res gestae divi augusti": "Res Gestae Divi Augusti", "res gestae": "Res Gestae Divi Augusti", "monumentum ancyranum": "Res Gestae Divi Augusti", "rgda": "Res Gestae Divi Augusti", "res gestae augusti": "Res Gestae Divi Augusti", "deeds of augustus": "Res Gestae Divi Augusti",
    "regimen": "Regimen", "on regimen": "Regimen", "de victu": "Regimen", "de diaeta": "Regimen", "hippocrates regimen": "Regimen", "hippocrates on regimen": "Regimen", "vict": "Regimen",
    "middle assyrian laws a": "Middle Assyrian Laws A", "mal a": "Middle Assyrian Laws A", "assyrian laws a": "Middle Assyrian Laws A", "middle assyrian laws": "Middle Assyrian Laws A", "assyrian laws": "Middle Assyrian Laws A",
    "middle assyrian laws b": "Middle Assyrian Laws B", "mal b": "Middle Assyrian Laws B", "assyrian laws b": "Middle Assyrian Laws B",
    "papyrus salt 124": "Papyrus Salt 124", "p. salt 124": "Papyrus Salt 124", "salt 124": "Papyrus Salt 124", "p salt 124": "Papyrus Salt 124",
    "piraeus inscription": "Piraeus Inscription", "kai 60": "Piraeus Inscription", "cis i 118": "Piraeus Inscription", "piraeus decree": "Piraeus Inscription",
    "memnon": "History of Heraclea", "memnon of heraclea": "History of Heraclea", "history of heraclea": "History of Heraclea",
    "cicero de officiis": "Cicero: De Officiis", "on duties": "Cicero: De Officiis", "de off": "Cicero: De Officiis",
    "euripides hippolytus": "Euripides: Hippolytus", "apollodorus epitome": "Apollodorus: Epitome",
    "apostolic tradition": "The Apostolic Tradition", "hippolytus apostolic tradition": "The Apostolic Tradition",
    "trad apost": "The Apostolic Tradition", "traditio apostolica": "The Apostolic Tradition",
    "cassiodorus variae": "Variae", "cassiodorus": "Variae", "letters of cassiodorus": "Variae",
    "cicero de inventione": "Cicero: On Invention", "de inventione": "Cicero: On Invention", "cicero inv": "Cicero: On Invention",
    "cicero orator": "Cicero: Orator", "cicero topica": "Cicero: Topics", "topica": "Cicero: Topics", "cicero topics": "Cicero: Topics",
    "partitiones oratoriae": "Cicero: Oratorical Partitions", "de optimo genere oratorum": "Cicero: On the Best Style of Orators",
    "de re publica": "Cicero: On the Republic", "de republica": "Cicero: On the Republic", "cicero republic": "Cicero: On the Republic", "cicero rep": "Cicero: On the Republic", "cic. rep.": "Cicero: On the Republic", "cic rep": "Cicero: On the Republic", "cicero de re publica": "Cicero: On the Republic",
    "rutilius": "Rutilius Namatianus: On His Return", "rutilius namatianus": "Rutilius Namatianus: On His Return", "de reditu suo": "Rutilius Namatianus: On His Return", "de reditu": "Rutilius Namatianus: On His Return", "rut. nam.": "Rutilius Namatianus: On His Return",
    "halieutica": "Oppian: Halieutica", "oppian": "Oppian: Halieutica", "oppian halieutica": "Oppian: Halieutica", "hal.": "Oppian: Halieutica", "opp. hal.": "Oppian: Halieutica", "opp hal": "Oppian: Halieutica",
    "dio chrysostom": "Dio Chrysostom: Discourses", "dio chrys": "Dio Chrysostom: Discourses", "dio chrys.": "Dio Chrysostom: Discourses", "dio chrys. or.": "Dio Chrysostom: Discourses", "dio chrys or": "Dio Chrysostom: Discourses", "dio chrysostom orations": "Dio Chrysostom: Discourses", "dio chrysostom discourses": "Dio Chrysostom: Discourses", "dio of prusa": "Dio Chrysostom: Discourses", "dio chrysostom or.": "Dio Chrysostom: Discourses",
    "dionysius of halicarnassus": "Dionysius of Halicarnassus: Roman Antiquities", "dion. hal.": "Dionysius of Halicarnassus: Roman Antiquities", "dion hal": "Dionysius of Halicarnassus: Roman Antiquities", "dion. hal. ant. rom.": "Dionysius of Halicarnassus: Roman Antiquities", "dion. hal. ant.": "Dionysius of Halicarnassus: Roman Antiquities", "ant. rom.": "Dionysius of Halicarnassus: Roman Antiquities", "ant rom": "Dionysius of Halicarnassus: Roman Antiquities", "roman antiquities": "Dionysius of Halicarnassus: Roman Antiquities", "dionysius roman antiquities": "Dionysius of Halicarnassus: Roman Antiquities", "dionysius ant. rom.": "Dionysius of Halicarnassus: Roman Antiquities", "dh ant. rom.": "Dionysius of Halicarnassus: Roman Antiquities",
    "varia historia": "Aelian: Various History", "various history": "Aelian: Various History", "var. hist.": "Aelian: Various History", "v.h.": "Aelian: Various History", "aelian vh": "Aelian: Various History", "aelian var. hist.": "Aelian: Various History", "aelian, var. hist.": "Aelian: Various History", "aelian varia historia": "Aelian: Various History", "aelian various history": "Aelian: Various History", "aelian": "Aelian: Various History", "varied history": "Aelian: Various History", "historical miscellany": "Aelian: Various History",
    "pro sestio": "In Defense of Publius Sestius", "pro sest.": "In Defense of Publius Sestius", "pro milone": "In Defense of Titus Annius Milo", "pro mil.": "In Defense of Titus Annius Milo", "pro caelio": "In Defense of Marcus Caelius", "pro cael.": "In Defense of Marcus Caelius", "pro marcello": "On Behalf of Marcus Claudius Marcellus", "pro ligario": "In Defense of Quintus Ligarius", "pro balbo": "In Defense of Lucius Cornelius Balbus", "pro plancio": "In Defense of Cnaeus Plancius", "pro scauro": "In Defense of Marcus Aemilius Scaurus", "pro rabirio postumo": "In Defense of Caius Rabirius Postumus", "in vatinium": "Against Publius Vatinius", "in pisonem": "Against Lucius Calpurnius Piso", "in pis.": "Against Lucius Calpurnius Piso", "de domo sua": "Address to the Priests", "de haruspicum responso": "Respecting the Answers of the Soothsayers", "de har. resp.": "Respecting the Answers of the Soothsayers", "pro deiotaro": "On Behalf of King Deiotarus", "pro rege deiotaro": "On Behalf of King Deiotarus", "de prov. cons.": "On the Subject of the Consular Provinces",
    "de legibus": "Cicero: On the Laws", "cicero de legibus": "Cicero: On the Laws", "cicero laws": "Cicero: On the Laws", "cicero on the laws": "Cicero: On the Laws", "on the laws": "Cicero: On the Laws", "leg.": "Cicero: On the Laws", "cic. leg.": "Cicero: On the Laws", "de leg.": "Cicero: On the Laws", "de fato": "Cicero: On Fate", "cicero de fato": "Cicero: On Fate", "cicero on fate": "Cicero: On Fate", "on fate": "Cicero: On Fate", "fat.": "Cicero: On Fate", "cic. fat.": "Cicero: On Fate", "paradoxa stoicorum": "Cicero: Paradoxes", "paradoxa": "Cicero: Paradoxes", "paradoxes": "Cicero: Paradoxes", "stoic paradoxes": "Cicero: Paradoxes", "cicero paradoxes": "Cicero: Paradoxes", "parad.": "Cicero: Paradoxes", "parad. stoic.": "Cicero: Paradoxes", "cic. parad.": "Cicero: Paradoxes",
    "proclus on euclid": "Proclus on Euclid: Prologue", "proclus in euclidem": "Proclus on Euclid: Prologue", "in euclidem": "Proclus on Euclid: Prologue", "proclus on euclid prologue": "Proclus on Euclid: Prologue", "proclus on euclid definitions": "Proclus on Euclid: Definitions", "proclus on euclid postulates": "Proclus on Euclid: Postulates and Axioms", "proclus on euclid axioms": "Proclus on Euclid: Postulates and Axioms", "proclus on euclid propositions": "Proclus on Euclid: Propositions", "taylor dissertation on ideas": "Taylor: Dissertation on the Platonic Doctrine of Ideas", "dissertation on the platonic doctrine of ideas": "Taylor: Dissertation on the Platonic Doctrine of Ideas", "history of the restoration of the platonic theology": "Taylor: History of the Restoration of the Platonic Theology",
    "eleusinian and bacchic mysteries": "Taylor: The Eleusinian and Bacchic Mysteries", "the eleusinian and bacchic mysteries": "Taylor: The Eleusinian and Bacchic Mysteries", "dissertation on the eleusinian and bacchic mysteries": "Taylor: The Eleusinian and Bacchic Mysteries", "taylor mysteries": "Taylor: The Eleusinian and Bacchic Mysteries",
    "life of vergil": "Suetonius: Life of Vergil", "life of virgil": "Suetonius: Life of Vergil", "vita vergilii": "Suetonius: Life of Vergil", "vita virgilii": "Suetonius: Life of Vergil", "vita donatiana": "Suetonius: Life of Vergil", "donatus life of virgil": "Suetonius: Life of Vergil", "suetonius life of vergil": "Suetonius: Life of Vergil", "suetonius life of virgil": "Suetonius: Life of Vergil", "vita verg.": "Suetonius: Life of Vergil", "life of terence": "Suetonius: Life of Terence", "vita terenti": "Suetonius: Life of Terence", "suetonius life of terence": "Suetonius: Life of Terence", "tibullus": "Tibullus: Elegies", "elegies of tibullus": "Tibullus: Elegies", "catullus": "Carmina", "catull.": "Carmina", "lucan": "Civil War", "pharsalia": "Civil War",
    "on rebaptism": "A Treatise on Re-Baptism", "on re-baptism": "A Treatise on Re-Baptism", "de rebaptismate": "A Treatise on Re-Baptism", "treatise on rebaptism": "A Treatise on Re-Baptism", "treatise on re-baptism": "A Treatise on Re-Baptism", "pseudo-cyprian on rebaptism": "A Treatise on Re-Baptism", "de rebapt.": "A Treatise on Re-Baptism",
    "manilius": "Manilius: Astronomica", "manilius astronomica": "Manilius: Astronomica", "manil.": "Manilius: Astronomica", "nemesius": "Nemesius: On the Nature of Man", "nemesius on the nature of man": "Nemesius: On the Nature of Man", "nemesius de natura hominis": "Nemesius: On the Nature of Man", "de nat. hom.": "Nemesius: On the Nature of Man", "nem. nat. hom.": "Nemesius: On the Nature of Man", "pomponius mela": "Pomponius Mela: Chorography", "mela": "Pomponius Mela: Chorography", "de chorographia": "Pomponius Mela: Chorography", "chorographia": "Pomponius Mela: Chorography", "de situ orbis": "Pomponius Mela: Chorography", "herodian": "Herodian: History of the Empire", "herodian history": "Herodian: History of the Empire", "herodian history of the empire": "Herodian: History of the Empire", "vegetius": "Vegetius: Epitome of Military Science", "de re militari": "Vegetius: Epitome of Military Science", "epitoma rei militaris": "Vegetius: Epitome of Military Science", "veg. mil.": "Vegetius: Epitome of Military Science", "epitome of military science": "Vegetius: Epitome of Military Science", "proclus in timaeum": "Proclus on the Timaeus", "in timaeum": "Proclus on the Timaeus", "proclus on timaeus": "Proclus on the Timaeus", "proclus commentary on the timaeus": "Proclus on the Timaeus", "in tim.": "Proclus on the Timaeus", "procl. in tim.": "Proclus on the Timaeus", "commentary on the timaeus": "Proclus on the Timaeus", "taylor's notes on proclus timaeus": "Proclus on the Timaeus: Taylor's Notes", "proclus timaeus notes": "Proclus on the Timaeus: Taylor's Notes", "proclus in alcibiadem": "Proclus on the First Alcibiades", "in alcibiadem": "Proclus on the First Alcibiades", "proclus on the alcibiades": "Proclus on the First Alcibiades", "in alc.": "Proclus on the First Alcibiades", "procl. in alc.": "Proclus on the First Alcibiades", "commentary on the first alcibiades": "Proclus on the First Alcibiades", "apology for the fables of homer": "Proclus: Apology for the Fables of Homer", "proclus apology for homer": "Proclus: Apology for the Fables of Homer", "proclus on homer": "Proclus: Apology for the Fables of Homer", "proclus fragments": "Proclus: Fragments", "fragments of proclus": "Proclus: Fragments", "theology of plato seventh book": "Taylor: Theology of Plato, Seventh Book", "taylor seventh book": "Taylor: Theology of Plato, Seventh Book", "exhortation to philosophy": "Iamblichus: Exhortation to Philosophy", "iamblichus protrepticus": "Iamblichus: Exhortation to Philosophy", "iamblichus exhortation": "Iamblichus: Exhortation to Philosophy", "exhortation to the study of philosophy": "Iamblichus: Exhortation to Philosophy", "iamblichus letters": "Iamblichus: Fragments of the Letters", "iamblichus fragments": "Iamblichus: Fragments of the Letters", "letter to macedonius": "Iamblichus: Fragments of the Letters", "taylor's notes on the mysteries": "On the Mysteries: Taylor's Additional Notes", "eunapius life of plotinus": "Lives of Plotinus", "suda life of plotinus": "Lives of Plotinus", "suidas life of plotinus": "Lives of Plotinus",
    "quintus smyrnaeus": "Posthomerica", "quintus of smyrna": "Posthomerica", "fall of troy quintus": "Posthomerica", "the fall of troy quintus": "Posthomerica", "quint. smyrn.": "Posthomerica", "q.s.": "Posthomerica", "quintus": "Posthomerica", "anacreontea": "Anacreontea (Moore)", "anacreon": "Anacreontea (Moore)", "odes of anacreon": "Anacreontea (Moore)", "anacr.": "Anacreontea (Moore)", "anacreont.": "Anacreontea (Moore)", "valerius maximus": "Valerius Maximus: Memorable Deeds and Sayings", "val. max.": "Valerius Maximus: Memorable Deeds and Sayings", "facta et dicta memorabilia": "Valerius Maximus: Memorable Deeds and Sayings", "memorable deeds and sayings": "Valerius Maximus: Memorable Deeds and Sayings", "factorum et dictorum memorabilium": "Valerius Maximus: Memorable Deeds and Sayings", "valerius maximus memorable deeds": "Valerius Maximus: Memorable Deeds and Sayings", "decisive treatise": "Averroes: Decisive Treatise", "fasl al-maqal": "Averroes: Decisive Treatise", "averroes decisive treatise": "Averroes: Decisive Treatise", "kitab fasl al-maqal": "Averroes: Decisive Treatise", "damima": "Averroes: On Eternal Knowledge", "averroes on eternal knowledge": "Averroes: On Eternal Knowledge", "on eternal knowledge": "Averroes: On Eternal Knowledge", "al-kashf an manahij al-adilla": "Averroes: Exposition of the Methods of Proof", "exposition of the methods of proof": "Averroes: Exposition of the Methods of Proof", "averroes exposition": "Averroes: Exposition of the Methods of Proof", "kashf an manahij": "Averroes: Exposition of the Methods of Proof",
    "simplicius in epictetum": "Simplicius on Epictetus", "simplicius on the enchiridion": "Simplicius on Epictetus", "simpl. in epict.": "Simplicius on Epictetus", "simplicius commentary on epictetus": "Simplicius on Epictetus", "simplicius": "Simplicius on Epictetus", "commentary on the enchiridion": "Simplicius on Epictetus", "in epict. enchir.": "Simplicius on Epictetus",
    "de dea syria": "On the Syrian Goddess", "syrian goddess": "On the Syrian Goddess", "the syrian goddess": "On the Syrian Goddess", "lucian syrian goddess": "On the Syrian Goddess", "de syria dea": "On the Syrian Goddess", "dea syr.": "On the Syrian Goddess", "syr. d.": "On the Syrian Goddess", "on the syrian goddess strong": "On the Syrian Goddess",
    "synesius hymns": "Hymns of Synesius", "synesius hymn": "Hymns of Synesius", "synesius": "Hymns of Synesius", "synes. hymn.": "Hymns of Synesius", "hymns synesius": "Hymns of Synesius",
    "curtius": "Curtius: History of Alexander", "quintus curtius": "Curtius: History of Alexander", "curtius rufus": "Curtius: History of Alexander", "quintus curtius rufus": "Curtius: History of Alexander", "curt.": "Curtius: History of Alexander", "q. curt.": "Curtius: History of Alexander", "historiae alexandri magni": "Curtius: History of Alexander", "history of alexander": "Curtius: History of Alexander", "curtius history of alexander": "Curtius: History of Alexander",
    "epistles of cyprian": "The Epistles of Cyprian", "cyprian epistles": "The Epistles of Cyprian", "cyprian epistle": "The Epistles of Cyprian", "letters of cyprian": "The Epistles of Cyprian", "cyprian letters": "The Epistles of Cyprian", "cyprian letter": "The Epistles of Cyprian", "cyprian ep.": "The Epistles of Cyprian", "cyp. ep.": "The Epistles of Cyprian",
    "alexiad": "The Alexiad", "anna comnena": "The Alexiad", "anna komnene": "The Alexiad", "anna comnena alexiad": "The Alexiad",
    "cleanthes": "Cleanthes: Hymn to Zeus", "kleanthes": "Cleanthes: Hymn to Zeus", "hymn of cleanthes": "Cleanthes: Hymn to Zeus", "cleanthes hymn": "Cleanthes: Hymn to Zeus", "cleanthes hymn to zeus": "Cleanthes: Hymn to Zeus", "kleanthes hymn to zeus": "Cleanthes: Hymn to Zeus",
    "horace epistles": "Horace: Epistles", "hor ep": "Horace: Epistles",
    "hermotimus": "Lucian: Hermotimus", "lucian hermotimus": "Lucian: Hermotimus",
    "lucian apology": "Lucian: Apology for The Dependent Scholar", "lucian apol": "Lucian: Apology for The Dependent Scholar",
    "de exilio": "Of Banishment, or Flying One's Country", "plutarch on exile": "Of Banishment, or Flying One's Country", "plutarch de exilio": "Of Banishment, or Flying One's Country",
    "de pythiae oraculis": "On the Pythian Oracles", "pyth orac": "On the Pythian Oracles", "plutarch pythian oracles": "On the Pythian Oracles",
    "summa theologica": "Summa Theologica I", "summa theologiae": "Summa Theologica I", "aquinas summa": "Summa Theologica I",
    "st i": "Summa Theologica I", "st i-ii": "Summa Theologica I-II", "st ii-ii": "Summa Theologica II-II", "st iii": "Summa Theologica III",
    "imagines": "Philostratus: Imagines", "philostratus imagines": "Philostratus: Imagines", "callistratus": "Callistratus: Descriptions",
    "de natura hominis": "Nature of Man", "hippocrates nature of man": "Nature of Man", "nat hom": "Nature of Man",
    "regimen sanitatis": "Regimen in Health", "de salubri diaeta": "Regimen in Health",
    "william of malmesbury": "Gesta Regum Anglorum", "gesta regum": "Gesta Regum Anglorum", "malmesbury": "Gesta Regum Anglorum",
    "berkeley three dialogues": "Three Dialogues between Hylas and Philonous", "hylas and philonous": "Three Dialogues between Hylas and Philonous",
    "three dialogues": "Three Dialogues between Hylas and Philonous",
    "trad. apost.": "The Apostolic Tradition", "hor. ep.": "Horace: Epistles", "lucian, apol.": "Lucian: Apology for The Dependent Scholar",
    "lucian apol.": "Lucian: Apology for The Dependent Scholar", "de exil.": "Of Banishment, or Flying One's Country", "pyth. orac.": "On the Pythian Oracles",
    "cic. inv.": "Cicero: On Invention", "cicero, inv.": "Cicero: On Invention", "cicero inv.": "Cicero: On Invention",
    "st": "Summa Theologica I", "s.t.": "Summa Theologica I",
    "memnon history of heraclea": "History of Heraclea", "photius codex 224": "History of Heraclea", "bibliotheca codex 224": "History of Heraclea",
    "notitia dignitatum": "Notitia Dignitatum (East)", "notitia dignitatum east": "Notitia Dignitatum (East)", "notitia east": "Notitia Dignitatum (East)",
    "not. dig. or.": "Notitia Dignitatum (East)", "not dig or": "Notitia Dignitatum (East)", "notitia dignitatum oriens": "Notitia Dignitatum (East)",
    "notitia dignitatum west": "Notitia Dignitatum (West)", "notitia west": "Notitia Dignitatum (West)", "not. dig. occ.": "Notitia Dignitatum (West)",
    "not dig occ": "Notitia Dignitatum (West)", "notitia dignitatum occidens": "Notitia Dignitatum (West)",
    "digest": "Digest of Justinian", "digest of justinian": "Digest of Justinian", "justinian digest": "Digest of Justinian", "dig.": "Digest of Justinian",
    "dig": "Digest of Justinian", "digesta": "Digest of Justinian", "pandects": "Digest of Justinian",
    "code of justinian": "Code of Justinian", "justinian code": "Code of Justinian", "codex iustinianus": "Code of Justinian", "codex justinianus": "Code of Justinian",
    "cod. iust.": "Code of Justinian", "cod iust": "Code of Justinian", "cod. just.": "Code of Justinian", "cod just": "Code of Justinian", "cj": "Code of Justinian",
    "novels of justinian": "Novels of Justinian", "novels": "Novels of Justinian", "novellae": "Novels of Justinian", "justinian novels": "Novels of Justinian",
    "nov.": "Novels of Justinian", "nov": "Novels of Justinian", "novella": "Novels of Justinian", "novel": "Novels of Justinian",
    "behistun inscription": "Behistun Inscription (Persian)", "behistun": "Behistun Inscription (Persian)", "bisitun": "Behistun Inscription (Persian)",
    "behistun persian": "Behistun Inscription (Persian)", "db": "Behistun Inscription (Persian)", "bisitun persian": "Behistun Inscription (Persian)",
    "behistun babylonian": "Behistun Inscription (Babylonian)", "behistun akkadian": "Behistun Inscription (Babylonian)", "bisitun babylonian": "Behistun Inscription (Babylonian)",
    "bisitun akkadian": "Behistun Inscription (Babylonian)", "behistun aramaic": "Behistun Inscription (Aramaic)", "bisitun aramaic": "Behistun Inscription (Aramaic)",
    "elegies of propertius": "Elegies of Propertius", "propertius": "Elegies of Propertius", "prop": "Elegies of Propertius",
    "propertius elegies": "Elegies of Propertius", "elegiae": "Elegies of Propertius", "cynthia": "Elegies of Propertius",
    "on style": "On Style", "demetrius on style": "On Style", "de elocutione": "On Style", "demetr eloc": "On Style",
    "demetrius": "On Style", "peri hermeneias demetrius": "On Style", "eloc": "On Style",
    "on the god of socrates": "On the God of Socrates", "god of socrates": "On the God of Socrates",
    "de deo socratis": "On the God of Socrates", "daemon of socrates": "On the God of Socrates", "the daemon of socrates": "On the God of Socrates",
    "deo socr": "On the God of Socrates", "apul soc": "On the God of Socrates",
    "theophrastus on the senses": "On the Senses", "theophr sens": "On the Senses", "de sens": "On the Senses", "sens": "On the Senses",
    "cory": "Ancient Fragments (Cory)", "ancient fragments": "Ancient Fragments (Cory)",
    "cory ancient fragments": "Ancient Fragments (Cory)", "cory's ancient fragments": "Ancient Fragments (Cory)",
    "berossus": "Ancient Fragments (Cory)", "berosus": "Ancient Fragments (Cory)", "sanchoniatho": "Ancient Fragments (Cory)",
    "sanchuniathon": "Ancient Fragments (Cory)", "sanchoniathon": "Ancient Fragments (Cory)",
    "life of porphyry": "Life of Porphyry", "vita porphyrii": "Life of Porphyry", "porphyry of gaza": "Life of Porphyry", "mark the deacon": "Life of Porphyry",
    "barlaam": "Barlaam and Ioasaph", "barlaam and josaphat": "Barlaam and Ioasaph", "barlaam and joasaph": "Barlaam and Ioasaph", "barlaam and ioasaph": "Barlaam and Ioasaph",
    "egeria": "Pilgrimage of Egeria", "etheria": "Pilgrimage of Egeria", "pilgrimage of etheria": "Pilgrimage of Egeria",
    "itinerarium egeriae": "Pilgrimage of Egeria", "peregrinatio egeriae": "Pilgrimage of Egeria",
    "peregrinatio aetheriae": "Pilgrimage of Egeria", "travels of egeria": "Pilgrimage of Egeria",
    "praep ev": "Praeparatio Evangelica", "praep. ev.": "Praeparatio Evangelica", "praeparatio": "Praeparatio Evangelica",
    "theophania eusebius": "Theophania",
    "against hierocles": "Against Hierocles",
    "martyrs in palestine": "History of the Martyrs in Palestine",
    "letters of ambrose": "Letters of Ambrose",
    "against the jews chrysostom": "Against the Jews",
    "adversus judaeos": "Against the Jews",
    "four discourses on lazarus": "Four Discourses on Lazarus",
    "commentary on romans theodoret": "Commentary on Romans",
    "against diodore and theodore": "Against Diodore and Theodore (Fragments)",

    # ── Mishnah (via Sefaria — these are handled as live lookups, ──────────
    # aliases here just help _suggest_books find them)
    "mishnah": "_sefaria_mishnah", "mishna": "_sefaria_mishnah",
    "m.": "_sefaria_mishnah",
    # ── Babylonian Talmud (via Sefaria) ─────────────────────────────────────────
    "talmud": "_sefaria_talmud", "gemara": "_sefaria_talmud",
    "bavli": "_sefaria_talmud", "babylonian talmud": "_sefaria_talmud", "talmud bavli": "_sefaria_talmud",
    "bt": "_sefaria_talmud",
    # ── Zohar (via Sefaria) ────────────────────────────────────────────────
    "zohar": "_sefaria_zohar", "the zohar": "_sefaria_zohar",
    "sefer hazohar": "_sefaria_zohar",
    # ── Jerusalem Talmud (via Sefaria) ───────────────────────────────────────
    "jerusalem talmud": "_sefaria_yerushalmi", "yerushalmi": "_sefaria_yerushalmi",
    "talmud yerushalmi": "_sefaria_yerushalmi", "palestinian talmud": "_sefaria_yerushalmi",
    "jt": "_sefaria_yerushalmi",
    # ── Tosefta (via Sefaria) ─────────────────────────────────────────────────
    "tosefta": "_sefaria_tosefta", "tosef": "_sefaria_tosefta",
    # ── Targumim (via Sefaria) ────────────────────────────────────────────────
    "targum onkelos": "_sefaria_targum", "onkelos": "_sefaria_targum",
    "targum jonathan": "_sefaria_targum", "targum yonatan": "_sefaria_targum",
    "targum pseudo-jonathan": "_sefaria_targum", "pseudo-jonathan": "_sefaria_targum",
    "targum neofiti": "_sefaria_targum", "neofiti": "_sefaria_targum",
    "targum": "_sefaria_targum",
    # ── Midrash Rabbah (via Sefaria) ──────────────────────────────────────────
    "bereshit rabbah": "_sefaria_midrash", "genesis rabbah": "_sefaria_midrash",
    "shemot rabbah": "_sefaria_midrash", "exodus rabbah": "_sefaria_midrash",
    "vayikra rabbah": "_sefaria_midrash", "leviticus rabbah": "_sefaria_midrash",
    "bamidbar rabbah": "_sefaria_midrash", "numbers rabbah": "_sefaria_midrash",
    "devarim rabbah": "_sefaria_midrash", "deuteronomy rabbah": "_sefaria_midrash",
    "ruth rabbah": "_sefaria_midrash", "esther rabbah": "_sefaria_midrash",
    "eichah rabbah": "_sefaria_midrash", "lamentations rabbah": "_sefaria_midrash",
    "shir hashirim rabbah": "_sefaria_midrash", "song of songs rabbah": "_sefaria_midrash",
    "kohelet rabbah": "_sefaria_midrash", "ecclesiastes rabbah": "_sefaria_midrash",
    "midrash rabbah": "_sefaria_midrash", "midrash": "_sefaria_midrash",
    # ── Mishneh Torah (via Sefaria) ──────────────────────────────────────────────
    "mishneh torah": "_sefaria_mishneh_torah", "yad hachazakah": "_sefaria_mishneh_torah",
    "rambam": "_sefaria_mishneh_torah", "maimonides": "_sefaria_mishneh_torah",
    # ── Guide for the Perplexed (via Sefaria) ─────────────────────────────────
    "guide for the perplexed": "_sefaria_guide", "moreh nevukhim": "_sefaria_guide",
    "moreh nebukim": "_sefaria_guide", "guide of the perplexed": "_sefaria_guide",
    "mechilta": "_sefaria_midrash", "mekhilta": "_sefaria_midrash",
    "sifra": "_sefaria_midrash", "sifre": "_sefaria_midrash", "sifrei": "_sefaria_midrash",
    # ── Kabbalah (via Sefaria) ────────────────────────────────────────────────
    "sefer yetzirah": "_sefaria_kabbalah", "book of formation": "_sefaria_kabbalah",
    "sefer habahir": "_sefaria_kabbalah", "bahir": "_sefaria_kabbalah",
    "tikkunei zohar": "_sefaria_kabbalah", "tikkunim": "_sefaria_kabbalah",
    "zohar chadash": "_sefaria_kabbalah",
    "etz chaim": "_sefaria_kabbalah", "tree of life": "_sefaria_kabbalah",
    "tanya": "_sefaria_kabbalah",
    # ── Hadith (via fawazahmed0 CDN) ───────────────────────────────────────
    "hadith": "_hadith", "hadith bukhari": "_hadith",
    "bukhari": "_hadith", "sahih bukhari": "_hadith",
    "muslim": "_hadith", "sahih muslim": "_hadith",
    "abu dawud": "_hadith", "tirmidhi": "_hadith",
    "nasai": "_hadith", "ibn majah": "_hadith",
    "muwatta": "_hadith", "nawawi": "_hadith", "nawawi 40": "_hadith",
    "dehlawi": "_hadith", "shah waliullah": "_hadith", "forty hadith of dehlawi": "_hadith",
    "qudsi": "_hadith", "hadith qudsi": "_hadith", "forty hadith qudsi": "_hadith",
    "1ne": "1 Nephi", "1 ne": "1 Nephi", "1nep": "1 Nephi",
    "2ne": "2 Nephi", "2 ne": "2 Nephi", "2nep": "2 Nephi",
    "jacob": "Jacob",
    "enos": "Enos",
    "jarom": "Jarom",
    "omni": "Omni",
    "wom": "Words of Mormon",
    "mosiah": "Mosiah",
    "alma": "Alma",
    "hel": "Helaman",
    "3ne": "3 Nephi", "3 ne": "3 Nephi",
    "4ne": "4 Nephi", "4 ne": "4 Nephi",
    "morm": "Mormon",
    "ether": "Ether",
    "moro": "Moroni",
    # ── LDS: D&C ──────────────────────────────────────────────────────────
    "dc": "Doctrine and Covenants", "d&c": "Doctrine and Covenants",
    "d and c": "Doctrine and Covenants",
    # ── LDS: Pearl of Great Price ──────────────────────────────────────────
    "moses": "Moses",
    "abr": "Abraham",
    "jsm": "Joseph Smith—Matthew", "js-m": "Joseph Smith—Matthew",
    "jsh": "Joseph Smith—History", "js-h": "Joseph Smith—History",
    "aof": "Articles of Faith",

    # ── Ancient Near East ──────────────────────────────────────────────────────
    # Baal Cycle — cite as !verse Baal 1:5  (episode : section)
    "baal and yamm":       "Baal and Yamm",
    "baal yamm":           "Baal and Yamm",
    "baal 1":              "Baal and Yamm",
    "the palace of baal":  "The Palace of Baal",
    "palace of baal":      "The Palace of Baal",
    "baal palace":         "The Palace of Baal",
    "baal 2":              "The Palace of Baal",
    "baal and mot":        "Baal and Mot",
    "baal mot":            "Baal and Mot",
    "baal 3":              "Baal and Mot",
    # Mu'allaqat — cite as !verse Muallaqat 1:5  (ode : stanza)
    "muallaqat 1":         "Muallaqat: Imru' al-Qais",
    "muallaqat imru":      "Muallaqat: Imru' al-Qais",
    "imru al-qais":        "Muallaqat: Imru' al-Qais",
    "imru":                "Muallaqat: Imru' al-Qais",
    "muallaqat 2":         "Muallaqat: Tarafa ibn al-'Abd",
    "tarafa":              "Muallaqat: Tarafa ibn al-'Abd",
    "muallaqat 3":         "Muallaqat: Zuhayr ibn Abi Sulma",
    "zuhayr":              "Muallaqat: Zuhayr ibn Abi Sulma",
    "muallaqat 4":         "Muallaqat: Labid ibn Rabi'ah",
    "labid":               "Muallaqat: Labid ibn Rabi'ah",
    "muallaqat 5":         "Muallaqat: Antara ibn Shaddad",
    "antara":              "Muallaqat: Antara ibn Shaddad",
    "antar":               "Muallaqat: Antara ibn Shaddad",
    "muallaqat 6":         "Muallaqat: Amr ibn Kulthum",
    "amr ibn kulthum":     "Muallaqat: Amr ibn Kulthum",
    "muallaqat 7":         "Muallaqat: Al-Harith ibn Hilliza",
    "al-harith":           "Muallaqat: Al-Harith ibn Hilliza",
    "harith":              "Muallaqat: Al-Harith ibn Hilliza",
    # Ahikar
    "ahikar": "The Story of Ahikar",
    "story of ahikar": "The Story of Ahikar",
    "ahiqar": "The Story of Ahikar",
    # Hymn to the Aten
    "hymn to the aten": "The Great Hymn to the Aten",
    "great hymn to the aten": "The Great Hymn to the Aten",
    "aten": "The Great Hymn to the Aten",
    "akhenaten hymn": "The Great Hymn to the Aten",
    # Gilgamesh — individual tablets via "Gilgamesh N" syntax handled by intercept
    "gilgamesh":           "Gilgamesh — Tablet First",
    # Book of the Dead
    "book of the dead":    "Book of the Dead",
    "book of dead":        "Book of the Dead",
    "pert em hru":         "Book of the Dead",
    "coming forth by day": "Book of the Dead",
    # Leiden Hymns
    "leiden hymns": "The Leiden Hymns",
    "hymns to amun": "The Leiden Hymns",
    "leiden": "The Leiden Hymns",
    # Instruction of Amenemope
    "amenemope": "The Instruction of Amenemope",
    "instruction of amenemope": "The Instruction of Amenemope",
    # Book of Two Ways
    "book of two ways": "The Book of Two Ways",
    "two ways": "The Book of Two Ways",
    "coffin texts 1042": "The Book of Two Ways",
    # Other names for Bible books, which the closest-name guess had answered with the wrong book
    # (Ecclesiasticus as Ecclesiastes, Acts of the Apostles as the Acts of Thaddaeus)
    "song of songs": "Song of Solomon",
    "canticles": "Song of Solomon",
    "canticle of canticles": "Song of Solomon",
    "ecclesiasticus": "Sirach",
    "acts of the apostles": "Acts",
    "the acts": "Acts",
    "tobias": "Tobit",
    "josue": "Joshua",
    # Cyprian's twelfth treatise (scripts/build_fathers.py)
    "testimonies against the jews": "Three Books of Testimonies Against the Jews",
    "testimonies": "Three Books of Testimonies Against the Jews",
    "ad quirinum": "Three Books of Testimonies Against the Jews",
}

# Priority order when the same book name exists in multiple corpora
# (first match wins unless the user specifies a corpus)
# Traditions as users name them -> (label, the corpora that hold them). Used by
# `!search ... in:buddhist` and `!theme` (which shows one passage per tradition,
# in this order).
TRADITIONS = {
    "bible":     ("📖 Bible", ("kjv",)),
    "jewish":    ("✡️ Jewish", ("jewish", "qumran")),
    "christian": ("⛪ Christian Writers", ("apostolic_fathers", "patristics", "medieval", "reformation")),
    "apocrypha": ("👼 Apocrypha", ("charles", "brenton", "nt_apocrypha")),
    "islamic":   ("☪️ Islamic", ("quran",)),
    "sufi":      ("🌹 Sufi", ("sufi",)),
    "hindu":     ("🕉️ Hindu", ("dharmic",)),
    "sikh":      ("🪯 Sikh", ("sikh",)),
    "jain":      ("🤚 Jain", ("jain",)),
    "buddhist":  ("☸️ Buddhist", ("buddhist",)),
    "chinese":   ("☯️ Chinese", ("chinese",)),
    "shinto":    ("⛩️ Shinto", ("shinto",)),
    "zoroastrian": ("🔥 Zoroastrian", ("zoroastrian",)),
    "classical": ("🏛️ Greek & Roman", ("classical",)),
    "gnostic":   ("🧿 Gnostic & Esoteric", ("gnostic", "esoteric")),   # (the magic books with the Gnostics)
    "norse":     ("🌲 Norse", ("norse",)),
    "finnish":   ("🦢 Finnish", ("finnish",)),
    "celtic":    ("☘️ Celtic", ("celtic",)),
    "ballads":   ("🎻 Folk Tales & Ballads", ("ballads",)),
    "arthurian": ("⚔️ Arthurian Legend", ("arthurian",)),
    "english":   ("📜 Medieval English Poetry", ("english",)),
    "shakespeare": ("🎭 Shakespeare", ("shakespeare",)),
    "neareast":  ("🌙 Ancient Near East", ("ancient_near_east",)),
    "mesoamerican": ("🌽 Mesoamerican", ("mesoamerican",)),
    "bahai":     ("🌍 Baháʼí", ("bahai",)),
    "lds":       ("📯 Latter-day Saint", ("lds",)),
}
TRADITION_ALIASES = {
    "magic": "gnostic", "occult": "gnostic", "grimoires": "gnostic", "grimoire": "gnostic", "esoteric": "gnostic",
    "esotericism": "gnostic", "hermeticism": "gnostic", "renaissance magic": "gnostic",
    "christianity": "christian", "church": "christian", "fathers": "christian", "patristic": "christian",
    "judaism": "jewish", "islam": "islamic", "muslim": "islamic", "quran": "islamic",
    "hinduism": "hindu", "dharmic": "hindu", "vedic": "hindu", "buddhism": "buddhist",
    "taoist": "chinese", "daoist": "chinese", "confucian": "chinese", "china": "chinese",
    "greek": "classical", "roman": "classical", "stoic": "classical", "gnosticism": "gnostic",
    "ane": "neareast", "babylonian": "neareast", "egyptian": "neareast", "mormon": "lds",
    "bahá'í": "bahai", "baha'i": "bahai", "pseudepigrapha": "apocrypha",
    "sikhism": "sikh", "jainism": "jain", "jaina": "jain", "japanese": "shinto", "japan": "shinto",
    "zoroastrianism": "zoroastrian", "parsi": "zoroastrian", "avestan": "zoroastrian",
    "yazidi": "zoroastrian", "yezidi": "zoroastrian", "ezidi": "zoroastrian", "yazidism": "zoroastrian",
    "maya": "mesoamerican", "mayan": "mesoamerican", "welsh": "celtic", "finland": "finnish",
    "arthur": "arthurian", "arthurian legend": "arthurian", "camelot": "arthurian", "grail": "arthurian",
    "middle english": "english", "medieval english": "english", "english poetry": "english",
    "medieval english poetry": "english",
    "the bard": "shakespeare", "plays": "shakespeare", "sonnets": "shakespeare",
    "ballad": "ballads", "folk": "ballads", "fairy tales": "ballads", "grimm": "ballads", "tales": "ballads", "child": "ballads", "child ballads": "ballads",
}


def tradition(name: str):
    """The TRADITIONS key for what a user typed ("Buddhism", "daoist"), or None."""
    key = name.strip().lower()
    key = TRADITION_ALIASES.get(key, key)
    return key if key in TRADITIONS else None


def _edit_distance(a: str, b: str) -> int:
    """Letters added, dropped, changed or swapped to turn a into b (Damerau-Levenshtein)."""
    if abs(len(a) - len(b)) > 3:
        return 99
    d = [[i + j if i * j == 0 else 0 for j in range(len(b) + 1)] for i in range(len(a) + 1)]
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] != b[j - 1]))
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                d[i][j] = min(d[i][j], d[i - 2][j - 2] + 1)
    return d[len(a)][len(b)]


_ROMAN_CHAPTER = re.compile(r"^([IVXLC]+)\.(\S+)$")


def _roman_int(numeral: str) -> int:
    values = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}
    total = 0
    for a, b in zip(numeral, numeral[1:] + " "):
        total += -values[a] if values.get(b, 0) > values[a] else values[a]
    return total


def _arabic_chapter(key: str) -> str:
    m = _ROMAN_CHAPTER.match(key)
    return f"{_roman_int(m.group(1))}.{m.group(2)}" if m else key


# corpus -> its TRADITIONS key
CORPUS_TRADITION = {corpus: key for key, (_, corpora) in TRADITIONS.items() for corpus in corpora}

# Easter eggs: read by name for those who know (!verse vivec), but never listed, suggested,
# searched or drawn at random (the owner: "it's not meant to show up when looking")
HIDDEN_BOOKS = frozenset({"Vivec"})


def _tagged(result, key: str):
    """A passage fetched from an online library, marked as belonging to the tradition `key`."""
    if result is not None and result.get("found"):
        result["tradition"] = key
    return result


CORPUS_PRIORITY = ["kjv", "lds", "brenton", "charles", "nt_apocrypha", "apostolic_fathers", "quran", "classical", "jewish", "bahai", "qumran", "gnostic", "dharmic", "buddhist", "chinese", "sufi", "sikh", "jain", "shinto", "zoroastrian", "mesoamerican", "finnish", "celtic", "norse", "ancient_near_east", "patristics", "medieval", "reformation", "ballads", "arthurian", "english", "shakespeare", "esoteric"]


# Shepherd of Hermas: (first, last) Lightfoot continuous chapter of each
# Vision / Mandate / Similitude, for traditional "Herm Sim 9.1.3" citations.
_HERMAS_PARTS: dict[str, tuple[str, list[tuple[int, int]]]] = {
    "v": ("Vision", [(1, 4), (5, 8), (9, 21), (22, 24), (25, 25)]),
    "m": ("Mandate", [(26, 26), (27, 27), (28, 28), (29, 32), (33, 34), (35, 36),
                      (37, 37), (38, 38), (39, 39), (40, 42), (43, 43), (44, 49)]),
    "s": ("Similitude", [(50, 50), (51, 51), (52, 52), (53, 53), (54, 60),
                         (61, 65), (66, 66), (67, 77), (78, 110), (111, 114)]),
}
_HERMAS_REF = re.compile(
    r"^(?:(?:the\s+)?shepherd(?:\s+of\s+hermas)?|herm(?:as)?)\.?,?\s*"
    r"(?P<part>vis(?:ion)?s?|man(?:date)?s?|sim(?:ilitude)?s?)\.?\s*"
    r"(?P<n>\d+)"
    r"(?:[:.](?P<chap>\d+)"
    r"(?:[:.](?P<verse>\d+)(?:\s*[-–—]\s*(?P<verse_end>\d+))?)?)?$",
    re.IGNORECASE,
)


# The Additions to Esther: the KJV (like the Vulgate, which gathered them at the end of the book) numbers them
# 10:4-16:24 under their own name; modern Bibles put them back in the story as Additions A to F, each numbered from 1.
# Each letter's runs of verses, in the KJV's numbering: (chapter, first verse, last verse).
ESTHER_LETTERS = {"A": ((11, 2, 12), (12, 1, 6)), "B": ((13, 1, 7),), "C": ((13, 8, 18), (14, 1, 19)),
                  "D": ((15, 1, 16),), "E": ((16, 1, 24),), "F": ((10, 4, 13), (11, 1, 1))}
_ESTHER_NAME = r"(?:the\s+)?(?:greek\s+esther|esther\s*\(?greek\)?|rest\s+of\s+esther|gk\.?\s*esth|esg|" \
               r"add(?:itions\s+to)?\.?\s*esth?(?:er)?\.?)"


def _esther_letter_verse(letter: str, n: int) -> "tuple | None":
    """Addition `letter`'s verse n as the KJV's (chapter, verse), or None if it has no verse n."""
    for c, first, last in ESTHER_LETTERS[letter]:
        if n <= last - first + 1:
            return c, first + n - 1
        n -= last - first + 1
    return None


def esther_additions(ref: str) -> str:
    """References to the Additions to Esther in other Bibles' styles, as the bot numbers them (see ESTHER_LETTERS):
    "Esther C:2" or "Esther C 2" (an addition by letter, as modern Bibles print them), "Esther C" (all of it), and
    "Greek Esther 13:9" or "Rest of Esther 13:9" (the Greek book as a whole: from 10:4 on the Additions, before that
    the Esther the Hebrew and the Greek share). Anything else is returned as it is."""
    m = re.match(rf"^(?:esther|esth?\.?|{_ESTHER_NAME})\s+([a-fA-F])(?:\s*[:.]?\s*(\d+)(?:\s*[-–—]\s*(\d+))?)?$",
                 ref, re.I)
    if m:
        letter = m.group(1).upper()
        runs = ESTHER_LETTERS[letter]
        first = _esther_letter_verse(letter, int(m.group(2))) if m.group(2) else (runs[0][0], runs[0][1])
        last = (_esther_letter_verse(letter, int(m.group(3))) if m.group(3)
                else first if m.group(2) else (runs[-1][0], runs[-1][2]))
        if not first or not last:
            return ref
        if first == last:
            return f"Additions to Esther {first[0]}:{first[1]}"
        if first[0] == last[0]:
            return f"Additions to Esther {first[0]}:{first[1]}-{last[1]}"
        return f"Additions to Esther {first[0]}:{first[1]}-{last[0]}:{last[1]}"
    m = re.match(rf"^{_ESTHER_NAME}\s+(\d+)(.*)$", ref, re.I)
    if m and not re.match(r"^add", ref, re.I):
        c = int(m.group(1))
        v = re.match(r"\s*:\s*(\d+)", m.group(2))
        additions = c > 10 or (c == 10 and v and int(v.group(1)) >= 4)
        return f"{'Additions to Esther' if additions else 'Esther'} {c}{m.group(2)}"
    return ref


def vulgate_esther(ref: str) -> str:
    """For the Bibles that number Esther as the Vulgate does (the Douay-Rheims, Knox), where the Additions are simply
    Esther 10:4-16:24: the styles esther_additions() reads, as plain Esther."""
    return re.sub(r"^Additions to Esther\b", "Esther", esther_additions(ref.strip()))


class ScriptureLookup:
    def __init__(self, data_dir: Path = DATA_DIR):
        self.data_dir = data_dir
        # corpus_name → { book_name → { chapter_str → { verse_str → text } } }
        self._data: dict[str, dict] = {}
        # book_name (lower) → (corpus_name, canonical_name)
        self._book_index: dict[str, tuple[str, str]] = {}
        # canonical book_name → source string for footer display
        self._book_sources: dict[str, str] = {}
        self._last_lines: dict[tuple, int] = {}     # (book, chapter) -> its last line, where a file gives it
        self._corpus_sources: dict[str, dict[str, str]] = {}
        self._book_file: dict[tuple, str] = {}           # (corpus, book) -> the data file it came from
        self._renamed: dict[str, list] = {}               # a shared title -> the "Title (Author)" names given
        # LRU cache for search_by_corpus (up to 64 queries)
        self._search_cache: dict = {}
        self._theme_cache: dict[str, list] = {}
        self._load_all()

    # ── Loading ────────────────────────────────────────────────────────────────

    def _load_all(self):
        corpus_dirs = {
            "kjv":     ["kjv_canon.json", "kjv_apocrypha.json"],
            "lds":     ["book_of_mormon.json", "doctrine_and_covenants.json", "pearl_of_great_price.json"],
            "brenton": ["brenton_extras.json"],
            "charles": ["book_of_enoch.json", "book_of_jubilees.json", "testaments_of_twelve_patriarchs.json", "assumption_of_moses.json", "ascension_of_isaiah.json", "sibylline_oracles.json", "letter_of_aristeas.json", "books_of_adam_and_eve.json", "zadokite_fragments.json", "secrets_of_enoch.json", "forgotten_books_of_eden.json", "3_enoch.json", "hekhalot_rabbati.json",
                        "pseudepigrapha_more.json",        # (2-3 Baruch, Pseudo-Philo: scripts/build_pseudepigrapha.py)
                        "meqabyan.json",                   # (the Ethiopian Maccabees: scripts/build_meqabyan.py)
                        "budge.json"],                     # (Kebra Nagast, Cave of Treasures, Bee: scripts/build_budge.py)
            "nt_apocrypha": ["anf8_apocrypha.json", "anf9_apocrypha.json",
                             "james_apocrypha.json",      # (M. R. James, 1924: scripts/build_gnosis.py james)
                             "james_apocrypha_more.json",     # (scripts/build_pseudepigrapha.py)
                             "gospel_fragments.json",         # (scripts/build_early_christian.py)
                             "agrapha.json",                  # (scripts/build_agrapha.py, from the library's own texts)
                             "coptic_apocrypha.json",         # Budge, 1913 (scripts/build_religious_more.py)
                             "history_of_the_virgin.json",    # Budge, 1899 (scripts/build_cited.py)
                             "testament_of_our_lord.json"],   # Cooper and Maclean, 1902 (scripts/build_cited.py)
            "apostolic_fathers": [
                "1_clement.json",
                "2_clement.json",
                "ignatius_ephesians.json",
                "ignatius_magnesians.json",
                "ignatius_trallians.json",
                "ignatius_romans.json",
                "ignatius_philadelphians.json",
                "ignatius_smyrnaeans.json",
                "ignatius_polycarp.json",
                "polycarp_philippians.json",
                "martyrdom_of_polycarp.json",
                "epistle_of_barnabas.json",
                "didache.json",
                "shepherd_of_hermas.json",
                "divine_names.json",
                "mystical_theology.json",
                "on_the_heavenly_hierarchy.json",
                "on_the_ecclesiastical_hierarchy.json",
                "letters_of_dionysius.json",
                "liturgy_of_st_dionysius.json",
            ],
            "quran": ["quran_pickthall.json",
                      "nahj_al_balagha.json", "sahifa_sajjadiyya.json",      # (Shi'ite: scripts/build_shia.py)
                      "islamic_more.json",                                   # (scripts/build_islamic.py)
                      "stories_of_the_prophets.json",                        # (scripts/build_stories_prophets.py)
                      "sira_rehatsek.json"],                                 # (Ibn Ishaq: scripts/build_sira.py)
            "classical": [
                "golden_verses.json",
                "orphic_hymns.json",
                "homeric_hymns.json",
                "corpus_hermeticum.json",
                "definitions_of_hermes.json",
                "emerald_tablet.json",
                "asclepius.json",
                "stobaean_hermetica.json",       # Mead, 1906 (scripts/build_cited.py)
                "censorinus.json",               # Maude, 1900 (scripts/build_cited.py)
                "nicomachus_arithmetic.json",    # D'Ooge, 1926 (scripts/build_cited.py)
                "longinus_sublime.json",         # Havell, 1890 (scripts/build_cited.py)
                "chaldaean_oracles.json",
                "hesiod_theogony.json",
                "vivec_sermons.json",
                "proclus.json",
                "elements_of_theology.json",
                "delphi.json",
                "aeneid.json",
                "plato.json",
                "homer.json",
                "plotinus.json",
                "porphyry.json",
                "iamblichus.json",
                "aristotle_perseus.json",
                "aristotle_mit.json",
                "aristotle_more.json",
                "plato_spuria.json",
                "hesiod_evelyn_white.json",
                "meditations_long.json",
                "enchiridion_higginson.json",
                "julian.json",
                "sallustius.json",
                "isis_and_osiris.json",          # Plutarch (Babbitt): not in the Perseus Plutarch
                "aesop.json",                    # Townsend (scripts/build_aesop.py)
                "phaedrus.json",                 # Riley (scripts/build_fables.py)
                "tetrabiblos.json",              # Ptolemy, and his Centiloquy (scripts/build_astrology.py)
                "proclus_theology.json",
                "hierocles.json",
                "marinus.json",
                "pythagorean_sentences.json",
                "divine_names.json",
                "mystical_theology.json",
                "on_the_heavenly_hierarchy.json",
                "on_the_ecclesiastical_hierarchy.json",
                # the rest of the Pythagorean and Platonic shelf (scripts/build_platonists.py)
                "pythagorean_fragments.json",    # Taylor's Political Fragments, Hierocles's Ethical Fragments
                "pythagoras_source_book.json",   # Guthrie: Philolaus, Archytas, Timaeus Locrus...
                "ocellus.json",                  # Taylor: Ocellus, Taurus, Firmicus, Proclus
                "presocratics.json",             # Burnet's fragments
                "orphic_tablets.json",           # Murray's, in Harrison
                "alcinous.json",
                "maximus_tyrius.json",
                "apuleius.json",
                "scipios_dream.json",
                "porphyry_more.json",
                "proclus_minor.json",
                "julian_wright.json",
                "libanius.json",
                "eunapius.json",
                "celsus.json",
                "boethius.json",
                "latin.json",                    # Cato, Varro, Cicero's On Old Age (scripts/build_latin.py)
                "zosimus.json",                  # Zosimus's New History, 1814 (scripts/build_zosimus.py)
                "hanno.json",                    # Schoff's Periplus of Hanno, 1913 (Sophia's make_hanno.py)
                "philostratus_apollonius.json",  # Conybeare's Life of Apollonius, 1912 (Sophia's make_apollonius.py)
                # (scripts/build_ancient_more.py)
                "diodorus.json",                 # Oldfather's Loeb; Books 33-40 after Booth
                "arrian.json",                   # Chinnock, 1884
                "dio.json",                      # Cary's Loeb
                "manetho.json",                  # Waddell's Loeb
                "nonnus.json",                   # Rouse's Loeb (line-chunked)
                "aratus.json",                   # Mair's Loeb (line-chunked)
                "greek_anthology.json",          # Paton's Loeb
                "solinus.json",                  # Apps, 2011
                "cicero_philosophy.json",        # Yonge (scripts/build_cited.py)
            "cicero_finibus.json",           # Yonge (scripts/build_cited.py)
                "theocritus.json",               # Lang (scripts/build_cited.py)
                "aristophanes_more.json",        # Athenian Society, 1912 (scripts/build_cited.py)
                "greek_romances.json",           # Bohn, 1855 (scripts/build_cited.py)
                "cory_ancient_fragments.json",   # Cory, 1832 (scripts/build_cited.py)
                "callimachus.json",              # Mair's Loeb, 1921 (scripts/build_cited.py; line-chunked)
                "apollonius_argonautica.json",   # Seaton's Loeb, 1912 (scripts/build_cited.py; line-chunked)
                "procopius_wars.json", "justin_epitome.json", "statius_silvae.json", "theophrastus_senses.json", "demetrius_on_style.json", "apuleius_god_of_socrates.json", "horapollo.json", "propertius.json", "res_gestae.json", "hippocrates_regimen.json", "notitia_dignitatum.json", "justinian.json", "memnon.json",           # Dewing's Loeb, 1914-1919 (scripts/build_cited.py)
                "cicero_rhetoric.json", "cicero_republic.json", "cicero_laws_fate.json", "cicero_paradoxes.json", "proclus_euclid.json", "taylor_mysteries.json", "curtius.json", "synesius_hymns.json", "lucian_syrian_goddess.json", "simplicius_epictetus.json", "quintus_smyrnaeus.json", "anacreontea.json", "valerius_maximus.json", "manilius.json", "pomponius_mela.json", "herodian.json", "vegetius.json", "proclus_timaeus.json", "proclus_taylor.json", "iamblichus_more.json", "plotinus_lives.json", "suetonius_poets.json", "tibullus.json", "cleanthes_hymn.json", "rutilius_namatianus.json", "oppian_halieutica.json", "dio_chrysostom.json", "dionysius_roman_antiquities.json", "aelian_various_history.json", "horace_epistles.json", "lucian_fowler.json", "plutarch_morals_more.json",
                "imagines.json", "hippocrates_jones.json",   # (scripts/build_missing.py)
            ],
            "jewish": [
                "singer_prayer_book.json",       # Singer, 1915 (scripts/build_cited.py)
                "josephus.json",
                "philo.json",
                "legends_of_the_jews.json",
                "toledot_yeshu.json",            # (scripts/build_toledot.py)
                "josippon.json",                 # (Morwyng, 1558: scripts/build_josippon.py)
                "igros_kodesh.json",             # the Lubavitcher Rebbe's letters, Touger's selections (scripts/build_igros.py)
                "jerahmeel.json",                # Gaster, 1899 (scripts/build_religious_more.py)
            ],
            "bahai": [
                "kitab_i_aqdas.json",
                "hidden_words_arabic.json",
                "hidden_words_persian.json",
                "gleanings.json",
                "prayers_and_meditations.json",
                "some_answered_questions.json",
                # the rest of the Central Figures' writings, from the Bahá'í Reference Library (scripts/build_bahai.py)
                "selections_from_the_bab.json", "aqdas_questions_and_answers.json", "call_of_the_divine_beloved.json", "gems_of_divine_mysteries.json",
                "summons_of_the_lord_of_hosts.json", "tablets_of_bahaullah.json", "tabernacle_of_unity.json",
                "days_of_remembrance.json", "bahaullah_additional_tablets.json", "bahaullah_additional_prayers.json",
                "selections_from_abdul_baha.json", "secret_of_divine_civilization.json", "travelers_narrative.json",
                "memorials_of_the_faithful.json", "light_of_the_world.json", "tablets_of_the_divine_plan.json",
                "tablets_to_the_hague.json", "tablet_to_auguste_forel.json", "will_and_testament.json",
                "abdul_baha_additional_tablets.json", "abdul_baha_additional_prayers.json", "paris_talks.json",
                "promulgation_of_universal_peace.json", "twelve_table_talks.json", "bahai_prayers.json",
                "persian_bayan.json",                    # (unofficial: Terry's English of Nicolas's French)
                # Shoghi Effendi, the Guardian: authoritative interpretation
                "god_passes_by.json", "advent_of_divine_justice.json", "promised_day_is_come.json",
                "world_order_of_bahaullah.json", "bahai_administration.json", "citadel_of_faith.json",
                "decisive_hour.json",
                "kitab_i_iqan.json",
                "epistle_to_son_of_wolf.json",
            ],
            "qumran": [
                "1qha.json",
                "cd.json",
                "1qs.json",
                "1qm.json",
                "1qphab.json",
                "1qsa.json",
                "1qsb.json",
                "1qisaa.json",
                "4q22.json",
                "4q41.json",
                "4q86.json",
                "4q114.json",
            ],
            "gnostic": [
                "ginza_rba.json",
                "mandaean_book_of_john.json",
                "nag_hammadi_zinner.json",
                "nag_hammadi_more.json",     # (the tractates Zinner's lacks: scripts/build_gnosis.py)
                "pistis_sophia.json",
                "gnostic_fragments.json",    # (the Berlin and Bruce codices, the teachers quoted by the Fathers)
                "manichaean_mandaean_more.json",   # (the Turfan hymns, Mani's parables, Mandaean prayers)
                "valentinian_cathar.json",         # (Valentinus, Heracleon, Ptolemy on John; the Cathars)
                "marcion_gospel.json",             # (Marcion's Gospel, reconstructed: build_gnosis.py marcion)
                "gospel_of_thomas.json",
                "manichaean_psalms.json",
            ],
            "buddhist": [
                "dhammapada.json",
                "diamond_sutra.json",
                "sutta_nipata.json",
                "lotus_sutra.json",
                "milinda.json",
                "jataka.json",
            ],
            "chinese": [
                "tao_te_ching.json",
                "analects.json",
                "i_ching.json",
                "zhuangzi.json",
                "mencius.json",
                "great_learning_mean.json",
            ],
            "sufi": [
                "hafiz_bell.json",
                "masnavi_whinfield.json",
                "rubaiyat_fitzgerald.json",
                "islamic_classics.json", "averroes.json",      # (Ghazali, Attar, Sa'di...: scripts/build_islamic.py)
            ],
            "sikh": ["guru_granth_sahib.json"],
            "jain": ["jaina_sutras.json"],
            "shinto": ["kojiki.json", "nihongi.json"],
            "zoroastrian": ["gathas.json", "avesta.json", "pahlavi.json", "shahnameh.json",
                            "yezidi.json"],      # (the Yazidi texts: their own heading on this shelf)
            "mesoamerican": ["popol_vuh.json"],
            "finnish": ["kalevala.json"],
            "celtic": ["mabinogion.json"],
            "arthurian": [                       # the Arthurian legend (scripts/build_arthurian.py)
                "malory.json",
                "chretien.json",
                "parzival.json",
                "high_history.json",
                "queste.json",
                "tristan_bedier.json",
                "gawain.json",
                "marie_de_france.json",
                "geoffrey.json",
                "wace.json",
                "layamon.json",
                "nennius.json",
                "morien.json",
                "libeaus.json",
                "launfal.json",
                "tarn_wadeling.json",
                "tyolet.json",
                "middle_english.json",           # Lancelot of the Laik, Arthur, Gawayn (build_english.py)
                "auchinleck_arthur.json",        # Sir Tristrem, Of Arthour and of Merlin (build_english.py)
            ],
            # Medieval English poetry, in its own Middle English (scripts/build_english.py; the Faerie Queene
            # and the Canterbury Tales from scripts/build_arthurian.py)
            "english": [
                "canterbury_tales.json",
                "troilus.json",
                "chaucer_minor.json",
                "chaucer_fame_legend.json",
                "chaucerian.json",
                "gower.json",
                "piers.json",
                "pearl_poet.json",
                "sisam.json",
                "auchinleck.json",
                "havelok.json",
                "king_horn.json",
                "genesis_exodus.json",
                "sowdone.json",
                "torrent.json",
                "wrights_wife.json",
                "bruce.json",
                "wallace.json",
                "scots_poets.json",
                "ludus_coventriae.json",
                "lydgate_disguising.json",
                "skelton.json",
                "hawes.json",
                "cocke_lorell.json",
                "methodius_revelations.json",
                "faerie_queene.json",
            ],
            # the plays and poems, the Folger text, cited by act.scene.line (scripts/build_shakespeare.py)
            "shakespeare": ["shakespeare.json"],
            # magic and esotericism: Peterson's transcriptions (scripts/build_esoteric.py); an opt-in tradition
            "esoteric": ["agrippa.json", "arbatel.json", "heptameron.json", "abramelin.json", "keyofsolomon.json",
                         "lemegeton.json", "testament.json", "sword.json", "weyer.json", "raziel.json", "dee.json",
                         "papyri.json",                # the Demotic Magical Papyrus (scripts/build_papyri.py)
                         "pico.json",                  # Pico's Oration (scripts/build_pico.py)
                         "mithraic.json",              # Mead's Mithraic Ritual (scripts/build_mithraic.py)
                         "alchemy.json",               # the alchemists (scripts/build_alchemy.py)
                         "ficino.json",                # Ficino, a machine translation (scripts/build_ficino.py)
                         # (moved from the medieval shelf, 2026-11-01: the owner wants them with the esoteric books)
                         "swedenborg.json",
                         "lilly_astrology.json",       # Lilly ed. Zadkiel (scripts/build_astrology.py)
                         "sepharial_astrology.json"],  # Sepharial, 1920 (scripts/build_sepharial.py)
            "ballads": ["child.json",            # Child's ballads (scripts/build_child.py)
                        "grimm.json",             # the Grimms' tales, Hunt (scripts/build_grimm.py)
                        "la_fontaine.json",       # Thornbury (scripts/build_fables.py)
                        "talking_beasts.json",    # the world's fables, Wiggin and Smith (build_fables.py)
                        "reynard.json",           # Caxton, ed. Morley (scripts/build_beasts.py)
                        "percy.json"],            # Percy's Reliques, ed. Wheatley (scripts/build_percy.py)
            "norse": [
                "poetic_edda.json",
                "old_norse_poems.json",
                "norse_prose.json",
            ],
            "ancient_near_east": [
                "baal_cycle_en.json",
                "enuma_elish.json",
                "muallaqat_en.json",
                "gilgamesh.json",
                "great_hymn_to_aten.json",
                "book_of_the_dead.json",
                "leiden_hymns.json",
                "instruction_of_amenemope.json",
                "ptahhotep.json",                # Gunn, 1906 (scripts/build_cited.py)
                "book_of_two_ways.json",
                "story_of_ahikar.json",
                "records_of_the_past.json",      # Sayce, 2nd series, 1888-1890 (scripts/build_cited.py)
                "middle_assyrian_laws.json",     # Jastrow, 1921 (scripts/build_cited.py)
                "papyrus_salt_124.json",         # Cerny, 1929
                "kai_60.json",                   # Cooke, 1903
                "behistun.json",                 # King and Thompson, 1907; Cowley, 1923
            ],
            "dharmic": [
                "rig_veda.json",
                "yajur_veda.json",
                "sama_veda.json",
                "atharva_veda.json",
                "bhagavad_gita.json",
                "upanishads_paramananda.json",
                "upanishads_muller.json",
                "laws_of_manu.json",
                "yoga_sutras.json",
            ],
            "patristics": [
                # ── Original 15 (ANF/NPNF epub) ───────────────────────────
                "clement_of_alexandria.json",
                "tertullian.json",
                "origen.json",
                "athanasius.json",
                "basil_the_great.json",
                "gregory_of_nyssa.json",
                "gregory_nazianzen.json",
                "chrysostom.json",
                "augustine.json",
                "jerome.json",
                "cyril_of_alexandria.json",
                "leo_the_great.json",
                "john_of_damascus.json",
                "ephrem_the_syrian.json",
                "gregory_the_great.json",
                "gregory_moralia.json",
                "catena_aurea.json",
                "breviary_readings.json",
                "glossa_ordinaria.json",         # the Glossa Ordinaria, translated for the bot (scripts/build_glossa.py)        # the Roman Breviary's Matins readings (scripts/build_breviary.py)             # Aquinas, ed. Newman (scripts/build_catena_aurea.py)          # Morals on Job, Library of the Fathers (scripts/build_moralia.py)
                # ── Ante-Nicene (ANF epub) ────────────────────────────────
                "alexander_of_alexandria.json",
                "alexander_of_lycopolis.json",
                "aphrahat.json",
                "archelaus.json",
                "aristides_the_philosopher.json",
                "arnobius.json",
                "athenagoras.json",
                "bardesanes.json",
                "barnabas.json",
                "caius.json",
                "clement_of_rome.json",
                "commodianus.json",
                "cyprian_of_carthage.json",
                "dionysius_of_rome.json",
                "dionysius_the_great.json",
                "gregory_thaumaturgus.json",
                "hippolytus.json",
                "ignatius_of_antioch.json",
                "irenaeus_of_lyons.json",
                "julius_africanus.json",
                "justin_martyr.json",
                "lactantius.json",
                "malchion.json",
                "mar_jacob.json",
                "melito.json",                   # On Pascha, Hawthorne 1975 (scripts/build_religious_more.py)
                "mathetes.json",
                "methodius.json",
                "minucius_felix.json",
                "moses_of_chorene.json",
                "novatian.json",
                "pamphilus.json",
                "papias.json",
                "peter_of_alexandria.json",
                "polycarp.json",
                "rufinus.json",
                "tatian.json",
                "theodotus.json",
                "theophilus.json",
                "venantius.json",
                "victorinus.json",
                # ── Nicene & Post-Nicene (ANF/NPNF epub) ─────────────────
                "cyril_of_jerusalem.json",
                "gennadius_of_marseilles.json",
                "hilary_of_poitiers.json",
                "john_cassian.json",
                "socrates_scholasticus.json",
                "sozomen.json",
                "sulpitius_severus.json",
                "vincent_of_lrins.json",
                # ── Pearse / tertullian.org ───────────────────────────────
                "agapius_of_hierapolis.json",
                "ambrose.json",
                "asterius_of_amasea.json",
                "cosmas_indicopleustes.json",
                "dioscorus_of_alexandria.json",
                "epiphanius.json",
                "eunomius.json",
                "eusebius_of_caesarea.json",
                "praeparatio_evangelica.json",   # Gifford, 1903 (scripts/build_cited.py)
                "egeria.json",                   # McClure and Feltoe, 1919 (scripts/build_cited.py)
            "edessa.json",                   # Phillips; Cowper (scripts/build_cited.py)
            "life_of_porphyry.json",         # Hill, 1913 (scripts/build_cited.py)
            "pionius_life_of_polycarp.json", # Lightfoot, 1889 (scripts/build_cited.py)
            "history_of_the_patriarchs.json",  # Evetts, 1904-1915 (scripts/build_cited.py)
            "barlaam_and_ioasaph.json",      # Woodward and Mattingly, 1914 (scripts/build_cited.py)
                "evagrius_scholasticus.json",
                "gildas.json",
                "hermias.json",
                "isidore_of_seville.json",
                "john_bar_penkaye.json",
                "john_of_ephesus.json",
                "leontius_of_byzantium.json",
                "macarius_magnes.json",
                "nestorius.json",
                "optatus_of_milevis.json",
                "pacian_of_barcelona.json", "nemesius.json",
                "palladius.json",
                "philostorgius.json",
                "philoxenus_of_hierapolis.json",
                "photius.json",
                "possidius.json",
                "pseudo_hegesippus.json",
                "salvian.json",
                "severus_of_antioch.json",
                "sidonius_apollinaris.json",
                "theodore_of_mopsuestia.json",
                "theodoret.json",
                "timothy_i.json",
                # ── Added from Schaff (scripts/build_fathers.py) ──────────
                "church_councils.json",
                "apostolic_constitutions.json",
                "didascalia.json",               # Gibson, 1903 (scripts/build_religious_more.py)
                "statutes_of_the_apostles.json", # Horner's Ethiopic Statutes, 1904 (scripts/build_religious_more.py)
                "eusebius_chronicle.json",       # Bedrosian, 2008 (scripts/build_religious_more.py)
                "photius_codex_232.json",        # Harnack, 1923 (scripts/build_religious_more.py)
                "zachariah_chronicle.json",      # Hamilton and Brooks, 1899 (scripts/build_cited.py)
                "onomasticon.json",              # Wolf, 1971 (scripts/build_cited.py)
                "early_liturgies.json",
                "ancient_syriac_documents.json",
                "remains_of_the_second_and_third_centuries.json",
                "anatolius_and_minor_writers.json",
                "early_church_more.json",        # Muratorian Canon, prologues, Abercius, Scillitans (build_early_christian.py)
            "gelasian_decree.json",          # Pearse, 2000 (scripts/build_cited.py)
                "apostolic_tradition.json", "cassiodorus_variae.json",   # Easton, 1934; Hodgkin, 1886 (scripts/build_missing.py)
                # ── The Philokalia (scripts/build_philokalia.py) ──────────
                "philokalia.json",
                # ── Budge's Paradise of the Holy Fathers, from Wikisource (scripts/build_paradise.py)
                "paradise_of_the_fathers.json",
            ],
            "medieval": [
                "bede.json",
                "physiologus.json",              # Mladenova & Stoykov (scripts/build_beasts.py)
                "golden_legend.json",
                "imitation_of_christ.json",
                "rule_of_benedict.json",
                "divine_comedy_longfellow.json",
                "cloud_of_unknowing.json",
                "julian_revelations.json",
                "practice_of_presence.json",
                "blake.json",
                "milton.json",
                "pilgrims_progress.json",
                "medieval_writers.json",         # Anselm to Catherine (scripts/build_catholic_classics.py)
                "gregory_of_tours.json",         # Brehaut, 1916 (scripts/build_religious_more.py)
                "beowulf.json", "william_of_malmesbury.json", "alexiad.json", "summa_theologica.json",   # (scripts/build_missing.py)
            ],
            # the Reformation and its heirs (scripts/build_reformation.py)
            "reformation": [
                "book_of_concord.json",
                "luther.json",
                "calvin.json",
                "confessions.json",
                "knox.json",
                "latimer.json",
                "anglican_divines.json",
                "wesley.json",
                "catholic_reformation.json",     # Trent to Pascal (scripts/build_catholic_classics.py)
                "berkeley_dialogues.json",       # Berkeley, 1713 (scripts/build_missing.py)
            ],
        }
        for corpus, filenames in corpus_dirs.items():
            self._data.setdefault(corpus, {})
            for fname in filenames:
                path = self.data_dir / corpus / fname
                if not path.exists():
                    print(f"[WARN] Missing data file: {path}")
                    continue
                with open(path, encoding="utf-8") as f:
                    payload = json.load(f)
                books = self._as_one_work(fname, payload.get("books", {}))
                self._make_room(corpus, books)
                self._data[corpus].update(books)
                if payload.get("line_chunked"):          # (files that mark their books as cited by line: all, or a list)
                    chunked = payload["line_chunked"]
                    self._LINE_CHUNKED = tuple(self._LINE_CHUNKED) + tuple(
                        chunked if isinstance(chunked, list) else books)
                # ...and, where a file says, each chapter's last line, so a line in its last passage is found
                # ("Hamlet 5.2.400": that passage starts at 380, and its end isn't otherwise recorded)
                for book, chapters in payload.get("last_lines", {}).items():
                    for chap, last in chapters.items():
                        self._last_lines[(book, chap)] = last
                # Store per-book source string for footer display
                file_source = payload.get("source", "")
                sources = {b: file_source for b in books} if file_source else {}
                # ...overridden per book where a file mixes translators (plato.json)
                sources.update(payload.get("book_sources", {}))
                self._book_sources.update(sources)
                # Book names repeat across corpora (Plato's "Apology" and
                # Rufinus' in patristics): keep each corpus's own credits too
                self._corpus_sources.setdefault(corpus, {}).update(sources)
                self._book_file.update({(corpus, b): fname for b in books})
        # The Perseus library (scripts/build_perseus.py): a file per author, all classical
        perseus = self.data_dir / "classical" / "perseus"
        if (perseus / "aliases.json").exists():         # catalogue titles: "Germania", "Annales"...
            for alias, book in json.loads((perseus / "aliases.json").read_text(encoding="utf-8")).items():
                ALIASES.setdefault(alias, book)
        for path in sorted(perseus.glob("*.json")):
            if path.name in ("index.json", "aliases.json", "originals.json"):
                continue
            with open(path, encoding="utf-8") as f:
                payload = json.load(f)
            books = payload.get("books", {})
            self._make_room("classical", books)
            self._data["classical"].update(books)
            self._book_file.update({("classical", b): path.name for b in books})
            sources = {b: payload.get("source", "") for b in books}
            sources.update(payload.get("book_sources", {}))
            self._book_sources.update(sources)
            self._corpus_sources.setdefault("classical", {}).update(sources)
        self._separate_corpora()
        self._aliases_to_renamed()
        for corpus in ("classical", "medieval", "ancient_near_east", "english", "arthurian"):
            self._regroup_line_chunks(corpus, self._LINE_CHUNKED)
        # Chapters numbered "I.1" (book I, chapter 1: Aristotle's Physics, Topics...) as "1.1",
        # the way every other work's are -- the reference parser can't read a Roman numeral there
        for books in self._data.values():
            for book, chapters in books.items():
                if isinstance(chapters, dict) and chapters and all(_ROMAN_CHAPTER.match(k) for k in chapters):
                    renamed = {_arabic_chapter(k): v for k, v in chapters.items()}
                    if len(renamed) == len(chapters):
                        books[book] = renamed

        # Normalize chapter shape: some source files store a chapter as a bare
        # string (a single untitled passage) instead of {verse_num: text}.
        # Treat that string as verse "1" so lookups and random selection
        # don't crash on it (affects some ancient_near_east texts).
        for corpus, books in self._data.items():
            for book, chapters in books.items():
                if not isinstance(chapters, dict):
                    continue
                for chap_key, chap_val in list(chapters.items()):
                    if isinstance(chap_val, str):
                        chapters[chap_key] = {"1": chap_val}

        # Build book index respecting priority
        for corpus in CORPUS_PRIORITY:
            for book_name in self._data.get(corpus, {}):
                key = book_name.lower()
                if key not in self._book_index:
                    self._book_index[key] = (corpus, book_name)

    # Two Fathers often wrote works of the same title (Letters, Fragments, On the Holy Spirit, an
    # Ecclesiastical History), and a later file's book silently replaced an earlier one's of that name:
    # some 25 works were unreachable. The work that answered to the title before keeps it, so no
    # citation changes; the others are named with their author: "Ecclesiastical History (Socrates
    # Scholasticus)". An alias that names the author ("ecclesiastical history socrates") follows them.

    @staticmethod
    def _author_of(fname: str) -> str:
        words = fname.rsplit(".", 1)[0].replace("_", " ").split()
        small = {"of", "the", "and", "de"}
        return " ".join(w if (i and w in small) else w[:1].upper() + w[1:] for i, w in enumerate(words))

    def _make_room(self, corpus: str, books: dict) -> None:
        """Before `books` are added: rename any book of the same title already there to "Title (Author)"."""
        stored = self._data.setdefault(corpus, {})
        for title in [b for b in books if b in stored]:
            earlier = self._book_file.get((corpus, title))
            if not earlier:
                continue
            name = f"{title} ({self._author_of(earlier)})"
            if name in stored or name in books:
                continue
            stored[name] = stored.pop(title)
            self._book_file[(corpus, name)] = earlier
            if title in self._book_sources:
                self._book_sources[name] = self._book_sources[title]
            if title in self._corpus_sources.get(corpus, {}):
                self._corpus_sources[corpus][name] = self._corpus_sources[corpus][title]
            self._renamed.setdefault(title, []).append(name)

    # The same title in two collections: Plato's "Apology" and Rufinus's, Aristotle's "On the Soul" and
    # Tertullian's, Iamblichus's "On the Mysteries" and Ambrose's. Only the first collection's could be found,
    # and it was credited to whichever file loaded last (Aristotle to Tertullian's translator). The book in the
    # collection looked in first keeps the title, so no citation changes, with its own credit; the other is
    # named with its author, as within a collection. A book that's the same text in both (Dionysius's works,
    # among the Apostolic Fathers and the Neoplatonists) stays as it is.
    _CROSS_NAMES = {("patristics", "Epistle of Barnabas"): "Epistle of Barnabas (Roberts and Donaldson)"}

    def _separate_corpora(self) -> None:
        order = CORPUS_PRIORITY + [c for c in self._data if c not in CORPUS_PRIORITY]
        first = {}
        for corpus in order:
            for title in list(self._data.get(corpus, {})):
                if title not in first:
                    first[title] = corpus
                    if title in self._corpus_sources.get(corpus, {}):
                        self._book_sources[title] = self._corpus_sources[corpus][title]
                    continue
                stored = self._data[corpus]
                if stored[title] == self._data[first[title]][title]:
                    continue
                earlier = self._book_file.get((corpus, title))
                name = self._CROSS_NAMES.get((corpus, title)) or (f"{title} ({self._author_of(earlier)})" if earlier else None)
                if not name or name in stored:
                    continue
                stored[name] = stored.pop(title)
                self._book_file[(corpus, name)] = earlier
                credit = self._corpus_sources.get(corpus, {}).get(title)
                if credit is not None:
                    self._book_sources[name] = self._corpus_sources[corpus][name] = credit
                self._renamed.setdefault(title, []).append(name)

    def _aliases_to_renamed(self) -> None:
        """"ecclesiastical history socrates" -> "Ecclesiastical History (Socrates Scholasticus)"."""
        for title, names in self._renamed.items():
            for name in names:
                author = name[len(title) + 2:-1].lower()
                words = [w for w in author.split() if len(w) > 3 and w not in ("great", "saint")]
                for alias, target in list(ALIASES.items()):
                    if target == title and any(w in alias for w in words):
                        ALIASES[alias] = name

    # Files that store a work a part per "book" -- Bede's five books as "Book I"..."Book V", the
    # Golden Legend a "book" per saint -- which left the works themselves impossible to cite, and
    # "Book I", "Lucy" or "Andrew" answering as books of their own
    _WHOLE_WORKS = {"bede.json": "Ecclesiastical History of the English People",
                    "golden_legend.json": "The Golden Legend"}

    def _as_one_work(self, fname: str, books: dict) -> dict:
        """Bede as one work cited book.chapter ("Bede 3.5:1"); the Golden Legend as one with a
        chapter per life, in its order, the life's title leading it ("Golden Legend 54")."""
        name = self._WHOLE_WORKS.get(fname)
        if name is None:
            return books
        work = {}
        for i, (part, chapters) in enumerate(books.items(), 1):
            m = re.fullmatch(r"Book ([IVX]+)", part)
            if m:
                for chap, verses in chapters.items():
                    work[f"{_roman_int(m.group(1))}.{chap}"] = verses
                continue
            verses = {}
            for chap_verses in chapters.values():
                for text in (chap_verses.values() if isinstance(chap_verses, dict) else [chap_verses]):
                    verses[str(len(verses) + 1)] = text
            if verses and not verses["1"].lstrip("*").lower().startswith(part.lower()[:20]):
                verses["1"] = f"*{part}*\n{verses['1']}"
            work[str(i)] = verses
        return {name: work}

    # ── Public API ─────────────────────────────────────────────────────────────

    def random_verse(self, rng=None, traditions=None) -> dict:
        """A random passage from anywhere (or from the TRADITIONS keys in `traditions`): a
        tradition first, each as likely as the next, then a book in it, then a passage in
        the book -- so the biggest texts (the Guru Granth Sahib's 60,000 lines, Plutarch)
        don't crowd out the rest, as picking among all passages at once did."""
        import random as _random
        rng = rng or _random
        # (Mishnah, Talmud, Zohar and hadith are live lookups, not in _data)
        SKIP_BOOKS = HIDDEN_BOOKS
        allowed, traditions = traditions, []
        for key, (_, corpora) in TRADITIONS.items():
            if allowed is not None and key not in allowed:
                continue
            books = [(c, b, key) for c in corpora for b, chapters in self._data.get(c, {}).items()
                     if b not in SKIP_BOOKS and any(chapters.values())
                     and not (key == "bible" and allowed is not None and "apocrypha" not in allowed
                              and b in BIBLE_APOCRYPHA)]
            if books:
                traditions.append(books)
        if not traditions:
            return {"found": False, "error": "No verse data loaded.", "suggestions": []}
        corpus, book, tradition_key = rng.choice(rng.choice(traditions))
        chapters = self._data[corpus][book]
        chap = rng.choice([c for c, v in chapters.items() if v])
        verse = rng.choice(list(chapters[chap]))
        text = self._data[corpus][book][chap][verse]
        source = self._book_sources.get(book, book)
        ref = self._cite(book, chap, verse)
        return {
            "found": True,
            "reference": ref,
            "text": text,
            "source": source,
            "book": book,
            "chapter": chap,
            "verse": verse,
            "tradition": tradition_key,
        }

    def random_verse_from_book(self, book_raw: str) -> dict:
        """Pick a random verse from a specific book."""
        import random as _random
        corpus, canon_book = self._resolve_book(book_raw)
        if canon_book and self._resolve_exact(book_raw)[1] is None and self._guessed(book_raw, canon_book):
            return self._did_you_mean(book_raw, book_raw.strip(), canon_book)
        if canon_book is None:
            return {
                "found": False,
                "error": f"Unknown book: **{book_raw}**",
                "suggestions": self._suggest_books(book_raw),
            }
        chapters = self._data[corpus].get(canon_book, {})
        if not chapters:
            return {"found": False, "error": f"No data found for **{canon_book}**.", "suggestions": []}

        # (some books have empty chapters -- gaps in the Enneads, Enoch -- which
        # random.choice would crash on)
        chap = _random.choice([c for c, v in chapters.items() if v] or list(chapters))
        verses = chapters[chap]
        if not verses:
            return {"found": False, "error": f"No data found for **{canon_book}**.", "suggestions": []}
        verse = _random.choice(list(verses.keys()))
        text = verses[verse]
        source = self._book_sources.get(canon_book, canon_book)
        return {
            "found": True,
            "reference": self._cite(canon_book, chap, verse),
            "text": text,
            "source": source,
            "book": canon_book,
            "chapter": chap,
            "verse": verse,
        }

    def random_verse_from_books(self, book_list: list[str]) -> dict:
        """Pick a random verse from a list of book names."""
        import random as _random
        candidates = []
        for book_name in book_list:
            for corpus in self._data.values():
                if book_name in corpus:
                    for chap, verses in corpus[book_name].items():
                        for verse in verses.keys():
                            candidates.append((book_name, corpus, chap, verse))
                    break
        if not candidates:
            return {"found": False, "error": "No verse data found for those books.", "suggestions": []}
        book_name, corpus, chap, verse = _random.choice(candidates)
        text = corpus[book_name][chap][verse]
        source = self._book_sources.get(book_name, book_name)
        return {
            "found": True,
            "reference": self._cite(book_name, chap, verse),
            "text": text,
            "source": source,
            "book": book_name,
            "chapter": chap,
            "verse": verse,
        }


    def corpora_names(self) -> list[str]:
        return [c for c in CORPUS_PRIORITY if self._data.get(c)]

    def chapter_count(self, book_name: str) -> int | None:
        """Return number of chapters for a locally-loaded book, or None."""
        for corpus in self._data.values():
            if book_name in corpus:
                return len(corpus[book_name])
        return None

    def chapter_keys(self, book_name: str) -> list[str] | None:
        """Return this book's real chapter keys, sorted, or None if not local."""
        for corpus in self._data.values():
            if book_name in corpus:
                def _sort_key(k):
                    try:
                        return [int(x) for x in re.split(r"[.\s]+", k) if x]
                    except ValueError:
                        return [0]
                return sorted(corpus[book_name].keys(), key=_sort_key)
        return None

    def chapter_verse_summary(self, book_name: str) -> list[int]:
        """Return [verse_count_ch1, verse_count_ch2, ...] in chapter order, or [] if not local."""
        keys = self.chapter_keys(book_name)
        if keys is None:
            return []
        for corpus in self._data.values():
            if book_name in corpus:
                return [len(corpus[book_name][k]) for k in keys]
        return []

    def section_books(self, book_list: list[str]) -> list[tuple[str, int | None]]:
        """Return [(book_name, chapter_count_or_None)] for a list of books,
        filtered to only those actually loaded (or always-available via API)."""
        loaded = {name for books in self._data.values() for name in books}
        mishnah_available = {
            v.replace("Mishnah_", "").replace("_", " ")
            for v in MISHNAH_TRACTATES.values()
        }
        talmud_available = set(TALMUD_TRACTATES.values())
        hadith_available  = set(COLLECTION_DISPLAY.values())
        always_available  = {"Zohar"} | mishnah_available | talmud_available | hadith_available

        result = []
        for b in book_list:
            if b in loaded or b in always_available:
                result.append((b, self.chapter_count(b)))
        return result

    # Works stored as one passage per few lines, keyed "book.firstline"
    # ("1.1", "1.5", ...: Murray's Homer, cut at his every-5th-line markers so
    # each passage matches the same Greek lines). Regrouped on load into
    # book -> {first line: text}, so "Iliad 1" is a book and "Iliad 1:7" the
    # passage containing line 7.
    _LINE_CHUNKED = ("Iliad", "Odyssey", "Inferno", "Purgatorio", "Paradiso",
                     "Works and Days", "Shield of Heracles", "Enuma Elish")

    def _regroup_line_chunks(self, corpus: str, books) -> None:
        for book in books:
            data = self._data.get(corpus, {}).get(book)
            if not data or not all(re.fullmatch(r"\d+\.\d+", k) for k in data):
                continue
            regrouped: dict[str, dict] = {}
            for key, val in data.items():
                b, line = key.split(".")
                text = val.get("1", "") if isinstance(val, dict) else val
                regrouped.setdefault(b, {})[line] = text
            for b in regrouped:
                regrouped[b] = dict(sorted(regrouped[b].items(), key=lambda kv: int(kv[0])))
            self._data[corpus][book] = regrouped

    def _cite(self, book: str, chap, verse) -> str:
        """The reference shown for a passage: a one-chapter book's chapter left out ("Jude 3", "Sir Orfeo 227")."""
        if str(chap) == "1" and any(list(books.get(book, {})) == ["1"] for books in self._data.values()):
            return f"{book} {verse}"
        return f"{book} {chap}:{verse}"

    def _one_chapter(self, book_raw: str) -> bool:
        """A book that is all one chapter (Sir Orfeo, Wace, Jude): as the owner asked, its numbers are verses (or
        lines) and its chapter is never named -- "Jude 3", "Sir Orfeo 233-260", not "Jude 1:3"."""
        corpus, book = self._resolve_book(book_raw)
        return bool(corpus and list(self._data.get(corpus, {}).get(book, {})) == ["1"])

    @staticmethod
    def _line_span(chap_data: dict, start: int, end: int) -> tuple[int, int, list]:
        """For a line-chunked book: the passages covering lines start..end,
        as (first line, last line, [passage starts])."""
        starts = sorted(int(k) for k in chap_data)
        start, end = min(start, end), max(start, end)                  # (260-233 is 233-260)
        first = max((s for s in starts if s <= start), default=starts[0])
        end = max(end, first)                                          # (line 0: the first passage)
        chosen = [s for s in starts if first <= s <= end]
        nxt = [s for s in starts if s > chosen[-1]]
        # (the book's last passage: its length isn't recorded, so claim no more than was asked)
        last = nxt[0] - 1 if nxt else max(chosen[-1], min(chosen[-1] + 4, end))
        return first, last, chosen

    # Works whose verses are numbered straight through the book and cited by
    # that number alone ("Dhammapada 183"), though stored by chapter.
    _VERSE_NUMBERED = ("Dhammapada", "Sutta Nipata")

    # Chapters a work's contents name but its text never marks, so a citation of them finds nothing: say why.
    _THEOLOGY_III = {"3": "1", "4": "2", "5": "2", "6": "2", "8": "7"}     # (where each one's subject is found)
    _UNMARKED_CHAPTERS = {
        ("Theology of Plato", f"3.{n}"): (
            f"**Theology of Plato** 3.{n} isn't marked in the text. The Greek manuscripts never divided this part "
            f"of the third book: the 1618 Greek edition notes that chapters III–VI aren't marked, and VIII isn't "
            f"either, so no one knows exactly where they begin. Its words are all there, inside chapter 3.{where} "
            f"— try `!verse Theology of Plato 3.{where}`.")
        for n, where in _THEOLOGY_III.items()}

    def _locate_numbered_verse(self, book: str, chap_key: str, verse_start, verse_end):
        """A bare number beyond the last chapter is a verse number; a verse
        given with the wrong chapter is found in the right one."""
        chapters = self._data.get("buddhist", {}).get(book, {})
        if verse_start is None and chap_key.isdigit() and chap_key not in chapters:
            verse_start = verse_end = int(chap_key)
        if verse_start is None:
            return chap_key, verse_start, verse_end
        end = verse_end or verse_start
        if chap_key in chapters and str(verse_start) in chapters[chap_key]:
            return chap_key, verse_start, end
        for key, verses in chapters.items():
            if str(verse_start) in verses:
                return key, verse_start, end
            # verses translated as one are stored under the first, labelled
            # "(vv. 58–59)" / "(vv. 1006–1008)"
            for v, text in verses.items():
                m = re.match(r"(?:\*[^\n]*\*\n)?\(vv\. (\d+)–(\d+)\)", text)
                if m and int(m.group(1)) <= verse_start <= int(m.group(2)):
                    return key, int(v), max(end, int(m.group(2)))
        return chap_key, verse_start, verse_end

    def _guessed(self, typed: str, book: str) -> bool:
        """Whether reading `typed` as `book` is a guess too far to make silently: more than a slip of
        a letter or two from the book's name and every one of its aliases ("Against Heresies" was
        answered with Cicero's Against Verres; "Jhon" and "Genisis" are plainly John and Genesis)."""
        typed = typed.lower().strip()
        if re.match(r"\d\s", book) and not re.match(r"\d", typed):
            return True                                   # "Corinthians": the first or the second?
        names = [book.lower()] + [a for a, target in ALIASES.items() if target == book]
        allowed = 1 if len(typed) < 8 else 2
        return min(_edit_distance(typed, n) for n in names) > allowed

    def _did_you_mean(self, reference: str, typed: str, guess: str) -> dict:
        """The reply to a book I don't have, with the closest few to choose from."""
        rest = reference.strip()[len(typed):]
        names = [guess] + [s for s in self._suggest_books(typed) if s != guess]
        refs = [f"{name}{rest}" for name in names[:3]]
        return {"found": False, "error": f"I don't have a book called **{typed}**.",
                "suggestions": refs, "did_you_mean": refs}

    def get_verse(self, reference: str, _quran_api: bool = True, whole: bool = False) -> dict:
        """A passage by reference, tagged with the TRADITIONS key it belongs to ("tradition",
        None when unsure), so a server that has turned that tradition off can leave it out. whole: "Wace 1" is
        the whole of a one-chapter book (the !books browser), not its verse 1."""
        result = self._get_verse(reference, _quran_api, whole)
        typed = re.match(r"^(.+?)\s+[\d¶]", reference.strip())
        if result.get("found") and typed:
            typed = typed.group(1)
            book = result.get("book")                         # (some paths give only the reference)
            if not book:
                named = re.match(r"^(.+?)\s+[\d¶]", result.get("reference", ""))
                book = named.group(1) if named else None
            if (book and self._resolve_exact(typed)[1] is None and self._resolve_fuzzy(typed)[1] == book
                    and self._guessed(typed, book)):
                return self._did_you_mean(reference, typed, book)
        if result.get("found") and "tradition" not in result:
            result["tradition"] = self.tradition_of(result)
        return result

    def tradition_of(self, result: dict):
        """The TRADITIONS key of a passage: its own "tradition" when it has one (a title can be in two
        corpora), else from its book; None when unsure."""
        if result.get("tradition"):
            return result["tradition"]
        book = result.get("book")
        if not book:
            m = re.match(r"^(.+?)\s+[\d¶]", result.get("reference", ""))
            book = m.group(1) if m else None
        corpus = self._resolve_book(book)[0] if book else None
        return CORPUS_TRADITION.get(corpus)

    # ── How a reference is read ────────────────────────────────────────────────
    # A reference goes to the first reader below that recognises it; the order matters (Plato's
    # "Republic 514a" before the Talmud's "Berakhot 2a", which both end in a number and a letter).
    # Each takes the reference and returns a result, or None to pass it on. Then the general
    # "Book chapter:verse" parser; then, for a book that isn't stored here, the online libraries.
    # tests/test_reference_readers.py pins the order and each reader.

    def _readers_before_parsing(self, online: bool = True) -> list:
        """[(name, read(ref), the tradition its results belong to, or None to work it out)]."""
        readers = [
            ("the Quran, from the Quran API", self._read_quran, "islamic"),
            ("the Pali Canon, from SuttaCentral", self._read_sutta, "buddhist"),
            ("the Gita's other translations, from the Gita API", self._read_gita, "hindu"),
            ("Sikh scripture, from BaniDB", self._read_bani, "sikh"),
        ] if online else []
        return readers + [
            ("the Epistle of Jeremiah (Baruch 6)", lambda ref: self._read_epistle_of_jeremiah(ref, online), None),
            ("the ancient Near East (Baal N:M, Muallaqat N:M)", self._try_ancient_near_east, None),
            ("Plato by Stephanus page", self._try_stephanus, None),
            ("the Babylonian Talmud by page", self._read_talmud, "jewish"),
            ("the Zohar", self._read_zohar, "jewish"),
            ("Delphi 1:N and 2:N", self._read_delphi, None),
            ("Child's ballads by number and version (Child 12A:5)", self._read_child, "ballads"),
            ("the Shepherd of Hermas by Vision, Mandate or Similitude", self._try_hermas, None),
            ("anything Sefaria has that the parser can't read", self._read_unparseable, "jewish"),
        ]

    def _readers_for_unknown_books(self) -> list:
        """[(name, read(ref, book, chapter, verse, end), tradition)] for a book that isn't stored here."""
        return [
            ("the Mishnah", lambda ref, b, c, v, e: self._try_sefaria(b, c, v, e), "jewish"),
            ("the Jerusalem Talmud", lambda ref, b, c, v, e: self._try_yerushalmi(b, c, v), "jewish"),
            ("the Tosefta", lambda ref, b, c, v, e: self._try_tosefta(b, c, v), "jewish"),
            ("the Targumim", lambda ref, b, c, v, e: self._try_targum(ref), "jewish"),
            ("the Midrash", lambda ref, b, c, v, e: self._try_midrash(b, c, v), "jewish"),
            ("Kabbalah", lambda ref, b, c, v, e: self._try_kabbalah(b, c, v), "jewish"),
            ("the Mishneh Torah", lambda ref, b, c, v, e: self._try_mishneh_torah(ref), "jewish"),
            ("the Guide for the Perplexed", lambda ref, b, c, v, e: self._try_guide(ref), "jewish"),
            ("the hadith", lambda ref, b, c, v, e: self._try_hadith(ref), "islamic"),
            ("the rest of Sefaria's library (Rashi on Genesis, the Kuzari...)",
             lambda ref, b, c, v, e: __import__("sefaria_lookup").fetch_sefaria_any(ref), "jewish"),
        ]

    def _homer_lines(self, ref: str) -> str:
        """Homer is cited book.line ("Iliad 6.440-465"); the general parser only takes a dot without a
        range, so the dot is read as a colon."""
        m = re.match(r"^(.+?)\s+(\d+)\.(\d+\s*[-–]\s*\d+)$", ref)
        if m and self._resolve_book(m.group(1))[1] in self._LINE_CHUNKED:
            return f"{m.group(1)} {m.group(2)}:{m.group(3)}"
        # Shakespeare, act.scene.line: "Hamlet 3.1.56-90" is scene 3.1, lines 56-90
        m = re.match(r"^(.+?)\s+(\d+\.\d+)\.(\d+\s*[-–]\s*\d+)$", ref)
        if m and self._resolve_book(m.group(1))[1] in self._LINE_CHUNKED:
            return f"{m.group(1)} {m.group(2)}:{m.group(3)}"
        # ...and his prologues, inductions ("0") and epilogues ("6"), by name: "Henry V epilogue 3"
        m = re.match(r"^(.+?)\s+(prologue|induction|epilogue)(?:\s+(\d+)(?:\s*[-–]\s*(\d+))?)?$", ref, re.I)
        if m and self._resolve_book(m.group(1))[0] == "shakespeare":
            chap = "6" if m.group(2).lower() == "epilogue" else "0"
            if chap not in self._data["shakespeare"].get(self._resolve_book(m.group(1))[1], {}):
                chap += ".1"                                       # (the Shrew's Induction is two scenes)
            return f"{m.group(1)} {chap}" + (f":{m.group(3)}" if m.group(3) else "") + \
                (f"-{m.group(4)}" if m.group(4) else "")
        # A one-chapter book is cited by verse alone: "Sir Orfeo 233" or "Jude 3-5" is 1:233, 1:3-5
        m = re.match(r"^(.+?)\s+(\d+)(?:\s*[-–]\s*(\d+))?$", ref)
        if m and self._one_chapter(m.group(1)):
            return f"{m.group(1)} 1:{m.group(2)}" + (f"-{m.group(3)}" if m.group(3) else "")
        return ref

    def _read_quran(self, ref):
        """Abdel Haleem (or any translation named after it) from the Quran API, with our own Pickthall
        for "pickthall" and whenever the API can't be reached."""
        import quran_lookup
        return quran_lookup.get_quran(ref, lambda r: self.get_verse(r, _quran_api=False))

    def _read_sutta(self, ref):
        """MN 1, SN 56.11, AN 3.65..."""
        import sutta_lookup
        return sutta_lookup.get_sutta(ref)

    def _read_gita(self, ref):
        """The Gita in a named translation or commentary (plain "Gita 2:47" stays our Purohit)."""
        import gita_lookup
        return gita_lookup.get_gita(ref, lambda r: self.get_verse(r, _quran_api=False))

    def _read_bani(self, ref):
        """The Dasam Granth, Bhai Gurdas, more Guru Granth Sahib translations."""
        import banidb_lookup
        return banidb_lookup.get_bani(ref, lambda r: self.get_verse(r, _quran_api=False))

    def _read_epistle_of_jeremiah(self, ref, online=True):
        """Chapter 6 of Baruch in the KJV's Apocrypha. It has one chapter: "Epistle of Jeremiah 1" is
        all of it, "1:5" or "5" its fifth verse."""
        m = re.match(r"^(?:the\s+)?(?:epistle|letter|ep\.?|let\.?)\s*(?:of\s+)?jer(?:emiah|\.)?"
                     r"(?:\s+(1:)?(\d+(?:\s*[-–]\s*\d+)?))?\s*$", ref, re.IGNORECASE)
        if not m:
            return None
        whole = m.group(2) is None or (m.group(1) is None and m.group(2) == "1")
        return self._get_verse("Baruch 6" if whole else f"Baruch 6:{m.group(2)}", online)

    def _read_talmud(self, ref):
        """"Talmud Berakhot 2a:3", "Gemara Shabbat 31a", "Berakhot 2a:3": a page (daf) and side."""
        return get_talmud(ref) if re.search(r"\d+[ab]", ref, re.IGNORECASE) else None

    def _read_zohar(self, ref):
        """"Zohar Bereshit 5", "Zohar 1:1a:3", or "Zohar" alone for one at random."""
        if not re.match(r"^(?:the\s+)?zohar\b", ref, re.IGNORECASE):
            return None
        return self._try_zohar_raw(ref) or {
            "found": False,
            "error": "Could not fetch that Zohar reference.\nFormat: `Zohar Bereshit 5` or just `Zohar` for random.",
            "suggestions": []}

    def _read_delphi(self, ref):
        """Delphi 1:N (the maxims) and Delphi 2:N (the oracular statements)."""
        delphi_m = re.match(r"^delphi\s+([12]):(\d+)$", ref, re.IGNORECASE)
        if not delphi_m:
            return None
        sub, num = delphi_m.group(1), delphi_m.group(2)
        book = "Delphic Maxims" if sub == "1" else "Oracular Statements"
        entries = self._data.get("classical", {}).get(book, {})
        if entries.get(num) is None:
            max_n = max((int(k) for k in entries), default=0)
            return {"found": False, "error": f"**{book}** has no entry {num}. (Max: {max_n})", "suggestions": []}
        return {"found": True, "reference": f"Delphi {sub}:{num}", "text": entries[num].get("1", ""),
                "source": book, "book": book, "chapter": int(num), "verse": 1}

    def _read_child(self, ref):
        """"Child 12" (version A of Lord Randal), "Child Ballads 12B", "Child 84A:3-5": a ballad by its number,
        version letter and stanzas. Its versions are chapters "12A", "12B"..., which the general parser can't
        read (a chapter there is a number)."""
        m = re.match(r"^(?:child(?:'s)?(?:\s+ballads?)?|ballad)\s*#?\s*(\d{1,3})\s*([A-Za-z]{0,2})"
                     r"(?:\s*:\s*(\d+)(?:\s*[-–]\s*(\d+))?)?\s*$", ref, re.IGNORECASE)
        book = self._data.get("ballads", {}).get("Child Ballads")
        if not m or not book:
            return None
        n, letters = int(m.group(1)), m.group(2).upper()
        versions = sorted((k for k in book if re.fullmatch(rf"{n}[A-Z]*", k)), key=lambda k: (len(k), k))
        if not versions:
            return {"found": False, "error": f"Child's ballads are numbered 1 to 305; there's no {n}.",
                    "suggestions": []}
        chapter = f"{n}{letters}" if letters else versions[0]
        if chapter not in book:
            return {"found": False, "error": f"Child {n} has versions {', '.join(v[len(str(n)):] or '(one)' for v in versions)}"
                                             f"; there's no {letters}.", "suggestions": []}
        stanzas = book[chapter]
        source = self._book_sources.get("Child Ballads", "")
        if m.group(3) is None:
            texts = [f"**[{k}]** {t}" for k, t in stanzas.items()]
            return {"found": True, "reference": f"Child {chapter}", "text": "\n".join(texts), "source": source,
                    "book": "Child Ballads", "chapter": chapter,
                    "pages": ["\n".join(texts[i:i + 15]) for i in range(0, len(texts), 15)]}
        first, last = int(m.group(3)), int(m.group(4) or m.group(3))
        texts = [f"**[{k}]** {stanzas[str(k)]}" for k in range(first, last + 1) if str(k) in stanzas]
        if not texts:
            return {"found": False, "error": f"Child {chapter} has stanzas {min(map(int, stanzas))} to "
                                             f"{max(map(int, stanzas))}.", "suggestions": []}
        span = f"{first}" if first == last else f"{first}–{last}"
        return {"found": True, "reference": f"Child {chapter}:{span}", "text": "\n".join(texts), "source": source,
                "book": "Child Ballads", "chapter": chapter, "verse": first}

    def _read_unparseable(self, ref):
        """A reference the general parser can't read may still be in Sefaria's library
        ("Jerusalem Talmud Makkot 2:7:2-3:7:1")."""
        if self._parse_reference(ref) is not None:
            return None
        # A bare name of a book we hold ("Job", "Genesis") is left unread, so that !verse gives a random verse
        # from it: Sefaria would answer with its own whole-book text (the JPS Tanakh), not the reader's translation
        if self._resolve_exact(ref)[1] is not None:
            return None
        import sefaria_lookup
        return sefaria_lookup.fetch_sefaria_any(ref)

    def _get_verse(self, reference: str, _quran_api: bool = True, whole: bool = False) -> dict:
        """
        Parse a free-form reference like "John 3:16" or "D&C 76:22-24"
        and return the verse text.
        """
        ref = reference.strip() if whole else self._homer_lines(reference.strip())
        for _name, read, tradition_key in self._readers_before_parsing(_quran_api):
            result = read(ref)
            if result is not None:
                return _tagged(result, tradition_key) if tradition_key else result

        parsed = self._parse_reference(ref)
        if parsed is None:
            return {
                "found": False,
                "error": f'Could not parse reference: **{ref}**\nTry: `Book Chapter:Verse`',
                "suggestions": self._suggest_books(ref),
            }

        # Ranges in a book we don't have may still be in Sefaria's library ("Mishnah Oholot 10:7-11:1")
        if len(parsed) == 6 and self._resolve_book(parsed[0])[1] is None:
            import sefaria_lookup
            any_result = sefaria_lookup.fetch_sefaria_any(ref)
            if any_result is not None:
                return _tagged(any_result, "jewish")

        # Cross-chapter range sentinel
        if len(parsed) == 6 and parsed[5] == "cross_chapter":
            book_raw, c1, v1, c2, v2, _ = parsed
            return self.get_verse_range(book_raw, c1, v1, c2, v2)

        # Multi-chapter range sentinel -- in a one-part poem cited by line, a range of lines ("Sir Orfeo 233-260")
        if len(parsed) == 6 and parsed[5] == "chap_range":
            book_raw, c1, _, c2, _, _ = parsed
            if self._one_chapter(book_raw):
                parsed = (book_raw, "1", int(c1), int(c2))
            else:
                return self.get_chapter_range(book_raw, c1, c2)

        book_raw, chapter, verse_start, verse_end = parsed
        corpus, canon_book = self._resolve_book(book_raw)

        # ── Kitab-i-Aqdas: paragraph-based, ignore verse number ──────────────
        if canon_book == "Kitab-i-Aqdas":
            chap_data = self._data.get("bahai", {}).get("Kitab-i-Aqdas", {}).get(str(chapter))
            if chap_data is None:
                max_p = max((int(k) for k in self._data.get("bahai", {}).get("Kitab-i-Aqdas", {})), default=190)
                return {"found": False, "error": f"**Kitáb-i-Aqdas** has no paragraph {chapter}. (Max: {max_p})", "suggestions": []}
            text = chap_data.get("1", "")
            return {"found": True, "reference": f"Kitáb-i-Aqdas ¶{chapter}",
                    "text": text, "source": "Bahá'í World Centre (1992)",
                    "book": "Kitab-i-Aqdas", "chapter": chapter, "verse": 1}
        if canon_book is None:
            for _name, read, tradition_key in self._readers_for_unknown_books():
                result = read(ref, book_raw, chapter, verse_start, verse_end)
                if result is not None:
                    return _tagged(result, tradition_key)
            return {
                "found": False,
                "error": f'Unknown book: **{book_raw}**',
                "suggestions": self._suggest_books(book_raw),
            }

        chap_key = chapter if isinstance(chapter, str) else str(chapter)
        # Books whose chapters are themselves "book.chapter" (Imitation of
        # Christ 3.5, Rig Veda 10.121): "3.5" with no verse is that chapter
        book_chapters = self._data[corpus].get(canon_book, {}) if corpus else {}
        if (verse_start is not None and verse_end is None and chap_key not in book_chapters
                and (f"{chap_key}.{verse_start}" in book_chapters
                     or (canon_book, f"{chap_key}.{verse_start}") in self._UNMARKED_CHAPTERS)):
            chap_key, chapter, verse_start = f"{chap_key}.{verse_start}", f"{chap_key}.{verse_start}", None
        # A one-part poem cited by line alone ("Works and Days 289")
        if (list(book_chapters) == ["1"] and verse_start is None          # ("Samson Agonistes 41" too)
                and chap_key.isdigit() and chap_key != "1"):
            verse_start = verse_end = int(chap_key)
            chap_key = chapter = "1"
        if canon_book in self._VERSE_NUMBERED:
            chap_key, verse_start, verse_end = self._locate_numbered_verse(
                canon_book, chap_key, verse_start, verse_end)
            chapter = chap_key
        chap_data = self._data[corpus].get(canon_book, {}).get(chap_key)
        if chap_data is None and (canon_book, chap_key) in self._UNMARKED_CHAPTERS:
            return {"found": False, "error": self._UNMARKED_CHAPTERS[(canon_book, chap_key)], "suggestions": []}
        if chap_data is None:
            def _chap_sort(k):
                try: return [int(x) for x in k.split('.')]
                except: return [0]
            all_keys = sorted(self._data[corpus][canon_book].keys(), key=_chap_sort)
            max_chap = all_keys[-1] if all_keys else "0"
            min_chap = all_keys[0] if all_keys else "0"
            range_note = f"{min_chap}–{max_chap}" if min_chap != "1" else max_chap
            # a book whose chapters skip numbers (Igros Kodesh: a selection, by the letters' own numbers): name
            # the nearest ones, so the range doesn't promise every number in it
            nums = [int(k) for k in all_keys if k.isdigit()]
            if (len(nums) == len(all_keys) and nums and len(nums) < nums[-1] - nums[0] + 1
                    and str(chapter).isdigit() and nums[0] < int(chapter) < nums[-1]):
                below = max(n for n in nums if n < int(chapter))
                above = min(n for n in nums if n > int(chapter))
                range_note += f", with gaps; the nearest are {below} and {above}"
            return {
                "found": False,
                "error": f'**{canon_book}** has no chapter {chapter}. (Available: {range_note})',
                "suggestions": [],
            }

        source_map = {
            "kjv":               "King James Bible (with Apocrypha)",
            "lds":               "LDS Standard Works",
            "brenton":           "Brenton Septuagint",
            "charles":           "R.H. Charles",
            "apostolic_fathers": "Apostolic Fathers (J.B. Lightfoot)",
            "quran":             "The Glorious Quran (Pickthall)",
            "classical":         "Classical & Ancient Texts",
            "jewish":            "Jewish Hellenistic Texts",
            "bahai":             "Bahá'í Writings",
            "qumran":            "Open Dead Sea (machine draft)",
            "gnostic":           "Gnostic & Esoteric Texts",
            "dharmic":           "Dharmic Scriptures Team (2008)",
            "buddhist":          "Buddhist Texts",
            "nt_apocrypha":      "Apocrypha of the New Testament (ANF VIII)",
            "chinese":           "Chinese Classics (Legge)",
            "sufi":              "Sufi Poetry",
            "sikh":              "Sikh Scripture",
            "jain":              "Jaina Sutras (Jacobi)",
            "shinto":            "Shinto Texts",
            "zoroastrian":       "Zoroastrian Texts",
            "mesoamerican":      "Mesoamerican Texts",
            "finnish":           "The Kalevala",
            "celtic":            "The Mabinogion",
            "norse":            "The Poetic Edda (Bellows) & Old Norse Poems (Hollander)",
            "patristics":       "Church Fathers (ANF/NPNF/Pearse)",
            "medieval":         "Medieval (Bede, Golden Legend)",
            "reformation":      "Reformation (Luther, Calvin, the confessions)",
            "english":          "Medieval English Poetry",
            "shakespeare":      "Folger edition",
            "ancient_near_east":          "Ancient Near Eastern Texts",
            "esoteric":         "Magic & Esotericism",
        }

        # Determine source string — prefer per-book source, fall back to corpus map
        source = self._book_sources.get(canon_book, source_map.get(corpus, corpus))

        # Psalms 151-155 are stored as book "Psalm 151", chapter "151" --
        # don't label them "Psalm 151 151:1".
        chap_label = canon_book if canon_book.endswith(f" {chapter}") else f"{canon_book} {chapter}"
        one_chapter = list(book_chapters) == ["1"]
        if one_chapter:
            chap_label = canon_book                            # (a one-chapter book: "Jude 3", not "Jude 1:3")

        # Whole chapter requested (no verse number given)
        if verse_start is None:
            sorted_verses = sorted(chap_data.keys(), key=lambda x: (int(re.sub(r'\D', '', x) or 0), x))
            texts = [f"**[{v}]** {chap_data[v]}" for v in sorted_verses]

            # Split into pages of 20 verses
            PAGE_SIZE = 15
            pages = ["\n".join(texts[i:i+PAGE_SIZE]) for i in range(0, len(texts), PAGE_SIZE)]

            return {
                "found": True,
                "reference": chap_label,
                "text": "\n".join(texts),
                "source": source,
                "pages": pages,   # present if chapter needs pagination
            }

        if verse_end is None:
            verse_end = verse_start

        if canon_book in self._LINE_CHUNKED and chap_data:
            # a one-part poem is cited by line alone: "Sir Orfeo 233-260", not "Sir Orfeo 1:233-260"
            one_part = list(book_chapters) == ["1"]
            final = max(int(k) for k in chap_data)
            known_last = self._last_lines.get((canon_book, chap_key))
            if verse_start > (known_last or final + 4):
                where = canon_book if one_part else f"{canon_book} {chapter}"
                return {
                    "found": False,
                    "error": (f"{where} has no line {verse_start} (it ends at line {known_last})." if known_last
                              else f"{where} has no line {verse_start} (its last passage starts at line {final})."),
                    "suggestions": [],
                }
            first, last, chosen = self._line_span(chap_data, verse_start, verse_end)
            if known_last and chosen[-1] == final:                 # (the last passage: its end is known)
                last = known_last
            texts = [f"**[{s}]** {chap_data[str(s)]}" for s in chosen]
            span = f"{first}" if first == last else f"{first}–{last}"
            return {
                "found": True,
                "reference": f"{canon_book} {span}" if one_part else f"{chap_label}:{span}",
                "text": "\n".join(texts),
                "source": source,
            }

        texts = []
        for v in range(verse_start, verse_end + 1):
            val = chap_data.get(str(v))
            if val:
                t = val if isinstance(val, str) else val.get("1", "")
                if t:
                    texts.append(f"**[{v}]** {t}")

        if not texts:
            max_v = max((int(re.sub(r"\D", "", k) or 0) for k in chap_data), default=0)
            where = canon_book if one_chapter else f"{canon_book} {chapter}"
            return {
                "found": False,
                "error": f'Verse {verse_start} not found in {where}. (Max verse: {max_v})',
                "suggestions": [],
            }

        verse_label = f"{verse_start}" if verse_start == verse_end else f"{verse_start}–{verse_end}"
        return {
            "found": True,
            "reference": f"{canon_book} {verse_label}" if one_chapter else f"{chap_label}:{verse_label}",
            "text": "\n".join(texts),
            "source": source,
        }

    def search(self, query: str, limit: int = 5, offset: int = 0) -> tuple[list[dict], int]:
        """
        Full-text search across all loaded data.
        Returns (results, total_count).
        Exact phrase matches rank above all-words-present matches.
        """
        q = query.lower().strip()
        words = q.split()
        all_hits = []
        for corpus, books in self._data.items():
            for book, chapters in books.items():
                if book in HIDDEN_BOOKS:
                    continue
                for chap, verses in chapters.items():
                    for verse, text in verses.items():
                        t = text.lower() if isinstance(text, str) else ""
                        if not t:
                            continue
                        if q in t:
                            score = 2
                        elif all(w in t for w in words):
                            score = 1
                        else:
                            continue
                        all_hits.append({
                            "reference": self._cite(book, chap, verse),
                            "text": text,
                            "source": self._book_sources.get(book, corpus),
                            "book": book,
                            "_score": score,
                        })
        all_hits.sort(key=lambda x: (-x["_score"], x["reference"]))
        total = len(all_hits)
        results = all_hits[offset:offset + limit]
        for r in results:
            del r["_score"]
        return results, total

    def search_by_corpus(self, query: str, corpora=None) -> dict[str, list[dict]]:
        """
        Full-text search grouped by corpus, optionally only in `corpora`
        (see TRADITIONS). Returns {corpus_label: [hit, ...]} with all hits.
        Results are cached per query (up to 64 queries).
        """
        q = query.lower().strip()
        if not re.search(r"[^\W_]", q):                    # nothing to look for: "$", "*", "~"
            return {}
        corpora = frozenset(corpora) if corpora else None
        # Check cache
        cached = self._search_cache.get((q, corpora))
        if cached is not None:
            return cached

        words = q.split()

        _LABELS = {
            "kjv":              "📖 Bible (KJV)",
            "lds":              "📯 LDS Standard Works",
            "brenton":          "📖 Brenton Septuagint",
            "charles":          "👼 Pseudepigrapha (Charles)",
            "apostolic_fathers":"⛪ Apostolic Fathers",
            "quran":            "☪️ Quran & Hadith",
            "classical":        "🏛️ Classical",
            "jewish":           "✡️ Jewish Texts",
            "bahai":            "🌍 Baháʼí",
            "qumran":           "🏺 Dead Sea Scrolls",
            "gnostic":          "🧿 Gnostic / Hermetic",
            "dharmic":          "☸️ Dharmic",
            "buddhist":         "☸️ Buddhist",
            "nt_apocrypha":     "📜 New Testament Apocrypha",
            "chinese":          "☯️ Chinese Classics",
            "sufi":             "🌹 Sufi Poetry",
            "sikh":             "🪯 Sikh",
            "jain":             "🤚 Jain",
            "shinto":           "⛩️ Shinto",
            "zoroastrian":      "🔥 Zoroastrian",
            "mesoamerican":     "🌽 Mesoamerican",
            "finnish":          "🦢 Finnish",
            "celtic":           "☘️ Celtic",
            "norse":            "🌲 Norse",
            "ancient_near_east":          "🌙 Ancient Near East",
            "patristics":       "⛪ Church Fathers",
            "medieval":         "📜 Medieval",
            "reformation":      "✝️ Reformation",
            "shakespeare":      "🎭 Shakespeare",
            "esoteric":         "🔮 Magic & Esotericism",
        }

        by_corpus: dict[str, list[dict]] = {}
        for corpus, books in self._data.items():
            if corpora and corpus not in corpora:
                continue
            hits = []
            for book, chapters in books.items():
                if book in HIDDEN_BOOKS:
                    continue
                for chap, verses in chapters.items():
                    for verse, text in verses.items():
                        t = text.lower() if isinstance(text, str) else ""
                        if not t:
                            continue
                        if q in t:
                            score = 2
                        elif all(w in t for w in words):
                            score = 1
                        else:
                            continue
                        hits.append({
                            "reference": self._cite(book, chap, verse),
                            "text": text,
                            "source": self._book_sources.get(book, corpus),
                            "book": book,
                            "_score": score,
                        })
            if hits:
                hits.sort(key=lambda x: (-x["_score"], x["reference"]))
                for h in hits:
                    del h["_score"]
                label = _LABELS.get(corpus, corpus)
                by_corpus[label] = hits

        # Simple LRU: evict oldest if over 64 entries
        if len(self._search_cache) >= 64:
            oldest = next(iter(self._search_cache))
            self._search_cache.pop(oldest, None)        # (two searches may finish at once, each in its thread)
        self._search_cache[(q, corpora)] = by_corpus
        return by_corpus

    @staticmethod
    def _stem(word: str) -> str:
        """A crude stem, so "forgiveness" also finds forgive/forgiven/forgiving."""
        for suffix in ("fulness", "iness", "ness", "ings", "ing", "edly", "ied", "ies", "ed", "es", "s", "ful", "ly"):
            if word.endswith(suffix) and len(word) - len(suffix) >= 4:
                word = word[:-len(suffix)]
                break
        return word[:-1] if word.endswith(("e", "y")) and len(word) > 3 else word

    # endings a theme word may take: care -> cares, cared, caring, careth, careful, carefully...
    _ENDINGS = r"(?:s|es|d|ed|n|en|ing|ings|th|eth|st|est|r|er|ers|ness|ful|fully|fulness|less|ly|'s)"

    @classmethod
    def word_regex(cls, word: str) -> str:
        """The word and its inflections, not every word it starts: "care" finds cared,
        caring, careth and careful, but not carry or cart; "mercy" finds mercies, merciful."""
        stem = cls._stem(word)
        forms = rf"{re.escape(stem)}[eyi]?{cls._ENDINGS}?"
        if stem != word:                                  # "car" alone isn't a form of "care"
            forms = rf"{re.escape(stem)}(?:[eyi]{cls._ENDINGS}?|{cls._ENDINGS})"
        return rf"\b{forms}\b"

    def theme_passages(self, query: str) -> list:
        """One passage per tradition (TRADITIONS order) mentioning every word
        of `query`: [(tradition label, hit)], hit = {"reference", "text", "book"}.
        Ranked by: the exact phrase; how often the theme comes up (a passage
        *about* love, not one that mentions it once); how densely; and a
        quotable length (40-600 characters)."""
        q = query.lower().strip()
        cached = self._theme_cache.get(q)
        if cached is not None:
            return cached
        # a theme is words: "$", "*" or "34" would only match symbols and verse numbers
        words = [w for w in (re.sub(r"^[^\w]+|[^\w]+$", "", w) for w in q.split()) if re.search(r"[^\W\d_]", w)]
        if not words:
            return []
        patterns = [re.compile(self.word_regex(w), re.IGNORECASE) for w in words]
        out = []
        for key, (label, corpora) in TRADITIONS.items():
            best = None
            for corpus in corpora:
                for book, chapters in self._data.get(corpus, {}).items():
                    for chap, verses in chapters.items():
                        for verse, text in verses.items():
                            if not isinstance(text, str) or not 40 <= len(text) <= 600:
                                continue
                            if not all(p.search(text) for p in patterns):
                                continue
                            hits = sum(len(p.findall(text)) for p in patterns)
                            score = (q in text.lower(), min(hits, 3), round(hits * 100 / len(text), 1))
                            if best is None or score > best[0]:
                                best = (score, {"reference": self._cite(book, chap, verse), "text": text, "book": book})
            if best:
                out.append((label, best[1]))
        if len(self._theme_cache) >= 32:
            self._theme_cache.pop(next(iter(self._theme_cache), None), None)
        self._theme_cache[q] = out
        return out

    def get_verse_range(self, book_raw: str, chap_start: int, verse_start: int,
                        chap_end: int, verse_end: int) -> dict:
        """Fetch a cross-chapter range, e.g. John 7:53–8:11."""
        corpus, canon_book = self._resolve_book(book_raw)
        if canon_book is None:
            return {"found": False, "error": f"Unknown book: **{book_raw}**", "suggestions": self._suggest_books(book_raw)}
        book_data = self._data[corpus].get(canon_book, {})
        source = self._book_sources.get(canon_book, corpus)
        texts = []
        for chap_n in range(chap_start, chap_end + 1):
            chap_data = book_data.get(str(chap_n), {})
            if not chap_data:
                continue
            max_v = max((int(k) for k in chap_data if k.isdigit()), default=0)
            v_from = verse_start if chap_n == chap_start else 1
            v_to   = verse_end   if chap_n == chap_end   else max_v
            for v in range(v_from, v_to + 1):
                val = chap_data.get(str(v))
                if val:
                    t = val if isinstance(val, str) else val.get("1", "")
                    if t:
                        texts.append(f"**[{chap_n}:{v}]** {t}")
        if not texts:
            return {"found": False, "error": f"No verses found for **{canon_book} {chap_start}:{verse_start}–{chap_end}:{verse_end}**.", "suggestions": []}
        return {"found": True, "reference": f"{canon_book} {chap_start}:{verse_start}–{chap_end}:{verse_end}",
                "text": "\n".join(texts), "source": source}

    def get_chapter_range(self, book_raw: str, chap_start: int, chap_end: int) -> dict:
        """Fetch multiple whole chapters, e.g. John 3-5."""
        corpus, canon_book = self._resolve_book(book_raw)
        if canon_book is None:
            return {"found": False, "error": f"Unknown book: **{book_raw}**", "suggestions": self._suggest_books(book_raw)}
        book_data = self._data[corpus].get(canon_book, {})
        source = self._book_sources.get(canon_book, corpus)

        all_texts = []
        for chap_n in range(chap_start, chap_end + 1):
            chap_data = book_data.get(str(chap_n))
            if not chap_data:
                continue
            sorted_vs = sorted(chap_data.keys(), key=lambda x: (int(re.sub(r'\D','',x) or 0), x))
            all_texts.append(f"**── Chapter {chap_n} ──**")
            all_texts.extend(f"**[{v}]** {chap_data[v]}" for v in sorted_vs)

        if not all_texts:
            return {"found": False, "error": f"No chapters found for **{canon_book} {chap_start}–{chap_end}**.", "suggestions": []}

        PAGE = 15
        pages = ["\n".join(all_texts[i:i+PAGE]) for i in range(0, len(all_texts), PAGE)]
        return {
            "found": True,
            "reference": f"{canon_book} {chap_start}–{chap_end}",
            "text": "\n".join(all_texts),
            "source": source,
            "pages": pages if len(pages) > 1 else None,
        }

    def _try_sefaria(self, book_raw: str, chapter: int, verse_start, verse_end) -> Optional[dict]:
        """
        Try Mishnah, Talmud, or Zohar via Sefaria.
        Returns a result dict if found, or None.
        """
        book_lc = book_raw.lower().strip()

        # ── Zohar ─────────────────────────────────────────────────────────────
        # User types: "Zohar 1:1a:3"  → book_raw="Zohar 1", chapter parsed weirdly
        # Better: detect "zohar" prefix and re-parse the full original string
        # Also handles "Zohar Bereshit" from BOOKS_TREE (book_raw has parasha)
        if book_lc in ("zohar", "the zohar", "sefer hazohar"):
            return None  # handled by _try_zohar_raw
        if book_lc.startswith("zohar "):
            # e.g. book_raw="Zohar Bereshit", chapter=5 → fetch_zohar("Bereshit", 5)
            from sefaria_lookup import fetch_zohar
            parasha = book_raw.strip()[6:].strip()  # strip "Zohar "
            segment = chapter if chapter else verse_start
            result = fetch_zohar(parasha, segment)
            return result if result and result.get("found") else None

        # ── Talmud — detect daf-style chapter ─────────────────────────────────
        # "Talmud Berakhot 2a:3" → _parse_reference gives book="Talmud Berakhot 2a", chapter=3
        # We need to detect "2a" at end of book_raw and re-route
        talmud_in_book = re.match(
            r"^(.*?)\s+(\d+[ab])$", book_raw, re.IGNORECASE
        )
        if talmud_in_book:
            tractate_raw = talmud_in_book.group(1).strip()
            daf          = talmud_in_book.group(2).lower()
            # Strip "talmud"/"gemara" prefix from tractate_raw if present
            tractate_raw = re.sub(
                r"^(?:talmud|gemara|bavli|bt)\s+", "", tractate_raw,
                flags=re.IGNORECASE
            ).strip()
            tractate = resolve_talmud_tractate(tractate_raw)
            if tractate:
                from sefaria_lookup import fetch_talmud
                # chapter here is the section number (from "2a:3" → chapter=3)
                section = verse_start if verse_start else chapter
                return fetch_talmud(tractate, daf, section if verse_start else None)

        # ── Mishnah ────────────────────────────────────────────────────────────
        index = resolve_tractate(book_lc)
        if index is None:
            return None

        if verse_start is None:
            return fetch_mishnah_chapter(index, chapter)
        else:
            end = verse_end if verse_end else verse_start
            if verse_start == end:
                return fetch_mishnah(index, chapter, verse_start)
            else:
                texts = []
                for v in range(verse_start, end + 1):
                    r = fetch_mishnah(index, chapter, v)
                    if r["found"]:
                        texts.append(f"**[{v}]** {r['text']}")
                if texts:
                    index_display = index.replace("Mishnah_", "").replace("_", " ")
                    v_label = f"{verse_start}–{end}"
                    return {
                        "found": True,
                        "reference": f"Mishnah {index_display} {chapter}:{v_label}",
                        "text": "\n".join(texts),
                        "source": r.get("source", "Sefaria"),
                    }
                return None

    def _try_hermas(self, raw_ref: str) -> Optional[dict]:
        """Traditional Shepherd of Hermas citations -> Lightfoot's continuous
        chapters, which is how the data is stored.
          Herm Sim 9        → Similitude 9, its chapter 1   (continuous 78)
          Herm Sim 9:1      → Similitude 9, chapter 1       (continuous 78)
          Herm Sim 9:1:3    → ... verse 3   (also 9.1.3, and 9:1:3-5 ranges)
        Plain "Hermas 78:3" is left to the normal parser (continuous numbering)."""
        m = _HERMAS_REF.match(raw_ref.strip())
        if not m:
            return None
        part_key = m.group("part").lower()[0]          # v / m / s
        part_name, ranges = _HERMAS_PARTS[part_key]
        n = int(m.group("n"))
        chap = int(m.group("chap") or 1)
        verse = m.group("verse")
        verse_end = m.group("verse_end")

        if not 1 <= n <= len(ranges):
            return {"found": False,
                    "error": f"The Shepherd of Hermas has {len(ranges)} {part_name}s (no {part_name} {n}).",
                    "suggestions": []}
        first, last = ranges[n - 1]
        if not 1 <= chap <= last - first + 1:
            return {"found": False,
                    "error": f"{part_name} {n} has {last - first + 1} chapter(s) (no chapter {chap}).",
                    "suggestions": []}
        continuous = first + chap - 1

        inner_ref = f"Shepherd of Hermas {continuous}"
        if verse:
            inner_ref += f":{verse}" + (f"-{verse_end}" if verse_end else "")
        result = self.get_verse(inner_ref)
        label = f"{n}.{chap}" + (f".{verse}" if verse else "") + (f"–{verse_end}" if verse_end else "")
        if result.get("found"):
            result["reference"] = f"Shepherd of Hermas, {part_name} {label} (ch. {continuous})"
        elif "has no chapter" in result.get("error", ""):
            result["error"] = (f"{part_name} {n}.{chap} (continuous ch. {continuous}) "
                               f"isn't in the local text of the Shepherd of Hermas.")
        return result

    def _try_zohar_raw(self, raw_ref: str) -> Optional[dict]:
        """
        Try to parse and fetch a Zohar reference.
        Handles: "Zohar Bereshit 5", "Zohar Introduction", bare "Zohar" for random.
        """
        import random as _random
        stripped = re.sub(r"^(?:the\s+)?zohar\s*", "", raw_ref, flags=re.IGNORECASE).strip()

        # Bare "Zohar" — pick a random parasha and segment
        if not stripped:
            from sefaria_lookup import ZOHAR_PARASHOT, fetch_zohar
            parasha, max_seg = _random.choice(ZOHAR_PARASHOT)
            segment = _random.randint(1, min(max_seg, 30))
            result = fetch_zohar(parasha, segment)
            if not result.get("found"):
                result = fetch_zohar(parasha, 1)
            return result if result.get("found") else None

        from sefaria_lookup import parse_zohar_ref, fetch_zohar
        parsed = parse_zohar_ref("zohar " + stripped)
        if parsed is None:
            return None
        parasha, segment = parsed
        return fetch_zohar(parasha, segment)

    def _try_ancient_near_east(self, raw_ref: str) -> Optional[dict]:
        """
        Intercept ANE references before generic parsing.
        Formats:
          Baal 1:5      → Episode 1 (Baal and Yamm), section 5
          Baal 2        → Episode 2 (The Palace of Baal), random section
          Muallaqat 1:5 → Ode I (Imru' al-Qais), stanza 5
          Muallaqat 1   → Ode I, random stanza
          Also: "Baal and Yamm 5", "Tarafa 10", etc. via ALIASES
        """
        _BAAL_BOOKS = {
            "1": "Baal and Yamm",
            "2": "The Palace of Baal",
            "3": "Baal and Mot",
        }
        _MUA_BOOKS = {
            "1": "Muallaqat: Imru' al-Qais",
            "2": "Muallaqat: Tarafa ibn al-'Abd",
            "3": "Muallaqat: Zuhayr ibn Abi Sulma",
            "4": "Muallaqat: Labid ibn Rabi'ah",
            "5": "Muallaqat: Antara ibn Shaddad",
            "6": "Muallaqat: Amr ibn Kulthum",
            "7": "Muallaqat: Al-Harith ibn Hilliza",
        }
        import re as _re, random as _rand

        # Match "Baal N" or "Baal N:M"
        m = _re.match(r"^baal\s+(\d)(?::(\d+))?$", raw_ref.strip(), _re.IGNORECASE)
        if m:
            book_name = _BAAL_BOOKS.get(m.group(1))
            if book_name:
                section = m.group(2)
                return self._ane_fetch("ancient_near_east", book_name, section)

        # Match "Muallaqat N" or "Muallaqat N:M"
        m = _re.match(r"^(?:mu\'allaqat|muallaqat|muallaqa)\s+(\d)(?::(\d+))?$",
                      raw_ref.strip(), _re.IGNORECASE)
        if m:
            book_name = _MUA_BOOKS.get(m.group(1))
            if book_name:
                section = m.group(2)
                return self._ane_fetch("ancient_near_east", book_name, section)

        # Match "Gilgamesh N" or "Gilgamesh N:M" (tablet:section)
        _gil_match = _re.match(r"^gilgamesh[^\d]*(\d{1,2})(?::(\d+))?$",
                               raw_ref.strip(), _re.IGNORECASE)
        if _gil_match:
            gil_book = "Gilgamesh Tablet " + _gil_match.group(1)
            return self._ane_fetch("ancient_near_east", gil_book, _gil_match.group(2))

        # Single-book texts — keyword lookup, optional section number
        _SINGLE_BOOKS = [
            ("aten",             "The Great Hymn to the Aten"),
            ("hymn to the aten", "The Great Hymn to the Aten"),
            ("book of the dead", "Book of the Dead"),
            ("pert em hru",      "Book of the Dead"),
            ("leiden hymns",     "The Leiden Hymns"),
            ("hymns to amun",    "The Leiden Hymns"),
            ("amenemope",        "The Instruction of Amenemope"),
            ("two ways",         "The Book of Two Ways"),
            ("book of two ways", "The Book of Two Ways"),
            ("coffin texts",     "The Book of Two Ways"),
            ("ahikar",           "The Story of Ahikar"),
            ("ahiqar",           "The Story of Ahikar"),
        ]
        ref_lc = raw_ref.strip().lower()
        for keyword, book_name in _SINGLE_BOOKS:
            if ref_lc == keyword:
                return self._ane_fetch("ancient_near_east", book_name, None)
            if ref_lc.startswith(keyword + " "):
                rest = ref_lc[len(keyword):].strip()
                if rest.isdigit():
                    return self._ane_fetch("ancient_near_east", book_name, rest)

        return None

    def _ane_fetch(self, corpus: str, book_name: str, section: str | None) -> Optional[dict]:
        """Fetch a section from an ANE book by book name and optional section number.
        If section is None, return the entire book paginated (like !verse Iliad 1)."""
        import random as _rand
        book_data = self._data.get(corpus, {}).get(book_name)
        if book_data is None:
            return {"found": False,
                    "error": f"**{book_name}** not found. Is `data/ancient_near_east/` populated?",
                    "suggestions": []}
        source = self._book_sources.get(book_name, corpus)

        # Sections are stored in the standard schema as {"1": text}.
        def _section_text(value) -> str:
            return value if isinstance(value, str) else value.get("1", "")

        if section is None:
            # Return entire book, paginated like poem_lookup does
            items = sorted(((k, _section_text(v)) for k, v in book_data.items()),
                           key=lambda x: int(x[0]) if x[0].isdigit() else 0)
            PAGE = 3  # ANE sections are long — 3 per page
            pages, chunk = [], []
            for _, text in items:
                chunk.append(text)
                if len(chunk) >= PAGE:
                    pages.append("\n\n---\n\n".join(chunk))
                    chunk = []
            if chunk:
                pages.append("\n\n---\n\n".join(chunk))
            full_text = "\n\n---\n\n".join(v for _, v in items)
            return {
                "found": True,
                "reference": book_name,
                "text": pages[0] if pages else full_text,
                "source": source,
                "book": book_name,
                "chapter": "1",
                "verse": "1",
                "pages": pages if len(pages) > 1 else None,
            }

        if section not in book_data:
            max_sec = max((int(k) for k in book_data if k.isdigit()), default=1)
            return {"found": False,
                    "error": f"**{book_name}** has no section {section}. (Max: {max_sec})",
                    "suggestions": []}
        text = _section_text(book_data[section])
        return {
            "found": True,
            "reference": f"{book_name} {section}",
            "text": text,
            "source": source,
            "book": book_name,
            "chapter": section,
            "verse": section,
        }

    def _try_yerushalmi(self, book_raw: str, chapter: int, halakhah) -> Optional[dict]:
        """Jerusalem Talmud via Sefaria. Cite: !verse Jerusalem Talmud Berakhot 1:1"""
        # Strip prefix
        import re as _re
        stripped = _re.sub(
            r"^(?:jerusalem\s+talmud|yerushalmi|talmud\s+yerushalmi|jt)\s+",
            "", book_raw.lower().strip()
        )
        tractate_key = stripped.strip()
        sefaria_name = YERUSHALMI_TRACTATES.get(tractate_key)
        if sefaria_name is None:
            return None
        ref = f"{sefaria_name}.{chapter}"
        if halakhah:
            ref += f".{halakhah}"
        result = fetch_sefaria_generic(ref)
        if result and result.get("found"):
            display = sefaria_name.replace("Jerusalem_Talmud_", "").replace("_", " ")
            v_label = f"{chapter}:{halakhah}" if halakhah else str(chapter)
            result["reference"] = f"Jerusalem Talmud {display} {v_label}"
            result["source"] = "trans. Guggenheimer"
        return result

    def _try_tosefta(self, book_raw: str, chapter: int, verse_start) -> Optional[dict]:
        """Tosefta via Sefaria. Cite: !verse Tosefta Berakhot 1:1"""
        import re as _re
        stripped = _re.sub(r"^tosefta\s+", "", book_raw.lower().strip())
        # Map to Sefaria name — same tractate names as Mishnah
        index = resolve_tractate(stripped)
        if index is None:
            return None
        sefaria_name = "Tosefta_" + index.replace("Mishnah_", "")
        ref = f"{sefaria_title(sefaria_name)}.{chapter}"
        if verse_start:
            ref += f".{verse_start}"
        result = fetch_sefaria_generic(ref)
        if result and result.get("found"):
            display = sefaria_name.replace("Tosefta_", "").replace("_", " ")
            v_label = f"{chapter}:{verse_start}" if verse_start else str(chapter)
            result["reference"] = f"Tosefta {display} {v_label}"
            result["source"] = "Sefaria"
        return result

    def _try_targum(self, raw_ref: str) -> Optional[dict]:
        """Targumim via Sefaria. Cite: !verse Targum Onkelos Genesis 1:1"""
        import re as _re
        raw_lc = raw_ref.lower().strip()
        # Identify which targum
        targum_sefaria = None
        remainder = raw_lc
        for key in sorted(TARGUM_NAMES, key=len, reverse=True):
            if raw_lc.startswith(key):
                targum_sefaria = TARGUM_NAMES[key]
                remainder = raw_lc[len(key):].strip()
                break
        if targum_sefaria is None:
            return None
        if not remainder:
            return None
        # remainder should be "Genesis 1:1" etc.
        parsed = self._parse_reference(remainder)
        if parsed is None:
            return None
        book_raw, chapter, verse_start, verse_end = parsed
        _, canon_book = self._resolve_book(book_raw)
        if canon_book is None:
            return None
        # Map canon book to Sefaria targum ref format. Onkelos's real Sefaria
        # title is "Onkelos Genesis" (verified directly against the API,
        # confirmed against "Targum_Onkelos,_Genesis" 404ing) -- other targum
        # variants use different conventions (e.g. "Targum Jonathan on Isaiah")
        # not handled here, since only Onkelos is exposed via !books.
        book_url = canon_book.replace(" ", "_")
        if targum_sefaria == "Onkelos":
            ref = f"Onkelos_{book_url}.{chapter}"
            tname = "Targum Onkelos"
        elif targum_sefaria == "Targum_Neofiti":
            # (Sefaria's Neofiti is one chapter of 8 verses, Genesis 1:1-8: every other reference fetched that)
            if canon_book != "Genesis" or chapter != 1 or (verse_start and int(verse_start) > 8):
                return {"found": False, "error": "Sefaria has only Genesis 1:1-8 of Targum Neofiti in English."}
            ref, tname = "Targum_Neofiti.1", "Targum Neofiti"
        elif targum_sefaria in ("Targum_Pseudo_Jonathan", "Targum_Jonathan"):
            # (Sefaria's titles, checked against its API 2026-11-07: Pseudo-Jonathan on the Torah and Jonathan on
            # the Prophets are both "Targum Jonathan on Genesis/Isaiah"; the Writings' are "Aramaic Targum to Psalms")
            writings = canon_book in ("Psalms", "Proverbs", "Job")
            ref = f"Aramaic_Targum_to_{book_url}.{chapter}" if writings else f"Targum_Jonathan_on_{book_url}.{chapter}"
            tname = ("Targum" if writings else "Targum Pseudo-Jonathan" if canon_book in
                     ("Genesis", "Exodus", "Leviticus", "Numbers", "Deuteronomy") else "Targum Jonathan")
        else:
            ref = f"{targum_sefaria},{book_url}.{chapter}"
            tname = targum_sefaria.replace("_", " ")
        if verse_start:
            ref += f".{verse_start}"
        result = fetch_sefaria_generic(ref)
        if result and result.get("found"):
            v_label = f"{chapter}:{verse_start}" if verse_start else str(chapter)
            result["reference"] = f"{tname} {canon_book} {v_label}"
            result["source"] = "Sefaria"
        return result

    def _try_midrash(self, book_raw: str, chapter: int, verse_start) -> Optional[dict]:
        """Midrash Rabbah and other Midrashim via Sefaria. Cite: !verse Bereshit Rabbah 1:1"""
        key = book_raw.lower().strip()
        sefaria_name = MIDRASH_NAMES.get(key)
        if sefaria_name is None:
            return None
        ref = f"{sefaria_name}.{chapter}"
        if verse_start:
            ref += f".{verse_start}"
        result = fetch_sefaria_generic(ref)
        if result and result.get("found"):
            display = sefaria_name.replace("_", " ").replace("d\'", "d'")
            v_label = f"{chapter}:{verse_start}" if verse_start else str(chapter)
            result["reference"] = f"{display} {v_label}"
            result["source"] = "Sefaria"
        return result

    def _try_kabbalah(self, book_raw: str, chapter: int, verse_start) -> Optional[dict]:
        """Kabbalistic texts via Sefaria beyond Zohar.
        Cite: !verse Sefer Yetzirah 1:1
        Tanya: !verse Tanya 1:5  (part 1, chapter 5)
               !verse Tanya 2:1  (part 2 = Shaar HaYichud, chapter 1)
        """
        key = book_raw.lower().strip()
        sefaria_name = KABBALAH_NAMES.get(key)
        if sefaria_name is None:
            return None

        # Tanya: chapter = part number, verse_start = chapter within that part
        if key == "tanya":
            part_num = chapter if chapter else 1
            chapter_in_part = verse_start if verse_start else 1
            part_info = TANYA_PARTS.get(part_num)
            if part_info is None:
                # Out of range — default to Part I
                part_info = TANYA_PARTS[1]
                part_num = 1
            tref, max_chaps = part_info
            ref = f"{tref}.{chapter_in_part}"
            result = fetch_sefaria_generic(ref)
            if result and result.get("found"):
                part_names = {
                    1: "Likkutei Amarim",
                    2: "Shaar HaYichud VehaEmunah",
                    3: "Iggeret HaTeshuvah",
                    4: "Iggeret HaKodesh",
                    5: "Kuntres Acharon",
                }
                pname = part_names.get(part_num, f"Part {part_num}")
                result["reference"] = f"Tanya, {pname} ch. {chapter_in_part}"
                result["source"] = "Sefaria"
            return result

        # All other Kabbalah texts
        ref = f"{sefaria_name}.{chapter}"
        if verse_start:
            ref += f".{verse_start}"
        result = fetch_sefaria_generic(ref)
        if result and result.get("found"):
            display = sefaria_name.replace("_", " ")
            v_label = f"{chapter}:{verse_start}" if verse_start else str(chapter)
            result["reference"] = f"{display} {v_label}"
            result["source"] = "Sefaria"
        return result

    def _try_mishneh_torah(self, raw_ref: str) -> Optional[dict]:
        """Mishneh Torah via Sefaria. Cite: !verse Mishneh Torah, Repentance 1:1"""
        import re as _re
        # Format: "Mishneh Torah, Section Name chapter:halacha"
        # Require one of the prefix aliases to actually be present -- re.sub
        # with no match just returns the string unchanged, which previously
        # let ANY unrelated "Name N" or "Name N:M" reference (e.g. "Guide for
        # the Perplexed 1:1") fall through to the generic parse below,
        # construct a bogus Mishneh-Torah tref, 404 against Sefaria, and
        # short-circuit the dispatch chain before it ever reached the
        # reference's real handler.
        prefix_re = _re.compile(
            r"^(?:mishneh torah|yad hachazakah|rambam|maimonides)\b[,\s]*",
            _re.IGNORECASE,
        )
        m_prefix = prefix_re.match(raw_ref.strip())
        if not m_prefix:
            return None
        stripped = raw_ref.strip()[m_prefix.end():].strip().lstrip(",").strip()
        if not stripped:
            return None
        # Parse "Section Name chapter:halacha" or "Section Name chapter"
        m = _re.match(r"^(.+?)\s+(\d+)(?::(\d+))?$", stripped)
        if not m:
            return None
        section = m.group(1).strip()
        chapter = m.group(2)
        halacha = m.group(3)
        # Build Sefaria tref
        section_tref = section.replace(" ", "_").replace(",", "")
        tref = f"Mishneh_Torah,_{section_tref}.{chapter}"
        if halacha:
            tref += f".{halacha}"
        result = fetch_sefaria_generic(tref)
        if result and result.get("found"):
            v_label = f"{chapter}:{halacha}" if halacha else chapter
            result["reference"] = f"Mishneh Torah, {section} {v_label}"
            result["source"] = "trans. Touger"
        return result

    def _try_guide(self, raw_ref: str) -> Optional[dict]:
        """Guide for the Perplexed via Sefaria. Cite: !verse Guide for the Perplexed 1:1"""
        import re as _re
        stripped = _re.sub(
            r"^(?:guide for the perplexed|guide of the perplexed|moreh nevukhim|moreh nebukim)\s*",
            "", raw_ref.strip(), flags=_re.IGNORECASE
        ).strip()
        if not stripped:
            return None
        m = _re.match(r"^(\d+)(?::(\d+))?$", stripped)
        if not m:
            return None
        part = m.group(1)
        chapter = m.group(2)
        # Sefaria's real title is "Guide for the Perplexed, Part N" -- verified
        # directly against the API ("Guide_for_the_Perplexed,_1" 400s;
        # "Guide_for_the_Perplexed,_Part_1" is correct).
        tref = f"Guide_for_the_Perplexed,_Part_{part}"
        if chapter:
            tref += f".{chapter}"
        result = fetch_sefaria_generic(tref)
        if result and result.get("found"):
            label = f"Part {part}" + (f", Ch. {chapter}" if chapter else "")
            result["reference"] = f"Guide for the Perplexed {label}"
            result["source"] = "Sefaria"
        return result

    def _try_hadith(self, raw_ref: str) -> Optional[dict]:
        """Try to resolve the full raw reference as a hadith."""
        return get_hadith(raw_ref)

    def _try_stephanus(self, raw_ref: str) -> Optional[dict]:
        """
        Try to resolve a Plato Stephanus reference.
        Formats accepted:
          "Apology 17a"         → Apology, section 17a
          "Republic 514a"       → Republic, section 514a (book-qualified key tried)
          "Republic 7.514a"     → Republic, section 7.514a
          "Republic 7.514"      → Republic, chapter 7, section 514 (any subsection)
        Returns None if this doesn't look like a Plato ref.
        """
        # Pattern: <words> <optional_book_num.><stephanus_page><optional_letter>
        # [- <end page><end letter>], e.g. "Apology 17a", "Republic 7.514a",
        # "Republic 514", "Republic 361e-362a", "Republic 514a-c", "Republic 514-515"
        m = re.match(
            r"^(.+?)\s+(?:(\d+)\.)?(\d+)([a-e]?)(?:\s*[-–]\s*(\d+)?([a-e])?)?$",
            raw_ref.strip(),
            re.IGNORECASE,
        )
        if not m:
            return None

        book_raw = m.group(1).strip()
        book_num = m.group(2)   # e.g. "7" for Republic 7.514a
        page     = m.group(3)   # e.g. "514"
        section  = m.group(4).lower()  # e.g. "a"
        end_page, end_section = m.group(5), (m.group(6) or "").lower()
        is_range = bool(end_page or end_section)

        # Resolve book name
        corpus, canon_book = self._resolve_book(book_raw)
        if canon_book is None:
            return None

        # Only applies to Plato dialogues
        plato_books = set(ALIASES[k] for k in ALIASES if k in (
            "euthyphro","apology","crito","phaedo","cratylus","theaetetus",
            "sophist","statesman","parmenides","philebus","symposium","phaedrus",
            "alcibiades i","alcibiades ii","hipparchus","rival lovers","theages",
            "charmides","laches","lysis","euthydemus","protagoras","gorgias",
            "meno","greater hippias","lesser hippias","ion","menexenus","cleitophon",
            "republic","timaeus","critias","minos","laws","epinomis","letters",
            "axiochus","on justice","on virtue","demodocus","sisyphus","eryxias",
            "definitions",
        ))
        if canon_book not in plato_books:
            return None

        chap_data = self._data.get(corpus, {}).get(canon_book, {})
        if not chap_data:
            return None

        # Build candidate keys to try, in priority order
        candidates = []
        if book_num and section:
            candidates.append(f"{book_num}.{page}{section}")
        if book_num:
            for s in "abcde":
                candidates.append(f"{book_num}.{page}{s}")
        if section:
            candidates.append(f"{page}{section}")
        for s in "abcde":
            candidates.append(f"{page}{s}")
        candidates.append(page)

        def section_text(val):
            # verse dict wrapper {"1": text} or bare string
            return val.get("1", next(iter(val.values()), "")) if isinstance(val, dict) else val

        source = self._corpus_sources.get(corpus, {}).get(canon_book, "Plato")
        start = next((k for k in candidates if k in chap_data), None)
        if is_range and start is not None:
            return self._stephanus_range(canon_book, chap_data, start, end_page or page, end_section,
                                         section_text, source)

        for key in candidates:
            if key in chap_data:
                text = section_text(chap_data[key])
                return {
                    "found": True,
                    "reference": f"{canon_book} {key}",
                    "text": text,
                    "source": source,
                    "book": canon_book,
                    "chapter": key,
                    "verse": 1,
                }

        # Section not found — report closest available
        available = sorted(chap_data.keys())[:5]
        return {
            "found": False,
            "error": f"**{canon_book} {book_num+'.' if book_num else ''}{page}{section}** not found. Available sections start at: {', '.join(available)}",
            "suggestions": [],
        }

    # ── stepping through a book: ◀ Previous · Next ▶ · 📖 Whole chapter ──────────

    def _units(self, corpus: str, book: str) -> list:
        """Every (chapter, verse) of a book, in reading order."""
        def order(keys):
            keys = list(keys)
            return sorted(keys, key=int) if all(k.isdigit() for k in keys) else keys
        chapters = self._data[corpus][book]
        return [(c, v) for c in order(chapters) if isinstance(chapters[c], dict) for v in order(chapters[c])]

    @staticmethod
    def _unit_ref(book: str, chapters: dict, c: str, v: str) -> str:
        """The reference that opens just this unit: "Timaeus 67b" for a one-passage chapter, else "John 3:16"."""
        return f"{book} {c}" if list(chapters[c]) == ["1"] else f"{book} {c}:{v}"

    def neighbours(self, reference: str) -> dict:
        """{"prev", "next", "chapter"}: the references that open the passage before and after the one a
        result's `reference` shows, and its whole chapter; each None where there's nothing to show. A whole
        chapter steps a chapter at a time. {} for anything this library doesn't hold itself (a translation
        read online, the Talmud...), which can't be stepped through here."""
        m = re.fullmatch(r"(?P<book>.+) (?P<c>[\w.]+?)(?::(?P<v1>\w+)(?:[–-](?P<v2>\w+))?)?(?:[–-](?P<c2>[\w.]+))?",
                         reference.strip())
        if not m:
            return {}
        corpus, book = self._resolve_exact(m["book"])
        if not book or book != m["book"] or m["c"] not in self._data[corpus].get(book, {}):
            return {}
        chapters = self._data[corpus][book]
        units = self._units(corpus, book)
        c = m["c"]
        whole = not m["v1"] and len(chapters[c]) > 1
        if whole:                                            # a chapter: step by chapters
            names = list(dict.fromkeys(u[0] for u in units))
            i = names.index(c)
            j = names.index(m["c2"]) if m["c2"] in names else i
            return {"prev": f"{book} {names[i - 1]}" if i > 0 else None,
                    "next": f"{book} {names[j + 1]}" if j + 1 < len(names) else None, "chapter": None}
        def unit(ch, v):
            """(ch, v), or for a text stored in chunks of lines (Enuma Elish 1:1-8 is the chunk at line 1),
            the chunk that holds line v."""
            if (ch, v) in units or not v.isdigit() or not all(k.isdigit() for k in chapters[ch]):
                return (ch, v)
            held = [k for k in chapters[ch] if int(k) <= int(v)]
            return (ch, max(held, key=int)) if held else (ch, v)

        first = unit(c, m["v1"] or next(iter(chapters[c])))
        last_c = m["c2"] if m["c2"] in chapters and not m["v1"] else c
        last = unit(last_c, m["v2"] or m["v1"] or list(chapters[last_c])[-1])
        if first not in units or last not in units:
            return {}
        i, j = units.index(first), units.index(last)
        return {"prev": self._unit_ref(book, chapters, *units[i - 1]) if i > 0 else None,
                "next": self._unit_ref(book, chapters, *units[j + 1]) if j + 1 < len(units) else None,
                "chapter": f"{book} {c}" if len(chapters[c]) > 1 else None}

    _STEPHANUS_PAGE_CHARS = 3500     # a range longer than this is split into pages

    @staticmethod
    def _stephanus_range(book: str, chap_data: dict, start: str, end_page: str, end_section: str,
                         section_text, source: str) -> dict:
        """Sections start..end in Stephanus order. The end is a section
        ("362a"), or a whole page ("515": through its last section)."""
        keys = list(chap_data)
        if end_section:
            end = f"{end_page}{end_section}" if f"{end_page}{end_section}" in chap_data else None
        else:
            on_page = [k for k in keys if re.fullmatch(rf"(?:\d+\.)?{end_page}[a-e]?", k)]
            end = on_page[-1] if on_page else None
        if end is None:
            return {"found": False, "suggestions": [],
                    "error": f"**{book} {end_page}{end_section}** not found (the range's end)."}
        i, j = keys.index(start), keys.index(end)
        if j < i:
            return {"found": False, "suggestions": [],
                    "error": f"**{book} {start}–{end}**: the range ends before it starts."}
        parts = [f"**[{k}]** {section_text(chap_data[k])}" for k in keys[i:j + 1]]
        pages, current = [], ""
        for part in parts:
            if current and len(current) + len(part) > ScriptureLookup._STEPHANUS_PAGE_CHARS:
                pages.append(current)
                current = ""
            current = f"{current}\n{part}" if current else part
        pages.append(current)
        return {
            "found": True,
            "reference": f"{book} {start}–{end}" if start != end else f"{book} {start}",
            "text": "\n".join(parts),
            "source": source,
            "book": book,
            "chapter": start,
            "verse": 1,
            "pages": pages if len(pages) > 1 else None,
        }

    # ── Parsing ────────────────────────────────────────────────────────────────

    def _parse_reference(self, ref: str):
        """
        Split a reference string into (book, chapter, verse_start, verse_end).
        Handles:
          - 'John 3:16'
          - 'John 3:16-21'
          - 'John 7:53-8:11'  → 6-tuple sentinel (..., 'cross_chapter')
          - 'Rig Veda 10.121:9'
          - 'Rig Veda 10.121.9'
        """
        ref = esther_additions(ref.strip())

        # ── Multi-chapter range: "Book C1-C2" (e.g. "John 3-5") ─────────────
        m_chap_range = re.match(
            r"^(.*)\s+(\d+)\s*[-–—]\s*(\d+)$", ref, re.UNICODE)
        if m_chap_range:
            book = m_chap_range.group(1).strip()
            c1, c2 = int(m_chap_range.group(2)), int(m_chap_range.group(3))
            # Only treat as chapter range if it looks like a plausible range (not a verse range)
            if book and c1 < c2 and c2 - c1 <= 20:
                return (book, c1, None, c2, None, "chap_range")

        # ── Cross-chapter range: "Book C1:V1-C2:V2" ──────────────────────────
        m_cross = re.match(
            r"^(.*)\s+(\d+):(\d+)\s*[-–—]\s*(\d+):(\d+)$", ref, re.UNICODE)
        if m_cross:
            book = m_cross.group(1).strip()
            if book and m_cross.group(2) == m_cross.group(4):    # "6:18–6:47", as !bcp writes it: 6:18-47
                return (book, int(m_cross.group(2)), int(m_cross.group(3)), int(m_cross.group(5)))
            if book:
                return (book, int(m_cross.group(2)), int(m_cross.group(3)),
                        int(m_cross.group(4)), int(m_cross.group(5)), "cross_chapter")

        # ── Dotted chapter with explicit colon: "Book N.N.N:V" ───────────────
        m_dot_colon = re.match(
            r"^(.*)\s+(\d+(?:\.\d+)+):(\d+)(?:\s*[-–—]\s*(\d+))?$",
            ref, re.UNICODE)
        if m_dot_colon:
            book = m_dot_colon.group(1).strip()
            if book:
                return (book, m_dot_colon.group(2),
                        int(m_dot_colon.group(3)),
                        int(m_dot_colon.group(4)) if m_dot_colon.group(4) else None)

        # ── Dotted chapter without colon: "Book N.N.N" ───────────────────────
        m_dot_bare = re.match(r"^(.*)\s+(\d+(?:\.\d+)+)$", ref, re.UNICODE)
        if m_dot_bare:
            book = m_dot_bare.group(1).strip()
            dotted = m_dot_bare.group(2)
            if book and '.' in dotted:
                last_dot = dotted.rfind('.')
                return book, dotted[:last_dot], int(dotted[last_dot+1:]), None

        # Lazy book group: a greedy one swallows "John 3:16 -" as the book
        # name when whitespace follows the range dash ("John 3:16 - 18").
        m = re.match(
            r"^(.*?)\s+(\d+)(?::(\d+)(?:\s*[-–—]\s*(\d+))?)?$", ref, re.UNICODE)
        if not m:
            return None

        book = m.group(1).strip()
        chapter = int(m.group(2))
        verse_start = int(m.group(3)) if m.group(3) else None
        verse_end   = int(m.group(4)) if m.group(4) else None

        if not book:
            return None

        if book.lower() in ("psalm", "psalms") and 151 <= chapter <= 155:
            book = f"Psalm {chapter}"

        return book, chapter, verse_start, verse_end

    def _resolve_book(self, raw: str) -> tuple[Optional[str], Optional[str]]:
        """Return (corpus, canonical_book_name) or (None, None): the book by name or alias, else
        the closest name (so "1 Jhon" is 1 John -- see _guessed for when that's too far a guess)."""
        exact = self._resolve_exact(raw)
        return exact if exact[1] else self._resolve_fuzzy(raw)

    def _resolve_exact(self, raw: str) -> tuple[Optional[str], Optional[str]]:
        """(corpus, book) for a book's own name or one of its aliases; (None, None) otherwise."""
        key = raw.lower().strip()
        # Roman-numbered books ("I Kings", "II Corinthians", Sefaria's style); the Douay
        # "3 Kings" and "4 Kings" are the King James 1 and 2 Kings
        roman = re.match(r"^(iv|iii|ii|i)\s+(\S.*)$", key)
        if roman:                                       # (only for a book we know: not "I Ching")
            numbered = f"{['i', 'ii', 'iii', 'iv'].index(roman.group(1)) + 1} {roman.group(2)}"
            numbered = {"3 kings": "1 kings", "4 kings": "2 kings"}.get(numbered, numbered)
            if numbered in ALIASES or numbered in self._book_index:
                key = raw = numbered
        key = {"3 kings": "1 kings", "4 kings": "2 kings"}.get(key, key)
        # "First Samuel", "2nd Timothy"; "the Gospel of John", "the Gospel according to St Luke"
        key = re.sub(r"^(?:first|1st)\s+", "1 ", key)
        key = re.sub(r"^(?:second|2nd)\s+", "2 ", key)
        key = re.sub(r"^(?:third|3rd)\s+", "3 ", key)
        key = re.sub(r"^(?:the\s+)?gospel\s+(?:of|according\s+to)\s+(?:st\.?\s+|saint\s+)?(matthew|mark|luke|john)$",
                     r"\1", key)
        # 1. Direct alias lookup
        if key in ALIASES:
            canon = ALIASES[key]
            entry = self._book_index.get(canon.lower())
            if entry:
                return entry
        # 2. Direct name lookup (case-insensitive)
        entry = self._book_index.get(key)
        if entry:
            return entry
        # 3. With or without a leading "The" ("Great Catechism" is The Great Catechism)
        other = key[4:] if key.startswith("the ") else "the " + key
        entry = self._book_index.get(other) or (self._book_index.get(ALIASES[other].lower()) if other in ALIASES else None)
        if entry:
            return entry
        return None, None

    def _resolve_fuzzy(self, raw: str) -> tuple[Optional[str], Optional[str]]:
        """The book whose name is closest to `raw`, if any is close enough."""
        key = raw.lower().strip()
        # a tractate or midrash by its own name goes to Sefaria, never to the nearest book ("Arachin" was
        # read as the Trachiniae, "Meilah" as Micah, "Sifra" as Sirach)
        bare = re.sub(r"^(?:mishnah|mishna|m\.|talmud|bavli|tosefta)\s+", "", key)
        if any(bare in t for t in (MISHNAH_TRACTATES, TALMUD_TRACTATES, MIDRASH_NAMES, YERUSHALMI_TRACTATES)):
            return None, None
        # 3. Fuzzy match on alias values + book index keys
        candidates = list(ALIASES.values()) + [v[1] for v in self._book_index.values()]
        number = re.match(r"^(\d)\s", key)
        if number:                                      # a misspelt "1 Jhon" may become 1 John, never 3 John
            candidates = [c for c in candidates if c.startswith(number.group(1))]
        matches = get_close_matches(raw, candidates, n=1, cutoff=0.7)
        if matches:
            canon = matches[0]
            entry = self._book_index.get(canon.lower())
            if entry:
                return entry
        return None, None

    def _suggest_books(self, raw: str) -> list[str]:
        local_candidates = [v[1] for v in self._book_index.values() if v[1] not in HIDDEN_BOOKS]
        mishnah_candidates = [
            v.replace("Mishnah_", "").replace("_", " ")
            for v in MISHNAH_TRACTATES.values()
        ]
        talmud_candidates = list(TALMUD_TRACTATES.values())
        hadith_candidates = list(COLLECTION_DISPLAY.values())
        all_candidates = list(dict.fromkeys(local_candidates + mishnah_candidates + talmud_candidates
                                            + hadith_candidates))
        # titles with the very words asked for come first ("Cato" -> "Marcus Cato", not "Crito" and "Categories")
        named = whole_word_matches(raw, all_candidates)[:3]
        return named + [c for c in get_close_matches(raw, all_candidates, n=3, cutoff=0.4) if c not in named][:3 - len(named)]


def whole_word_matches(query: str, names) -> list:
    """The names containing every word of the query as a whole word ("cato" -> "Marcus Cato", "Cato the Younger";
    never "Plato"), shortest first. A spelling-alike guess is only for when nothing does."""
    words = re.findall(r"\w+", query.lower())
    if not words:
        return []
    pattern = re.compile("".join(rf"(?=.*\b{re.escape(w)}\b)" for w in words))
    return sorted((n for n in names if pattern.match(n.lower())), key=lambda n: (len(n), n))


# ── Douay-Rheims Bible ─────────────────────────────────────────────────────────

# Maps KJV canonical book names → DR book names where they differ
_KJV_TO_DR: dict[str, str] = {
    "Joshua":           "Josue",
    "1 Samuel":         "1 Kings",
    "2 Samuel":         "2 Kings",
    "1 Kings":          "3 Kings",
    "2 Kings":          "4 Kings",
    "1 Chronicles":     "1 Paralipomenon",
    "2 Chronicles":     "2 Paralipomenon",
    "Ezra":             "1 Esdras",
    "Nehemiah":         "2 Esdras",
    "Tobit":            "Tobias",
    "Wisdom of Solomon": "Wisdom",
    "Sirach":           "Ecclesiasticus",
    "Song of Solomon":  "Canticles",
    "Song of Songs":    "Canticles",
    "Isaiah":           "Isaias",
    "Jeremiah":         "Jeremias",
    "Ezekiel":          "Ezechiel",
    "Hosea":            "Osee",
    "Obadiah":          "Abdias",
    "Jonah":            "Jonas",
    "Micah":            "Micheas",
    "Habakkuk":         "Habacuc",
    "Zephaniah":        "Sophonias",
    "Haggai":           "Aggeus",
    "Zechariah":        "Zacharias",
    "Malachi":          "Malachias",
    "1 Maccabees":      "1 Machabees",
    "2 Maccabees":      "2 Machabees",
    "Revelation":       "Apocalypse",
}

# DR-specific names users might type directly (e.g. "Josue 1:1 DRB")
_DR_USER_ALIASES: dict[str, str] = {
    "josue": "Josue",
    "1 paralipomenon": "1 Paralipomenon",
    "2 paralipomenon": "2 Paralipomenon",
    "paralipomenon": "1 Paralipomenon",
    "1 esdras": "1 Esdras",
    "2 esdras": "2 Esdras",
    "tobias": "Tobias",
    "canticles": "Canticles",
    "canticle of canticles": "Canticles",
    "isaias": "Isaias",
    "jeremias": "Jeremias",
    "ezechiel": "Ezechiel",
    "osee": "Osee",
    "abdias": "Abdias",
    "jonas": "Jonas",
    "micheas": "Micheas",
    "habacuc": "Habacuc",
    "sophonias": "Sophonias",
    "aggeus": "Aggeus",
    "zacharias": "Zacharias",
    "malachias": "Malachias",
    "1 machabees": "1 Machabees",
    "2 machabees": "2 Machabees",
    "apocalypse": "Apocalypse",
    "3 kings": "3 Kings",
    "4 kings": "4 Kings",
}

# DRB translation suffixes users can append to a reference
DRB_SUFFIXES = {"drb", "drv", "dr", "douay", "douay-rheims", "douay rheims"}

# Knox translation suffix — routes to local knox.json corpus
KNOX_SUFFIXES = {"knox", "knox bible", "rk", "ronald knox"}

_drb_data: Optional[dict] = None

# ── Bible section book lists (used by !verse Bible shortcuts) ─────────────────

BIBLE_OT = [
    "Genesis","Exodus","Leviticus","Numbers","Deuteronomy","Joshua",
    "Judges","Ruth","1 Samuel","2 Samuel","1 Kings","2 Kings",
    "1 Chronicles","2 Chronicles","Ezra","Nehemiah","Esther","Job",
    "Psalms","Proverbs","Ecclesiastes","Song of Solomon","Isaiah",
    "Jeremiah","Lamentations","Ezekiel","Daniel","Hosea","Joel",
    "Amos","Obadiah","Jonah","Micah","Nahum","Habakkuk","Zephaniah",
    "Haggai","Zechariah","Malachi",
]
BIBLE_NT = [
    "Matthew","Mark","Luke","John","Acts","Romans",
    "1 Corinthians","2 Corinthians","Galatians","Ephesians",
    "Philippians","Colossians","1 Thessalonians","2 Thessalonians",
    "1 Timothy","2 Timothy","Titus","Philemon","Hebrews","James",
    "1 Peter","2 Peter","1 John","2 John","3 John","Jude","Revelation",
]
BIBLE_APOCRYPHA = [
    "1 Esdras","2 Esdras","Tobit","Judith","Additions to Esther",
    "Wisdom of Solomon","Sirach","Baruch","Epistle of Jeremiah",
    "Song of the Three Children","Susanna","Bel and the Dragon",
    "Prayer of Manasseh","1 Maccabees","2 Maccabees",
]
# Books of one chapter, whose verses get_verse names without it ("Jude 3", "Susanna 36")
SINGLE_CHAPTER_BOOKS = {"Obadiah", "Philemon", "2 John", "3 John", "Jude", "Susanna", "Bel and the Dragon",
                        "Prayer of Manasseh", "Song of the Three Children"}


def _load_drb() -> Optional[dict]:
    global _drb_data
    if _drb_data is None:
        path = Path(__file__).parent / "data" / "drb.json"
        if path.exists():
            _drb_data = json.loads(path.read_text(encoding="utf-8"))
    return _drb_data


def get_verse_drb(reference: str) -> dict:
    """
    Look up a verse in the Douay-Rheims Bible.
    Reference should already have the DRB suffix stripped.
    Accepts KJV book names and DR-specific names.
    Returns same dict format as ScriptureLookup.get_verse().
    """
    data = _load_drb()
    if data is None:
        return {"found": False, "error": "Douay-Rheims data not found (drb.json missing).", "suggestions": []}
    reference = vulgate_esther(reference)

    # Parse reference
    m = re.match(
        r"^((?:\d\s*)?[A-Za-z][A-Za-z\s&'\-]+?)\s+(\d+):(\d+)(?:\s*[-–]\s*(\d+))?$",
        reference.strip(), re.IGNORECASE
    )
    if not m:
        return {"found": False, "error": f"Could not parse reference: **{reference}**\nTry: `John 3:16 DRB`", "suggestions": []}

    book_raw = m.group(1).strip()
    chapter  = m.group(2)
    verse_s  = int(m.group(3))
    verse_e  = int(m.group(4)) if m.group(4) else verse_s

    # Resolve book name: check DR aliases first, then KJV→DR map, then direct match
    key = book_raw.lower()
    dr_book = _DR_USER_ALIASES.get(key)
    if dr_book is None:
        # Try KJV canonical name (title-cased)
        for kjv_name, drb_name in _KJV_TO_DR.items():
            if key == kjv_name.lower():
                dr_book = drb_name
                break
    if dr_book is None:
        # Try direct match against DR book names (e.g. "John", "Genesis")
        for drb_name in data.keys():
            if key == drb_name.lower():
                dr_book = drb_name
                break
    if dr_book is None:
        # The usual abbreviations and singulars ("Ps", "Psalm", "Hos", "Sir"), via the KJV book names
        canon = ALIASES.get(key)
        if canon:
            dr_book = (_KJV_TO_DR.get(canon)
                       or {"Sirach": "Ecclesiasticus", "Wisdom of Solomon": "Wisdom"}.get(canon)
                       or (canon if canon in data else None))

    if dr_book is None:
        # Special case: KJV 1/2 Esdras are NOT in DR
        if key in ("1 esdras", "2 esdras") and "1 Esdras" not in data:
            return {"found": False,
                    "error": f"**1-2 Esdras** in the KJV Apocrypha are not present in the Douay-Rheims. "
                             f"DR uses **1 Esdras** = Ezra and **2 Esdras** = Nehemiah.",
                    "suggestions": ["1 Esdras DRB", "2 Esdras DRB"]}
        return {"found": False,
                "error": f"Book **{book_raw}** not found in the Douay-Rheims Bible.",
                "suggestions": []}

    chap_data = data.get(dr_book, {}).get(str(chapter))
    if chap_data is None:
        max_ch = max((int(k) for k in data[dr_book].keys()), default=0)
        return {"found": False,
                "error": f"**{dr_book}** has no chapter {chapter}. (Max: {max_ch})",
                "suggestions": []}

    # Collect verses
    texts = []
    for v in range(verse_s, verse_e + 1):
        t = chap_data.get(str(v))
        if t:
            # Strip italics markers (* used for supplied words in DR)
            t = t.replace("*", "")
            texts.append(t.strip())

    if not texts:
        max_v = max((int(k) for k in chap_data.keys()), default=0)
        return {"found": False,
                "error": f"**{dr_book} {chapter}** has no verse {verse_s}. (Max: {max_v})",
                "suggestions": []}

    ref_label = f"{dr_book} {chapter}:{verse_s}" + (f"–{verse_e}" if verse_e != verse_s else "")
    text = " ".join(texts)

    return {
        "found":     True,
        "reference": ref_label,
        "text":      text,
        "source":    "Douay-Rheims Bible (Challoner revision)",
        "book":      dr_book,
        "chapter":   int(chapter),
        "verse":     verse_s,
    }


# ── Knox Bible lookup ─────────────────────────────────────────────────────────
# Loaded on demand like DRB, not part of the main corpus.
# knox.json lives in data/kjv/ alongside kjv_canon.json.
# Build it by running: python build_knox.py

_knox_data: Optional[dict] = None

def _load_knox() -> Optional[dict]:
    """Load knox.json from data/kjv/. Returns book→chapter→verse dict or None."""
    global _knox_data
    if _knox_data is None:
        path = Path(__file__).parent / "data" / "kjv" / "knox.json"
        if path.exists():
            payload = json.loads(path.read_text(encoding="utf-8"))
            _knox_data = payload.get("books", {})
    return _knox_data


def get_verse_knox(reference: str) -> dict:
    """
    Look up a verse in the Knox Bible (local knox.json corpus).
    Reference should have the Knox suffix already stripped.
    Accepts standard KJV book names as well as Knox/Vulgate names
    (Josue, Tobias, Canticle, Machabees, Apocalypse, etc.).
    """
    reference = vulgate_esther(reference)
    data = _load_knox()
    if data is None:
        return {
            "found": False,
            "error": "Knox Bible data not found. Run `python build_knox.py` to build it.",
            "suggestions": [],
        }

    # Parse reference
    m = re.match(
        r"^((?:\d\s*)?[A-Za-z][A-Za-z\s&'\-]+?)\s+(\d+)(?::(\d+)(?:\s*[-–]\s*(\d+))?)?$",
        reference.strip(), re.IGNORECASE,
    )
    if not m:
        return {
            "found": False,
            "error": f"Could not parse: **{reference}**\nTry: `Tobit 1:1 Knox`",
            "suggestions": [],
        }

    book_raw = m.group(1).strip()
    chapter  = m.group(2)
    verse_s  = int(m.group(3)) if m.group(3) else None
    verse_e  = int(m.group(4)) if m.group(4) else verse_s

    # Resolve book name — Knox normalises Vulgate names to KJV names in build_knox.py,
    # but users may still type Knox/DRB-style names.
    _KNOX_NAME_MAP: dict[str, str] = {
        # Vulgate → KJV canonical (as stored in knox.json)
        "josue": "Joshua",
        "paralipomenon": "1 Chronicles",
        "1 paralipomenon": "1 Chronicles",
        "2 paralipomenon": "2 Chronicles",
        "tobias": "Tobit",
        "canticle": "Song of Solomon",
        "canticle of canticles": "Song of Solomon",
        "canticles": "Song of Solomon",
        "ecclesiasticus": "Sirach",
        "isaias": "Isaiah",
        "jeremias": "Jeremiah",
        "ezechiel": "Ezekiel",
        "osee": "Hosea",
        "abdias": "Obadiah",
        "jonas": "Jonah",
        "micheas": "Micah",
        "habacuc": "Habakkuk",
        "sophonias": "Zephaniah",
        "aggeus": "Haggai",
        "zacharias": "Zechariah",
        "malachias": "Malachi",
        "1 machabees": "1 Maccabees",
        "2 machabees": "2 Maccabees",
        "machabees": "1 Maccabees",
        "apocalypse": "Revelation",
        "3 kings": "1 Kings",
        "4 kings": "2 Kings",
        "1 kings": "1 Samuel",
        "2 kings": "2 Samuel",
        "1 esdras": "Ezra",
        "2 esdras": "Nehemiah",
        "wisdom": "Wisdom of Solomon",
    }

    key = book_raw.lower()
    canon_book = _KNOX_NAME_MAP.get(key)

    if canon_book is None:
        # Try direct match (case-insensitive) against loaded books
        for bname in data:
            if bname.lower() == key:
                canon_book = bname
                break

    if canon_book is None or canon_book not in data:
        # Fuzzy fallback
        from difflib import get_close_matches
        matches = get_close_matches(book_raw, list(data.keys()), n=1, cutoff=0.6)
        if matches:
            canon_book = matches[0]
        else:
            return {
                "found": False,
                "error": f"**{book_raw}** not found in the Knox Bible.",
                "suggestions": list(data.keys())[:5],
            }

    book_data = data[canon_book]
    chap_data = book_data.get(str(chapter))
    if chap_data is None:
        max_ch = max((int(k) for k in book_data), default=0)
        return {
            "found": False,
            "error": f"**{canon_book}** has no chapter {chapter}. (Max: {max_ch})",
            "suggestions": [],
        }

    # Whole chapter
    if verse_s is None:
        sorted_vs = sorted(chap_data.keys(), key=lambda x: int(x))
        texts = [f"**[{v}]** {chap_data[v]}" for v in sorted_vs]
        PAGE = 15
        pages = ["\n".join(texts[i:i+PAGE]) for i in range(0, len(texts), PAGE)]
        return {
            "found": True,
            "reference": f"{canon_book} {chapter} (Knox)",
            "text": "\n".join(texts),
            "source": "trans. Ronald Knox (1945–49)",
            "pages": pages if len(pages) > 1 else None,
        }

    # Specific verse(s)
    texts = []
    for v in range(verse_s, verse_e + 1):
        t = chap_data.get(str(v))
        if t:
            texts.append(f"**[{v}]** {t}" if verse_e != verse_s else t)

    if not texts:
        max_v = max((int(k) for k in chap_data), default=0)
        return {
            "found": False,
            "error": f"**{canon_book} {chapter}** has no verse {verse_s}. (Max: {max_v})",
            "suggestions": [],
        }

    v_label = str(verse_s) if verse_s == verse_e else f"{verse_s}–{verse_e}"
    return {
        "found": True,
        "reference": f"{canon_book} {chapter}:{v_label} (Knox)",
        "text": "\n".join(texts),
        "source": "trans. Ronald Knox (1945–49)",
        "book": canon_book,
        "chapter": int(chapter),
        "verse": verse_s,
    }
