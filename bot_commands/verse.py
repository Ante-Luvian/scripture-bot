"""
!verse / !search, plus !discover. (!study, the verse and then !catena, was retired on 2026-11-08.)
"""
import asyncio
import contextvars
import discord
import re
from scripture_lookup import (BIBLE_APOCRYPHA, BIBLE_NT, BIBLE_OT, DRB_SUFFIXES, KNOX_SUFFIXES, SINGLE_CHAPTER_BOOKS,
                              TRADITIONS,
                              get_verse_drb, get_verse_knox, tradition)
from translation_lookup import (TRANSLATION_SUFFIXES, WITHDRAWN, get_parallel, get_random_verse, get_translation,
                                greek_psalm_refs, search_translation)
from bot_commands.card import (
    cmd_card,
    cmd_interlinear,
)
from bot_commands.church import (
    cmd_catena,
)
from bot_commands.dore import ArtButton, art_buttons
from bot_commands.illustrations import PictureButton
from bot_commands import zoroastrian
from bot_commands.tafsir import CommentaryButton, commentary_buttons
from bot_commands import bible_commentary
from bot_commands.reference import (
    cmd_notes,
    cmd_xref,
)
from core import (
    ANE_BOOKS,
    _build_bolls_search_embed,
    _check_search_cooldown,
    _clear_preferred_translation,
    _get_preferred_translation,
    _build_embed,
    _send_result,
    bot,
    passage_pages,
    log,
    lookup,
)

# ── Prefix command  !verse ─────────────────────────────────────────────────────

async def _send_translation_parallel(ctx_or_interaction, result: dict):
    """Send a parallel translation embed (`!verse John 3:16 kjv web`).

    This used to be the first of two functions named _send_parallel; the
    later !parallel one (different signature) silently replaced it, so this
    path raised TypeError."""
    if not result.get("found"):
        embed = discord.Embed(title="Error", description=result.get("error", "Unknown error"),
                              color=discord.Color.red())
        if hasattr(ctx_or_interaction, "followup"):
            await ctx_or_interaction.followup.send(embed=embed)
        else:
            await ctx_or_interaction.send(embed=embed)
        return

    ref = result["reference"]
    if _GREEK_LABEL.get():
        ref = f"{_GREEK_LABEL.get()} · {ref}"
    embed = discord.Embed(title=f"📖 {ref}", color=discord.Color.dark_gold())
    for slug, display_name, text in result["parallel"]:
        if len(text) > 1024:
            text = text[:1021] + "…"
        embed.add_field(name=f"**{slug}**", value=text, inline=False)
    embed.set_footer(text=" · ".join(display_name for _, display_name, _ in result["parallel"]))

    if hasattr(ctx_or_interaction, "followup"):
        await ctx_or_interaction.followup.send(embed=embed)
    else:
        await ctx_or_interaction.send(embed=embed)


# ── Study buttons under !verse results ─────────────────────────────────────────
# !verse is used far more than the study commands, so each Bible verse it
# shows offers them one click away.

_BIBLE_BOOKS = set(BIBLE_OT + BIBLE_NT)
_APOCRYPHA = set(BIBLE_APOCRYPHA)
_STUDY_REF = re.compile(r"^(?P<book>.+?) (?P<ch>\d+):(?P<v1>\d+)(?:[–-](?P<v2>\d+))?(?: \([^)]*\))?$")
_ONE_CHAPTER_REF = re.compile(r"^(?P<book>" + "|".join(map(re.escape, sorted(SINGLE_CHAPTER_BOOKS)))
                              + r") (?P<v1>\d+)(?:[–-](?P<v2>\d+))?(?: \([^)]*\))?$")


class _ButtonContext:
    """Just enough of commands.Context to run a prefix command from a button
    press (what the study commands use: author, channel, send, typing).
    bot.get_context() can't be used here -- it only accepts slash-command
    interactions and raises "interaction does not have command data" for a
    button click. Replies are posted in the channel, as if typed."""

    def __init__(self, interaction: discord.Interaction):
        self.author = interaction.user
        self.channel = interaction.channel
        self.guild = interaction.guild

    async def send(self, *args, **kwargs):
        return await self.channel.send(*args, **kwargs)

    def typing(self):
        return self.channel.typing()


_STUDY_ACTIONS = {   # custom_id code -> (label, emoji, command)
    "notes": ("Notes", "📝", cmd_notes),
    "xref": ("Cross-refs", "🔗", cmd_xref),
    "inter": ("Interlinear", "🔤", cmd_interlinear),
    "catena": ("Catena", "📜", cmd_catena),       # what the Church Fathers said about it
    "card": ("Card", "🖼️", cmd_card),
}


class StudyButton(discord.ui.DynamicItem[discord.ui.Button],
                  template=r"study:(?P<action>notes|xref|inter|card|catena):(?P<ref>.+)"):
    """A study button whose custom_id carries everything it needs
    ("study:notes:John 3:16"), so it keeps working after the bot restarts --
    every update restarts it, which used to kill the buttons on every earlier
    message. Registered once at import (bot.add_dynamic_items) and only ever
    sent in views with timeout=None: when a view times out, discord.py
    unregisters the dynamic-item patterns it contains, bot-wide."""

    def __init__(self, action: str, ref: str, disabled: bool = False):
        label, emoji, _ = _STUDY_ACTIONS[action]
        super().__init__(discord.ui.Button(label=label, emoji=emoji, style=discord.ButtonStyle.secondary,
                                           row=1, custom_id=f"study:{action}:{ref}", disabled=disabled))
        self.action, self.ref = action, ref

    @classmethod
    async def from_custom_id(cls, interaction, item, match):
        return cls(match["action"], match["ref"])

    async def callback(self, interaction: discord.Interaction):
        # One use each: re-send the message's buttons with this one disabled.
        # Rebuilt from the message (not from memory), so it works after a
        # restart; the edit is also the interaction's response.
        await interaction.response.edit_message(view=_study_view_from_message(interaction.message, self.custom_id))
        command = _STUDY_ACTIONS[self.action][2]
        await command(_ButtonContext(interaction), reference=self.ref)


bot.add_dynamic_items(StudyButton)


def _study_view_from_message(message, pressed_custom_id: str) -> discord.ui.View:
    """The message's study buttons, recreated, with the pressed one disabled."""
    view = discord.ui.View(timeout=None)
    for row in message.components:
        for component in getattr(row, "children", []):
            m = StudyButton.__discord_ui_compiled_template__.fullmatch(getattr(component, "custom_id", None) or "")
            if m:
                done = component.disabled or component.custom_id == pressed_custom_id
                view.add_item(StudyButton(m["action"], m["ref"], disabled=done))
            d = ArtButton.__discord_ui_compiled_template__.fullmatch(getattr(component, "custom_id", None) or "")
            if d:                                       # (the Doré and Blake buttons stay: they can be pressed again)
                view.add_item(ArtButton(d["artist"], d["keys"].split(",")))
            pics = PictureButton.__discord_ui_compiled_template__.fullmatch(getattr(component, "custom_id", None) or "")
            if pics:                                    # (and the other illustrators')
                view.add_item(PictureButton(pics["keys"].split(","), row=2))
            p = PassageButton.__discord_ui_compiled_template__.fullmatch(getattr(component, "custom_id", None) or "")
            if p:                                       # (and ◀ Previous · Next ▶ · 📖 Whole chapter)
                view.add_item(PassageButton(p["kind"], p["ref"]))
            t = CommentaryButton.__discord_ui_compiled_template__.fullmatch(getattr(component, "custom_id", None) or "")
            if t:                                       # (and the Qur'an's 📖 Commentary)
                view.add_item(CommentaryButton(t["ref"]))
            bc = bible_commentary.Button.__discord_ui_compiled_template__.fullmatch(
                getattr(component, "custom_id", None) or "")
            if bc:                                      # (and the Bible's)
                view.add_item(bible_commentary.Button(bc["ref"]))
    return view


# ── ◀ Previous · Next ▶ · 📖 Whole chapter, under a passage from any text held here ──

class PassageButton(discord.ui.DynamicItem[discord.ui.Button], template=r"pnav:(?P<kind>[pncx]):(?P<ref>.{1,93})"):
    """Steps to the passage before or after, or opens the whole chapter (lookup.neighbours), or (x) opens
    the passage around a line an oracle drew (!shakespeare). The message becomes the new passage, so reading
    on doesn't fill the channel; a whole chapter longer than a page comes as its own message, with ◀ ▶
    through its pages."""
    LOOK = {"p": ("Previous", "◀"), "n": ("Next", "▶"), "c": ("Whole chapter", "📖"), "x": ("In context", "📜")}

    def __init__(self, kind: str, ref: str):
        label, emoji = self.LOOK[kind]
        super().__init__(discord.ui.Button(label=label, emoji=emoji, style=discord.ButtonStyle.secondary, row=2,
                                           custom_id=f"pnav:{kind}:{ref}"))
        self.kind, self.ref = kind, ref

    @classmethod
    async def from_custom_id(cls, interaction, item, match):
        return cls(match["kind"], match["ref"])

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.defer()
        result = await asyncio.to_thread(lookup.get_verse, self.ref)
        buttons = _study_buttons(result) + art_buttons(result) + commentary_buttons(result) + passage_buttons(result)
        if result.get("found") and not result.get("pages") and len(passage_pages(result["text"])) == 1:
            view = discord.ui.View(timeout=None)
            for b in buttons:
                view.add_item(b)
            await interaction.edit_original_response(embed=_build_embed(result), view=view)
        else:
            await _send_result(interaction, result, extra_buttons=buttons)


bot.add_dynamic_items(PassageButton)


def passage_buttons(result: dict) -> list:
    """◀ Previous / Next ▶ / 📖 Whole chapter for a passage of a text held here; [] for anything else."""
    if not result.get("found"):
        return []
    near = lookup.neighbours(result.get("reference", ""))
    return [PassageButton(kind, near[key]) for kind, key in (("p", "prev"), ("n", "next"), ("c", "chapter"))
            if near.get(key) and len(near[key]) <= 93]


def _study_buttons(result: dict) -> list:
    """Notes / Cross-refs / Interlinear / Card / Catena buttons for a Bible verse or
    short range ("John 3:16", "John 3:16–18 (ESV)"); [] for anything else --
    whole chapters, other corpora, errors."""
    found = result.get("reference", "") if result.get("found") else ""
    m = _STUDY_REF.match(found) or _ONE_CHAPTER_REF.match(found)
    if not m or m["book"] not in _BIBLE_BOOKS | _APOCRYPHA:
        return []
    ch = m["ch"] if "ch" in m.groupdict() else "1"     # ("Jude 3": a book of one chapter)
    ref = f"{m['book']} {ch}:{m['v1']}" + (f"-{m['v2']}" if m["v2"] else "")
    span = int(m["v2"] or m["v1"]) - int(m["v1"]) + 1
    if m["book"] in _APOCRYPHA:     # the NET notes, the cross-references and Strong's tagging cover only the 66 books
        actions = ["card"]
    else:
        actions = (["notes"] if span <= 5 else []) + ["xref", "inter", "card"]
    # 📖 the Fathers on its first verse, from the library (it replaced 📜 Catena, which read catenabible.com)
    return [StudyButton(action, ref) for action in actions] + bible_commentary.button_for(m["book"], int(ch),
                                                                                           int(m["v1"]))


def _guild_id(ctx):
    return ctx.guild.id if getattr(ctx, "guild", None) else None


async def _send_with_study(ctx, result: dict):
    buttons = (_study_buttons(result) + art_buttons(result)    # 🖼️ Doré · 🎨 Blake, wherever the passage has one
               + zoroastrian.term_buttons(result)               # 🔤 the Avesta's untranslated words
               + commentary_buttons(result)                     # 📖 the Qur'an commentaries
               + passage_buttons(result))
    label = _GREEK_LABEL.get()
    if label and result.get("found"):              # ("Greek Psalm 22 · Psalms 23"; the buttons keep the English)
        result = {**result, "reference": f"{label} · {result['reference']}"}
    await _send_result(ctx, result, extra_buttons=buttons)


# ── `!verse Psalm 22 orthodox`: a psalm numbered as the Greek and Orthodox psalters number it ──
GREEK_WORDS = {"orthodox", "orth"}
_GREEK_LABEL: contextvars.ContextVar[str] = contextvars.ContextVar("greek_psalm_label", default="")
_PSALM_REF = re.compile(r"(?i)^(?:ps|psa|pss|psalm|psalms)\.?\s+(\d+)(?::(\d+)(?:\s*[-–]\s*(\d+))?)?$")


def greek_numbered(ref: str) -> "list[tuple[str, str]] | None":
    """For a reference with `orthodox` in it: [(the reference to look up, the heading's Greek number)], the
    psalm renumbered as English Bibles number it (two references for Greek 9 and 113, two English psalms
    each). None when the word isn't there. Not a psalm, or the Douay-Rheims or Knox (Greek-numbered
    already): the reference without the word, unchanged."""
    toks = ref.split()
    if len(toks) < 2 or not any(t.lower() in GREEK_WORDS for t in toks[1:]):
        return None
    toks = [toks[0]] + [t for t in toks[1:] if t.lower() not in GREEK_WORDS]
    tail = []
    while len(toks) > 1 and toks[-1].lower() in (*TRANSLATION_SUFFIXES, *DRB_SUFFIXES, *KNOX_SUFFIXES):
        tail.insert(0, toks.pop())
    m = _PSALM_REF.match(" ".join(toks))
    if not m or any(t.lower() in (*DRB_SUFFIXES, *KNOX_SUFFIXES) for t in tail):
        return [(" ".join(toks + tail), "")]
    greek, v1, v2 = int(m[1]), int(m[2]) if m[2] else None, int(m[3]) if m[3] else None
    label = f"Greek Psalm {greek}" + (f":{v1}" if v1 else "") + (f"-{v2}" if v1 and v2 else "")
    refs = greek_psalm_refs(greek, v1, v2) or [" ".join(toks)]
    return [(" ".join([r] + tail), label) for r in refs]


@bot.command(name="verse", aliases=["v", "scripture"])
async def verse_prefix(ctx, *, reference: str = ""):
    greek = greek_numbered(reference.strip())
    if greek is None:
        await _verse(ctx, reference.strip())
        return
    for ref, label in greek:
        token = _GREEK_LABEL.set(label)
        try:
            await _verse(ctx, ref)
        finally:
            _GREEK_LABEL.reset(token)


async def _verse(ctx, ref: str):

    # No reference — fully random verse
    if not ref:
        result = lookup.random_verse()
        log.info(f"RNG  random_verse          → {result.get('reference', '?')} (user: {ctx.author})")
        await _send_with_study(ctx, result)
        return

    # ── Bible shortcuts ───────────────────────────────────────────────────────
    ref_lc = ref.lower()
    if ref_lc.startswith("bible"):
        sub = ref_lc[5:].strip()
        if sub in ("ot", "old testament", "old"):
            result = lookup.random_verse_from_books(BIBLE_OT)
            log.info(f"RNG  random OT             → {result.get('reference', '?')} (user: {ctx.author})")
            await _send_with_study(ctx, result)
        elif sub in ("nt", "new testament", "new"):
            result = lookup.random_verse_from_books(BIBLE_NT)
            log.info(f"RNG  random NT             → {result.get('reference', '?')} (user: {ctx.author})")
            await _send_with_study(ctx, result)
        elif sub in ("apocrypha", "apoc", "deuterocanon", "deuterocanonical"):
            result = lookup.random_verse_from_books(BIBLE_APOCRYPHA)
            log.info(f"RNG  random Apocrypha      → {result.get('reference', '?')} (user: {ctx.author})")
            await _send_with_study(ctx, result)
        elif sub in ("otnt", "ot nt", "nt ot"):
            # Return one from OT and one from NT
            r1 = lookup.random_verse_from_books(BIBLE_OT)
            r2 = lookup.random_verse_from_books(BIBLE_NT)
            await _send_with_study(ctx, r1)
            await _send_with_study(ctx, r2)
        else:
            # Just "Bible" — random from OT + NT + the Apocrypha
            result = lookup.random_verse_from_books(BIBLE_OT + BIBLE_NT + BIBLE_APOCRYPHA)
            await _send_with_study(ctx, result)
        return

    # ── Ancient Near East shortcut ────────────────────────────────────────────
    if ref_lc in ("ancient_near_east", "ancient near east", "ane"):
        result = lookup.random_verse_from_books(ANE_BOOKS)
        log.info(f"RNG  random ANE             → {result.get('reference', '?')} (user: {ctx.author})")
        await _send_with_study(ctx, result)
        return

    # ── Suffix detection ──────────────────────────────────────────────────────
    parts = ref.rsplit(None, 1)
    suffix = parts[1].lower() if len(parts) == 2 else ""

    if suffix in KNOX_SUFFIXES:
        result = (await asyncio.to_thread(get_verse_knox, parts[0].strip()))
        await _send_with_study(ctx, result)
        return

    if suffix in DRB_SUFFIXES:
        result = (await asyncio.to_thread(get_verse_drb, parts[0].strip()))
        await _send_with_study(ctx, result)
        return

    if suffix in TRANSLATION_SUFFIXES:
        # Check for parallel: multiple translation suffixes at end
        tokens = ref.split()
        trans_list = []
        i = len(tokens) - 1
        while i >= 0 and tokens[i].lower() in TRANSLATION_SUFFIXES:
            trans_list.insert(0, tokens[i])
            i -= 1
        if len(trans_list) >= 2:
            base_ref = " ".join(tokens[:i + 1])
            async with ctx.typing():
                result = (await asyncio.to_thread(get_parallel, base_ref, trans_list))
            await _send_translation_parallel(ctx, result)
            return
        # Bare translation slug → random verse in that translation
        if not parts[0].strip():
            async with ctx.typing():
                result = (await asyncio.to_thread(get_random_verse, suffix))
            await _send_with_study(ctx, result)
            return
        # Single translation lookup (the KJV is held here: bolls.life's copy put Sirach's prologue into 1:1)
        async with ctx.typing():
            result = (await asyncio.to_thread(lookup.get_verse, parts[0].strip()) if suffix == "kjv" else
                      await asyncio.to_thread(get_translation, parts[0].strip(), parts[1]))
        await _send_with_study(ctx, result)
        return

    # ── Normal local lookup ───────────────────────────────────────────────────
    # If the user set a default translation with !prefer and gave no explicit
    # suffix, try that translation first; fall through to local KJV/other-corpus
    # lookup if it doesn't have this reference (e.g. Enoch, Mishnah, Quran --
    # anything outside the Protestant canon bolls.life translations cover).
    preferred = _get_preferred_translation(ctx.author.id)
    if preferred and preferred.lower() in WITHDRAWN:
        _clear_preferred_translation(ctx.author.id)
        await ctx.send(WITHDRAWN[preferred.lower()] + "\nYou had it as your default (`!prefer`), so I've "
                       "set you back to the KJV; `!prefer ESV` (or another) picks a new one.")
        preferred = None
    if preferred and preferred.lower() != "kjv":     # (a KJV preference is the local lookup below)
        async with ctx.typing():
            pref_result = (await asyncio.to_thread(get_translation, ref, preferred))
        if pref_result.get("found"):
            await _send_with_study(ctx, pref_result)
            return

    result = (await asyncio.to_thread(lookup.get_verse, ref))
    if result["found"]:
        await _send_with_study(ctx, result)
        return

    # If it failed to parse (no chapter:verse) try it as a book name for random verse
    if "Could not parse" in result.get("error", ""):
        result = (await asyncio.to_thread(lookup.random_verse_from_book, ref))
        if result.get("found"):
            log.info(f"RNG  random_verse_from_book({ref}) → {result.get('reference', '?')} (user: {ctx.author})")

    await _send_with_study(ctx, result)


@bot.command(name="search", aliases=["find"])
async def search_prefix(ctx, *, query: str = ""):
    if not query:
        await ctx.send("Usage: `!search <phrase>` or `!search <phrase> ESV` to search a specific translation.")
        return
    if not _check_search_cooldown(ctx.author.id):
        await ctx.send("⏳ Search is rate-limited — please wait a moment.", delete_after=8)
        return

    # Translation suffix → bolls.life search
    tokens = query.split()
    if len(tokens) >= 2 and tokens[-1].lower() in TRANSLATION_SUFFIXES:
        phrase = " ".join(tokens[:-1])
        trans  = tokens[-1]
        async with ctx.typing():
            data = (await asyncio.to_thread(search_translation, phrase, trans, page=1))
        if not data.get("found") or not data.get("results"):
            await ctx.send(f"No results for **{phrase}** in **{trans.upper()}**.")
            return
        embed, view = _build_bolls_search_embed(phrase, trans, data)
        view.message = await ctx.send(embed=embed, view=view)
        return

    # "in:buddhist" (anywhere in the query) limits the search to one tradition
    corpora, where = None, ""
    m = re.search(r"(?:^|\s)in:(\S+)", query, flags=re.IGNORECASE)
    if m:
        key = tradition(m.group(1))
        if key not in TRADITIONS:
            await ctx.send(f"I don't know the tradition **{discord.utils.escape_markdown(m.group(1))}**. Try one of: "
                           + ", ".join(f"`in:{k}`" for k in TRADITIONS))
            return
        label, corpora = TRADITIONS[key]
        where = f" in {label}"
        query = (query[:m.start()] + " " + query[m.end():]).strip()
        if not query:
            await ctx.send("What should I search for? For example: `!search emptiness in:buddhist`")
            return

    # Local corpus search — show overview first
    async with ctx.typing():
        by_corpus = (await asyncio.to_thread(lookup.search_by_corpus, query, corpora))

    if not by_corpus:
        await ctx.send(f"No results found for **{discord.utils.escape_markdown(query)}**{where}.")
        return

    total_hits = sum(len(hits) for hits in by_corpus.values())
    await _send_search_overview(ctx, query, by_corpus, total_hits)


THEME_SNIPPET = 300


def theme_embeds(query: str, passages: list) -> list:
    """One field per tradition: the reference and the passage, theme words in bold; over as many embeds (a message
    each) as Discord's limits need (25 fields, 6,000 characters): a word every tradition has ("suffering", "faith")
    filled 26 fields."""
    words = [w for w in (re.sub(r"^[^\w]+|[^\w]+$", "", w) for w in query.lower().split())
             if re.search(r"[^\W\d_]", w)]
    bold = re.compile("|".join(lookup.word_regex(w) for w in words) or r"(?!x)x", re.IGNORECASE)
    title = f"🌐 {query.strip().capitalize()} — across the traditions"
    embed = discord.Embed(title=title, color=discord.Color.dark_gold())
    embeds = [embed]
    for label, hit in passages:
        text = re.sub(r"\s+", " ", hit["text"].replace("*", "")).strip()
        if len(text) > THEME_SNIPPET:
            # a window that shows the theme word, not just the passage's opening
            first = bold.search(text)
            start = max(0, first.start() - 100) if first and first.start() > THEME_SNIPPET - 60 else 0
            window = text[start:start + THEME_SNIPPET - 2]
            if start:
                window = "…" + window.split(" ", 1)[-1]
            text = (window.rsplit(" ", 1)[0] + "…") if start + THEME_SNIPPET - 2 < len(text) else window
        name, value = f"{label} — {hit['reference']}"[:256], bold.sub(r"**\g<0>**", text)[:1024]
        if len(embed.fields) >= 25 or len(embed) + len(name) + len(value) > 5600:
            embed = discord.Embed(title=f"{title} (continued)"[:256], color=discord.Color.dark_gold())
            embeds.append(embed)
        embed.add_field(name=name, value=value, inline=False)
    embeds[-1].set_footer(text=f"!verse <reference> to read more · !search {query.strip()} in:<tradition> for every passage"[:2048])
    return embeds


@bot.command(name="theme", aliases=["topicacross"])
async def cmd_theme(ctx, *, query: str = ""):
    """One passage on a theme from each tradition, side by side.
    Usage: !theme forgiveness  |  !theme love  |  !theme the soul"""
    query = query.strip()
    if not query:
        await ctx.send("Which theme? For example: `!theme forgiveness`, `!theme love`, `!theme death`.")
        return
    if not _check_search_cooldown(ctx.author.id):
        await ctx.send("⏳ Searching is rate-limited — please wait a moment.", delete_after=8)
        return
    import asyncio
    async with ctx.typing():
        passages = await asyncio.to_thread(lookup.theme_passages, query)
    if not passages:
        await ctx.send(f"I couldn't find **{discord.utils.escape_markdown(query)}** in any tradition. "
                       f"A theme is a word or two, like `!theme mercy`.")
        return
    for embed in theme_embeds(query, passages):
        await ctx.send(embed=embed)


async def _send_search_overview(ctx, query: str, by_corpus: dict, total_hits: int):
    """
    Send the corpus overview embed with a button per corpus.
    Each button shows that corpus's results paginated.
    """
    embed = discord.Embed(
        title=f'🔍 "{query}" — {total_hits:,} result{"s" if total_hits != 1 else ""}',
        color=discord.Color.gold()
    )
    # One line per corpus: emoji label + count
    lines = []
    corpus_order = sorted(by_corpus.items(), key=lambda x: -len(x[1]))
    for label, hits in corpus_order:
        lines.append(f"{label} — **{len(hits):,}**")
    embed.description = "\n".join(lines)
    embed.set_footer(text="Click a corpus button to browse results · !search <phrase> ESV to search a translation")

    class SearchOverviewView(discord.ui.View):
        def __init__(self):
            super().__init__(timeout=120)
            # Add one button per corpus (max 5 rows × 5 buttons = 25, but we cap at 20)
            for i, (label, hits) in enumerate(corpus_order[:20]):
                # Strip emoji prefix for button label, keep short
                short = label.split(" ", 1)[-1][:40]  # drop the emoji
                btn = discord.ui.Button(
                    label=f"{short} ({len(hits)})",
                    style=discord.ButtonStyle.primary,
                    row=i // 4,
                )
                btn.callback = self._make_callback(label, hits)
                self.add_item(btn)

        def _make_callback(self, label: str, hits: list):
            async def callback(interaction: discord.Interaction):
                e, v = _build_corpus_results_embed(query, label, hits, offset=0)
                v.message = await interaction.response.send_message(embed=e, view=v)
            return callback

        async def on_timeout(self):
            try:
                await self.message.edit(view=None)
            except Exception:
                pass

    view = SearchOverviewView()
    view.message = await ctx.send(embed=embed, view=view)


def _build_corpus_results_embed(query: str, corpus_label: str, hits: list,
                                 offset: int = 0, page_size: int = 5):
    """Paginated results embed for a single corpus."""
    PAGE = page_size
    total = len(hits)
    page_num    = offset // PAGE + 1
    total_pages = max(1, (total + PAGE - 1) // PAGE)
    page_hits   = hits[offset:offset + PAGE]

    embed = discord.Embed(
        title=f'🔍 "{query}" in {corpus_label}',
        color=discord.Color.gold()
    )
    embed.set_footer(text=f"Page {page_num}/{total_pages} · {total} result{'s' if total != 1 else ''}")

    q_lower = query.lower()
    for r in page_hits:
        snippet = r["text"]
        idx = snippet.lower().find(q_lower)
        if idx != -1:
            snippet = (snippet[:idx] + "**" + snippet[idx:idx+len(query)]
                       + "**" + snippet[idx+len(query):])
        if len(snippet) > 300:
            start = max(0, idx - 80) if idx != -1 else 0
            snippet = ("…" if start else "") + snippet[start:start+300] + "…"
        embed.add_field(name=r["reference"], value=snippet, inline=False)

    class CorpusResultsView(discord.ui.View):
        def __init__(self):
            super().__init__(timeout=180)
            self._offset = offset
            if page_num > 1:
                b = discord.ui.Button(label="◀ Prev", style=discord.ButtonStyle.secondary)
                async def prev(interaction: discord.Interaction):
                    new_off = max(0, self._offset - PAGE)
                    e, v = _build_corpus_results_embed(query, corpus_label, hits, new_off, PAGE)
                    v.message = self.message
                    await interaction.response.edit_message(embed=e, view=v)
                b.callback = prev
                self.add_item(b)

            self.add_item(discord.ui.Button(
                label=f"{page_num}/{total_pages}",
                style=discord.ButtonStyle.secondary,
                disabled=True
            ))

            if page_num < total_pages:
                b = discord.ui.Button(label="Next ▶", style=discord.ButtonStyle.secondary)
                async def nxt(interaction: discord.Interaction):
                    new_off = self._offset + PAGE
                    e, v = _build_corpus_results_embed(query, corpus_label, hits, new_off, PAGE)
                    v.message = self.message
                    await interaction.response.edit_message(embed=e, view=v)
                b.callback = nxt
                self.add_item(b)

        async def on_timeout(self):
            try:
                await self.message.edit(view=None)
            except Exception:
                pass

    return embed, CorpusResultsView()


# ── !discover — random passage from any loaded tradition ────────────────────────

@bot.command(name="discover")
async def cmd_discover(ctx):
    """Random passage from any loaded tradition — scripture, patristics, classical texts, and more."""
    result = lookup.random_verse()
    log.info(f"RNG  discover               → {result.get('reference', '?')} (user: {ctx.author})")
    await _send_result(ctx, result)

