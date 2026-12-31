"""What makes two experiments the same medium (#142, from Karoline's decision of 2026-10-07).

Karoline, closing the open decision on #141: "capacity merge by medium is a good idea. in addition, we can
do the stricter test that foodnet does; medium matches but contradicting extras, such as acetic acid or
mucin, do not count as matching medium." And on applying it beyond that merge: "foodnet's strict medium
rule should be applied in general in case someone specifies it in the 2nd search box (because such changes
alter interactions); and it should also be documented."

mGrowthDB names a medium per compartment and does not report its composition systematically: an added
sugar, a removed carbon source or a supplement usually lives only in the experiment's description or name
("WC plus mucin beads", "RI_BH -Ac", "supplemented with 2g/L trehalose"). Matching on the medium name
alone therefore puts different media together. Measured on the live database (2026-10-07, all 559
experiments, with the alias table on, which is the only way the tool runs): the names alone give 13 media
and this rule gives 57. Measured again on 2026-12-20, over the 1332 experiments the database now holds: 24
by name, 197 by this rule, where before the carbon source was read (#355) it gave 178.
Earlier comments here said 15 and 60, which came from a measurement taken before
the alias table existed and before a stated amount of zero stopped counting as an addition; a count of
mGrowthDB belongs in a comment with its date and nowhere a reader of a release can meet it.

A medium's identity (`identity`) is:

  * the medium names of its compartments, without case, punctuation or a parenthesized abbreviation, so
    "Wilkins-Chalgren Anaerobe Broth (WC)" and "Wilkins-Chalgren Anaerobe Broth" are one medium, and a
    two-compartment design keeps both names (`base_key`);
  * every alteration the description states (`alterations`): something added ("plus", "supplemented with",
    "+X", "X added", an amount such as "1 mM galactose") or taken away ("without", "with no", "X-free",
    "instead of X"), with its amount where one is stated, since 0.1 and 0.75 percent linoleic acid are two
    media;
  * the atmosphere where it is recorded (`atmosphere`): the gas composition of the compartments. An
    experiment that records none is not taken as different; it joins the recorded variant of its medium
    (`assign_atmospheres`).

This rule is foodnet's (`src/foodnet/media.py` in hallucigenia-sparsa/foodnet, the sister tool), with one
adaptation grownet needs. **foodnet also reads "+X" and "-X" in an experiment's name, and grownet must
not.** foodnet's own module says that is safe because foodnet reads monocultures; grownet reads
co-cultures, where those forms name community members: `At+Ct`, `At+Ms`, `Ct+Ms` in SMGDB00000013 and
`LB+STneg`, `LB+STpos` in SMGDB00000006. With the name patterns on, those two studies split into 4 and 3
media that do not exist. With the description patterns alone they are one medium each, and every real
split survives: SMGDB00000014 into 12 (the linoleic and oleic acid series, TBHQ, DMSO), SMGDB00000026
into 17, SMGDB00000025 into 12, SMGDB00000019 into 5, SMGDB00000015 and SMGDB00000002 into 2, and
SMGDB00000004 into 3.

Each pattern below was written against the descriptions mGrowthDB holds and `tests/test_media.py` holds
those phrasings as cases. A phrasing nobody has used yet will not be recognized: the report lists every
medium a search found, so a reader can see what was told apart, and the second box takes an experiment id
for anything this rule gets wrong.
"""
from __future__ import annotations

import re

# words that follow an alteration but do not name the compound. "with 3 replicates" ends the
# descriptions of SMGDB00000022, SMGDB00000023 and SMGDB00000024, and a compound that runs to the end
# of the sentence swallowed it.
_TRAILING = re.compile(r"\b(?:beads?|added|supplied|for \d.*|as .*|in .*|at \d.*|mixed .*|with \d.*)$")
_STOP = {"wc", "medium", "media", "broth", "the", "a", "an"}
_COMPOUND = r"(?P<compound>[a-z0-9][a-z0-9 \-()/'.%µμ]*?)"
# a compound ends at a sentence end (not a decimal point), a comma, or a word that starts what follows
_END = r"(?=\.(?!\d)|[;,]|\bfor\b|\bas\b|\bin\b|\bstarting\b|\busing\b|\bused\b|\binstead\b|$)"

# The abbreviations an organism's name writes before a period, which `spent.py` reads from here so the
# two rules about one kind of name cannot drift: the donor pattern was given a name-period rule in an
# earlier round and this module's spent-medium rule was not, so "supernatant of E. coli K-12" and
# "supernatant of E. faecalis OG1RF" both keyed as "+supernatant of e", making two donors one medium on
# the field this rule exists to make identity-bearing (found in review, 2026-12-29).
NAME_ABBREVS = ("serovar", "biovar", "subsp", "substr", "spp", "str", "var", "sp", "bv", "pv")
# A period INSIDE a name, on text this module has already casefolded, so the capital that starts a
# sentence is gone and cannot be the signal `spent.DONOR` uses. What is left says it just as well: the
# period follows a single letter (an abbreviated genus, "e. coli") or one of the abbreviations above
# ("subsp. infantis"). A whole word before it ends a sentence ("of bacteroides. cells were washed").
_IN_NAME_DOT = (r"(?:(?<=\b[a-z]\.)"
                + "".join(rf"|(?<=\b{word}\.)" for word in NAME_ABBREVS) + r")")
# `_END`, blocked at such a period: everything else about where a compound ends is unchanged.
_END_NAME = _END.replace(r"\.(?!\d)", r"\.(?!\d)(?!" + _IN_NAME_DOT + r")", 1)
_UNIT = r"(?:mm|mmol|g/l|g l-1|mg/l|mg/ml|%|um|µm|μm)"
_AMOUNT_TEXT = r"\d+(?:\.\d+)?\s*" + _UNIT + r"\s+(?:of\s+)?"
_AMOUNT = r"(?P<amount>" + _AMOUNT_TEXT + ")"
# A concentration's kind, between the amount and the compound: "0.1% (w/v) polymeric alginate"
# (SMGDB00000023), "2% (w/v) lactose" (SMGDB00000024). Without this the compound cannot start, since it
# may not begin with a bracket, and both studies read as the plain medium: study 23's polymeric and
# digested alginate arms were one medium, and study 24's five carbon sources were one. Only these
# spellings, so a parenthesis that carries a remark is still not read as the compound.
_QUALIFIER = r"(?:\((?:w/v|v/v|w/w|v/w|wt/vol|vol/vol)\)\s*)?"

ADDED = [
    re.compile(r"\bplus\s+" + _AMOUNT + "?" + _QUALIFIER + _COMPOUND + _END),
    re.compile(r"\bsupplemented with\s+" + _AMOUNT + "?" + _QUALIFIER + _COMPOUND + _END),
    re.compile(r"\bwith (?:initial|added|additional)\s+" + _AMOUNT + "?" + _QUALIFIER + _COMPOUND + _END),
    re.compile(r"\b(?:and|with)\s+" + _AMOUNT + _QUALIFIER + _COMPOUND + _END),
    re.compile(r"\benriched with\s+" + _COMPOUND + _END),
    re.compile(r"\bspiked with\s+" + _COMPOUND + _END),
    # "0.1mg/L pantothenate added in the culture" (SMGDB00000019)
    re.compile(r"(?:^|[\s(])" + _AMOUNT + _QUALIFIER + _COMPOUND + r"\s+(?:added|supplied)\b"),
    # "WC + 10 mM acetate"
    re.compile(r"\+\s*" + _AMOUNT + _QUALIFIER + _COMPOUND + _END),
    # "20 mM fructose instead of glucose": the fructose is added, the glucose taken away (below)
    re.compile(r"(?:^|[\s(])" + _AMOUNT + _QUALIFIER + _COMPOUND + r"\s+instead of\b"),
    # "carbon-free mZMB and cell-free supernatant of Bifidobacterium bifidum JCM 1254 grown on lactose
    # (ratio 1:1)" (SMGDB00000024). A spent medium is what the donor left, so the organism that made it and
    # the carbon source it was made on are both part of the medium's identity: two donors' supernatants are
    # not one medium, and neither are one donor's supernatants of two sugars. Anchored on "supernatant of",
    # never on "grown on" alone, which SMGDB00000014 uses for the organism and not for the medium
    # ("At monoculture grown on a minimal medium with 0.1% linoleic acid").
    # the words vary by study: SMGDB00000022 writes "spent medium of", SMGDB00000023 the same, and with
    # "supernatant of" alone all 83 of its spent runs reduced to the plain medium's own key, so one
    # donor's and ten donors' supernatants were one medium (found in review, 2026-12-21)
    # ... and the donor's name may carry a period: an abbreviated genus. `[^.;]+?` stopped at it, so
    # "supernatant of E. coli K-12" and "supernatant of E. faecalis OG1RF" BOTH keyed as
    # "+supernatant of e" -- two donors, one medium, on the field this rule exists to make
    # identity-bearing. `spent.DONOR` had already been given this rule by an earlier round and this
    # pattern had not, so the two were out of step (found in review, 2026-12-29). A period inside a name
    # is one followed by a lowercase letter, which the end of a sentence is not.
    re.compile(r"\b(?P<compound>(?:supernatant|spent medi(?:um|a)|conditioned medi(?:um|a)|culture "
               r"filtrate) of\s+(?:[^.;]|\." + _IN_NAME_DOT + r")+?)" + _END_NAME),
]
REMOVED = [
    re.compile(r"\bwithout (?:initial |added |additional )?" + _COMPOUND + r"(?=\bplus\b|" + _END[3:]),
    re.compile(r"\bwith no (?:additional |added )?" + _COMPOUND + _END),
    # "No supplied pantothenate in culture" (SMGDB00000019)
    re.compile(r"\bno (?:supplied|added|additional)\s+" + _COMPOUND + _END),
    re.compile(r"\blacking\s+" + _COMPOUND + _END),
    re.compile(r"\bdepleted of\s+" + _COMPOUND + _END),
    re.compile(r"\binstead of\s+" + _COMPOUND + _END),
    # "glucose-free WC"
    re.compile(r"\b(?P<compound>[a-z][a-z0-9\-]*?)-free\b"),
]


def _amount(text: str) -> str:
    """An amount as one spelling: "1 mM ", "1mM" and "1.0 mM" are "1mm"; "5 g l-1" is "5g/l"; the micro
    sign and the Greek mu are one."""
    if not text:
        return ""
    text = re.sub(r"\s+of\s*$", "", text.strip())
    found = re.match(r"(\d+(?:\.\d+)?)\s*(.*)$", text)
    if not found:
        return re.sub(r"\s+", "", text)
    number = float(found.group(1))
    unit = re.sub(r"\s+", "", found.group(2)).replace("gl-1", "g/l").replace("μ", "µ")
    # one unit per kind, so 5000 mg/L and 5 g/L are one medium, as are 1000 uM and 1 mM
    factor, unit = {"mg/l": (1e-3, "g/l"), "mg/ml": (1.0, "g/l"), "um": (1e-3, "mm"),
                    "µm": (1e-3, "mm"), "mmol": (1.0, "mm")}.get(unit, (1.0, unit))
    return f"{number * factor:g}{unit}"


def _clean(text: str) -> tuple:
    """(amount, compound) of one listed part: "1.5 µm tbhq antioxidant (dissolved in dmso)" is
    ("1.5µm", "tbhq antioxidant"); a remark in parentheses is not the compound."""
    text = re.sub(r"\([^)]*\)", " ", text).split("(")[0].strip()
    amount = ""
    found = re.match(r"^\s*(" + _AMOUNT_TEXT + ")", text)
    if found:
        amount, text = _amount(found.group(1)), text[found.end():]
    text = _TRAILING.sub("", " ".join(text.split()).strip(" ,"))
    words = [w for w in re.split(r"[\s,]+", text) if w and w not in _STOP]
    return amount, " ".join(words)


# A stated amount of zero: "0%", "0.0 %", "0 mM". Not "0.1%", whose first character is also a zero.
_NOTHING = re.compile(r"^0(?![.\d])")
# the same, for a token already in a label: "+0% linoleic acid"
_NOTHING_IN_LABEL = re.compile(r"^[+-]\s*0(?![.\d])")


def _tokens(sign: str, match) -> set:
    found = set()
    groups = match.groupdict()
    amount = _amount(groups.get("amount"))
    for i, part in enumerate(re.split(r"\s+and\s+|,", match.group("compound"))):
        own, name = _clean(part)
        if name:
            # an amount is part of the medium: 0.1 and 0.75 percent linoleic acid are two media
            # (SMGDB00000014), as are 0.1 and 3.0 mg/L pantothenate (SMGDB00000019)
            dose = own or (amount if i == 0 else "")
            # an amount of ZERO is the control, so nothing was added and the medium is the plain one.
            # SMGDB00000014 states its no-fatty-acid arms as "0% linoleic acid" and "0% oleic acid", and
            # reading them as additions made two media that do not exist: neither was plain minimal
            # medium and neither matched the other, though both are the same plain medium (#155 item 3)
            if dose and _NOTHING.match(dose):
                continue
            found.add(sign + (f"{dose} " if dose else "") + name)
    return found


def alterations(exp: dict) -> tuple:
    """The alterations an experiment's description states, as sorted tokens ("+mucin", "-glucose",
    "+1mm galactose").

    The description only. An experiment's **name** is not read, because in grownet "+X" names a
    co-culture member and not a supplement: see the note at the top of this module.
    """
    found = set()
    description = " ".join((exp.get("description") or "").casefold().split())
    for pattern in ADDED:
        for m in pattern.finditer(description):
            found |= _tokens("+", m)
    for pattern in REMOVED:
        for m in pattern.finditer(description):
            found |= _tokens("-", m)
    return tuple(sorted(t for t in found if len(t) > 1))


# ---- the alias table ----------------------------------------------------------------------------
#
# Karoline curates this (2026-10-07: "yes, add the alias table"). Everything else in this module reads
# mGrowthDB and decides; these two tables are the only place where grownet says two names that disagree
# are one medium anyway, so each entry is a judgement about the database rather than a rule, and every
# alias that fires is reported wherever it changed an answer.
#
# Why it is needed at all. The rule above tells media apart by their names, and mGrowthDB's names are a
# third party's free text. Measured on 2026-10-07, keying rather than matching names as subsets took the
# chemostat validation from 2 scored to 1: SMGDB00000005's A8 control records the bare "Wilkins-Chalgren"
# and no longer reached the packages' "Wilkins-Chalgren Anaerobe Broth (WC)". That is half the validation
# the database can give, lost to a short name.
#
# Why it is a table and not a looser match. Containment says one name is a less complete spelling of
# another, which is one-directional and hard to get wrong; a character substitution says two names
# disagree, and an edit distance loose enough to merge "Anerobe" with "Anaerobe" also merges names
# differing by a digit, which in medium names is routine (Craig's agent, on #141). A table merges exactly
# what someone decided to merge and nothing else, and it goes stale visibly rather than silently.
#
# To add an entry: a word whose spelling differs goes in WORD_ALIASES, lowercase; a whole name that is a
# short form of another goes in NAME_ALIASES, lowercase and already reduced to words (no punctuation, no
# parenthesized abbreviation). Add nothing you would not defend in a paper.
WORD_ALIASES = {
    # SMGDB00000001 writes "Wilkins-Chalgren Anerobe Broth (WC)"; SMGDB00000009 and 16 write "Anaerobe".
    # One medium, and the difference is a typo. That run is unscorable today for want of a recorded
    # dilution rate, so this entry buys nothing yet and is here because the names are the same medium.
    "anerobe": "anaerobe",
}
NAME_ALIASES = {
    # SMGDB00000005 and SMGDB00000026 write the medium as "Wilkins-Chalgren" alone, where SMGDB00000002,
    # 7, 9, 11 and 16 give the full name. This entry is what scores SMGDB00000005's A8 control chemostat.
    "wilkins chalgren": "wilkins chalgren anaerobe broth",
}


def unread_amount(exp: dict) -> str:
    """The concentration an experiment's description states where this module read NO alteration at all,
    or "" when there is nothing of the kind.

    A description the rules cannot read yields an empty tuple, and an empty tuple is also what a plain
    medium yields, so an unreadable one was indistinguishable from a medium with nothing added: the
    experiment then joined the plain medium's group and was compared against it. That is how
    SMGDB00000023 and SMGDB00000024 sat for a release (#362), and nothing said so -- a bracket between
    the amount and the compound ("1% (see Methods) lactose", "0.5% [w/v] glucose") is enough.

    The rules are NOT widened to swallow such a description, because a guess at a concentration is worse
    than no reading of it. The run says instead that it could not read this one, naming the experiment,
    so a reader of the report can see what the grouping rested on (asked for in review, 2026-12-29).

    Only a description the rules read NOTHING from, which is the condition that puts the experiment in
    the plain medium's group. An experiment whose description states two changes and whose rules read one
    is not named here: it has a key of its own and does not join that group, so it is not this bug.
    Neither is a stated zero, for the reason the loop below gives. Live, this names 19 experiments in 4
    studies, among them a phosphate "reduced from 61.5 mM", "with the presence of mucin 0.25g/L", "+ 0.1%
    (w/v) dextran alginate" and "Added to the base medium: chitin flakes, 10 mM NH4Cl" (measured
    2026-12-31; it named 23 in 5 before the zeros came out, all four of them SMGDB00000014's controls).
    """
    description = " ".join((exp.get("description") or "").casefold().split())
    if not description or alterations(exp):
        return ""
    # `(?!\w)` and not `\b`: "%" is not a word character, so a word boundary after it never matches and
    # "1% (see Methods) lactose" -- the very description this exists for -- went unnamed.
    base = base_key(exp)
    # ... unless the base medium's OWN name carries that number, in which case the description is
    # restating the medium and nothing was lost. Without this the note fired on 29 runs of
    # SMGDB00000015 whose medium is "Modified 10% BHI" and whose description says "modified 10% BHI",
    # which would have taught a reader to skip the section that holds the 27 real ones (measured live,
    # 2026-12-29). What is left is the class this exists for: SMGDB00000031's "Added to the base medium:
    # chitin flakes, 10 mM NH4Cl", a phrasing no rule reads, and SMGDB00000021's phosphate "reduced from
    # 61.5 mM".
    # EVERY amount the description states, not the first: "modified 10% BHI with 5 mM acetate added to
    # the base medium" states one the medium names and one it does not, and stopping at the first said
    # nothing about the second.
    for found in re.finditer(r"\d+(?:\.\d+)?\s*" + _UNIT + r"(?!\w)", description):
        number = re.match(r"\d+(?:\.\d+)?", found.group(0)).group(0)
        # A STATED ZERO IS NOT AN UNREAD AMOUNT, and this module already holds that rule: #155 item 3
        # settled that an addition needs an amount above zero, in `alterations` and in `key_from_label`,
        # because SMGDB00000014's "0% linoleic acid" and "0% oleic acid" arms were becoming two media that
        # do not exist. The note was the one place left that did not follow it: a stated zero says the
        # compound is absent, which IS the plain medium, so the group this run joined is the right one and
        # the note sent a reader to check what is already correct. Four of the 23 experiments the live
        # corpus named were these, all of SMGDB00000014 and all its own controls, and the note now names
        # 19 in 4 studies (measured 2026-12-31).
        if float(number) == 0:
            continue
        if not re.search(rf"(?<!\d){re.escape(number)}(?!\d)", base):
            return found.group(0)
    return ""


def _alias_words(words: list) -> tuple:
    """(the words with every WORD_ALIASES substitution applied, the substitutions that fired)."""
    out, used = [], []
    for word in words:
        instead = WORD_ALIASES.get(word)
        if instead and instead != word:
            used.append((word, instead))
            out.append(instead)
        else:
            out.append(word)
    return out, tuple(used)


def _normalize(name: str) -> tuple:
    """(one medium name reduced to what tells media apart, the aliases that fired on it).

    Case, punctuation and a parenthesized abbreviation go; then the alias table is applied to the words
    and to the whole name, so a spelling someone decided is the same medium becomes the same key.
    """
    text = re.sub(r"\([^)]*\)", " ", (name or "").casefold())
    words, used = _alias_words(re.sub(r"[^0-9a-z]+", " ", text).split())
    joined = " ".join(words)
    instead = NAME_ALIASES.get(joined)
    if instead and instead != joined:
        used = (*used, (joined, instead))
        joined = instead
    return joined, used


def _token_key(changed) -> str:
    """The alteration tokens as the key spells them: spaces and hyphens inside a compound's name do not
    make another medium ("N-acetyl glucosamine")."""
    tokens = sorted({t[0] + re.sub(r"[\s\-]+", "", t[1:]) for t in changed})
    return "" if not tokens else " | " + " ".join(tokens)


def key_from_label(label: str) -> str:
    """The key of a medium given only the `label` an arc or a run recorded, not the experiment.

    A network carries the label, so two media already measured have to be comparable from it alone: this
    reverses `identity`'s label, whose alteration tokens always begin with "+" or "-" and sit in one
    parenthesis at the end. "" for an empty label, which matches nothing.
    """
    return key_from_label_with_aliases(label)[0]


def key_from_label_with_aliases(label: str) -> tuple:
    """(`key_from_label`, the aliases that fired on it), for a caller that has to say so."""
    text = (label or "").strip()
    if not text:
        return "", ()
    changed: tuple = ()
    found = re.search(r"\s\(([+-][^()]*)\)$", text)
    if found:
        # the same rule `_tokens` applies when the label is built: an amount of zero is the control, so
        # nothing was added. A label written before that rule carries "+0% linoleic acid", and reading it
        # as an alteration would make an older network's arcs disagree with a freshly derived plain
        # medium (#155 item 3)
        changed = tuple(part for part in (p.strip() for p in found.group(1).split(","))
                        if len(part) > 1 and not _NOTHING_IN_LABEL.match(part))
        text = text[:found.start()]
    names, used = [], []
    for part in text.split(";"):
        one, fired = _normalize(part)
        if one:
            names.append(one)
            used += list(fired)
    key = ("; ".join(sorted(set(names))) or "unnamed medium") + _token_key(changed)
    return key, tuple(dict.fromkeys(used))


def base_key(exp: dict) -> str:
    """The compartments' medium names, reduced to what tells media apart.

    Case, punctuation and a parenthesized abbreviation go, so the four live spellings of Wilkins-Chalgren
    Anaerobe Broth reduce to one key where they say the same words. The names of a design's compartments
    are all kept, sorted, so a two-compartment experiment is not the same medium as either compartment on
    its own, which the old substring rule got wrong (#142 item 13).
    """
    return base_key_with_aliases(exp)[0]


def base_key_with_aliases(exp: dict) -> tuple:
    """(`base_key`, the aliases that fired on it)."""
    parts, used = [], []
    for compartment in exp.get("compartments", []):
        one, fired = _normalize(compartment.get("mediumName") or "")
        if one:
            parts.append(one)
            used += list(fired)
    return ("; ".join(sorted(set(parts))) or "unnamed medium"), tuple(dict.fromkeys(used))


GASES = ("O2", "CO2", "H2", "N2")


def atmosphere(exp: dict) -> str:
    """The recorded gas composition ("CO2 10, H2 10, N2 80"), or "" when no compartment records one."""
    parts = []
    for c in exp.get("compartments", []):
        values = [(g, c.get(g)) for g in GASES if c.get(g) not in (None, "")]
        if values:
            parts.append(", ".join(f"{g} {float(v):g}" for g, v in values if float(v) > 0)
                         or "no gas recorded")
    return "; ".join(sorted(set(parts)))


def identity(exp: dict, strict: bool = True) -> dict:
    """{"key", "label", "alterations", "atmosphere"}: the medium an experiment ran in.

    `key` groups experiments into media and is what two media are compared by; `label` is what a reader
    sees, the medium's own name with its alterations. With `strict` False only the names count, which is
    what every medium comparison did before 0.3.0.
    """
    from .selection import medium_of
    name = medium_of(exp) or "unnamed medium"
    base, used = base_key_with_aliases(exp)
    if not strict:
        return {"key": base, "label": name, "alterations": (), "atmosphere": "", "aliases": used}
    changed = alterations(exp)
    label = name + ("" if not changed else " (" + ", ".join(changed) + ")")
    # `aliases` is every entry of the alias table that fired on this name, so a caller that merged two
    # names which disagree can say which entry made it do that (Karoline, 2026-10-07)
    return {"key": base + _token_key(changed), "label": label, "alterations": changed,
            "atmosphere": atmosphere(exp), "aliases": used}


def assign_atmospheres(identities: list) -> list:
    """The final keys and labels for a list of `identity` results: experiments of one medium that record
    different atmospheres become different media; one that records none joins the most common recorded
    variant of its medium (or stays as it is when there is none)."""
    variants: dict = {}
    for ident in identities:
        if ident["atmosphere"]:
            counts = variants.setdefault(ident["key"], {})
            counts[ident["atmosphere"]] = counts.get(ident["atmosphere"], 0) + 1
    out = []
    for ident in identities:
        counts = variants.get(ident["key"], {})
        if len(counts) <= 1:
            out.append(ident)          # one atmosphere, or none recorded: the medium is not split
            continue
        gas = ident["atmosphere"] or max(sorted(counts), key=lambda g: counts[g])
        out.append({**ident, "key": f"{ident['key']} | {gas}", "label": f"{ident['label']} [{gas}]"})
    return out


def differing_alterations(one: str, other: str):
    """(what the first adds or removes, what the second does) where two media are the same base medium
    with different alterations, or None.

    The foodnet rule Karoline settled on 2026-10-07: a medium matches, but contradicting extras, such as
    acetic acid or mucin, do not count as matching. So "Wilkins-Chalgren" and "Wilkins-Chalgren + mucin"
    are two environments and a comparison across them is refused. This says that in the refusal, because
    "no monoculture under this experiment's recorded conditions" is true and unhelpful when the
    monoculture is right there in the unaltered medium: the reader can then ask for that medium, or accept
    that the comparison is not available.

    Unlike `near_miss`, which is for one word spelled two ways, this is for a real difference in what was
    added or taken away. Returns ("", "+mucin") when the first has no alterations and the second adds one.
    """
    return differing_alterations_of_keys(key_from_label(one), key_from_label(other))


def differing_alterations_of_keys(first: str, second: str):
    """`differing_alterations` for two keys that `identity` or `key_from_label` already normalized."""
    if not first or not second or first == second:
        return None
    base_one, _, changed_one = first.partition(" | ")
    base_two, _, changed_two = second.partition(" | ")
    names_one, names_two = set(base_one.split("; ")), set(base_two.split("; "))
    # two shapes of the same case: the compartment lists are nested, which is how mGrowthDB records a
    # supplement given as its own compartment ("Wilkins-Chalgren" against "Mucin; Wilkins-Chalgren"), or
    # the compartments agree and the alterations stated in the descriptions differ
    nested = names_one < names_two or names_two < names_one
    if not nested and names_one != names_two:
        return None               # a different base medium altogether
    if not nested and changed_one == changed_two:
        return None               # the same medium: not this case
    extra_one = sorted(names_one - names_two) + changed_one.split()
    extra_two = sorted(names_two - names_one) + changed_two.split()
    return " ".join(extra_one), " ".join(extra_two)


def near_miss(one: str, other: str):
    """(word in the first, word in the second) where two media differ only in the spelling of one word,
    or None.

    What this is for: `steady.check` has to say why a chemostat was not scored, and "a coefficient is
    specific to its environment" is a scientific reason for what is sometimes a typo in a third-party
    database (Craig's agent, on #141). mGrowthDB holds "Wilkins-Chalgren An**a**erobe Broth" and
    "Wilkins-Chalgren An**e**robe Broth", two real studies and one medium. grownet does not merge them,
    since a character substitution says two names disagree rather than that one is less complete, but it
    can name the near miss instead of claiming the environments differ.
    """
    first, second = key_from_label(one), key_from_label(other)
    if not first or not second or first == second:
        return None
    base_one, _, changed_one = first.partition(" | ")
    base_two, _, changed_two = second.partition(" | ")
    if changed_one != changed_two:
        return None               # something was added or taken away: a real difference, not a spelling
    words_one, words_two = base_one.split(), base_two.split()
    if len(words_one) != len(words_two):
        return None
    differ = [(a, c) for a, c in zip(words_one, words_two, strict=True) if a != c]
    return differ[0] if len(differ) == 1 else None


def same_medium(one: dict, other: dict, strict: bool = True) -> bool:
    """Whether two experiments ran in the same medium, by `identity`'s key."""
    return identity(one, strict)["key"] == identity(other, strict)["key"]
