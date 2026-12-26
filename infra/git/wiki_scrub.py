#!/usr/bin/env python3
"""Public copy of the wiki: strip our trading account's live state and location lines from markdown.

Used two ways:
  * git clean filter (`wiki_public_filter.sh`): the copy on disk keeps everything (the daily emails are rendered
    from it); only the committed copy is scrubbed;
  * history rewrite: `scrub()` is applied to every past version of the same files.

Removed: the "Our book" and "Live trading status" sections, and any sentence that states the account's balance,
unrealised PnL, sizes, collateral, risk budget or account id (a bullet whose lead is about the book loses every
sentence with a dollar figure). Kept: market analysis, trade ideas and their direction, theses, the scorecard.
Lines (or wrapped bullets) that need no change are left byte-for-byte as they were.
"""
import re
import sys

SECTION = re.compile(r"^## (?:Our book|Live trading status)\b.*?(?=^## |^\*(?!\*)|^---\s*$|\Z)", re.M | re.S)
LOCATION = re.compile(r"(?:,|;|\s[—-])?\s*and that includes us in Poland", re.I)
NOSUFFIX = r"(?![\d.,]*\**\s*(?:[kKmMbBtT]\b|thousand|million|billion|trillion))"
ACCT = re.compile(
    r"\buPnL\b|\bunreali[sz]ed\b|\bTAV\b|total asset value|\bcollateral\b|\bstop risk\b|\bliq\.? ?\d|\bliquidation (?:price|at)\b"
    r"|<redacted:lighter-account>|\bnet deposits\b|\bdeposit base\b"
    r"|\bour (?:account|equity|balance)\b|\baccount (?:value|equity|balance)\b"
    r"|\b(?:the )?account (?:is|was|at|sits|stands|now|ends?|closed)\b[^.]{0,60}?\$\d"
    r"|\$\d[\d,]*(?:\.\d+)?\**\s+in cash\b"
    r"|\$\d[\d,]*(?:\.\d+)?\**,?\s+(?:and |with )?no (?:open )?positions?\b|\bno open positions?\b[^.]{0,40}?\$\d"
    r"|\bbook\b[^.]{0,80}?\$\d[\d,]*(?:\.\d+)?" + NOSUFFIX +
    r"|\$\d[\d,]*(?:\.\d+)?\s+(?:total value|total|notional|risk budget|budget)\b|\bbudget of \$"
    r"|(?<![\w$])[+-]\$\d[\d,]*(?:\.\d+)?" + NOSUFFIX +
    r"|\b\d+(?:\.\d+)? @ \d",
    re.I)
BOOKISH = re.compile(r"\b(?:our|the) book\b|^\*\*book\b|\bbook (?:is|now|flat|took|changed|stays|still|at)\b|\bopen positions?\b", re.I)
DOLLARS = re.compile(r"\$\d[\d,]*(?:\.\d+)?" + NOSUFFIX)
SENT = re.compile(r"(?<=[.!?])\s+(?=[A-Z*\[(\"'$])")
BULLET = re.compile(r"^((?:> )?\s*(?:[-*]|\d+\.) )(.*)$")
LEAD = re.compile(r"^(\*\*.+?\*\*)(.*)$")


def _drop_sentences(t, extra=None):
    bad = lambda p: ACCT.search(p) or (extra and extra.search(p))
    kept = []
    for sent in SENT.split(t):
        if not bad(sent):
            kept.append(sent)
            continue
        clauses = [c for c in re.split(r";\s+", sent) if not bad(c)]  # summary lines chain clauses with ";"
        if clauses and len(clauses) < len(re.split(r";\s+", sent)):
            c = "; ".join(clauses).rstrip()
            kept.append(c if c.endswith((".", "!", "?")) else c + ".")
    return " ".join(kept).strip()


INLINE = [
    (re.compile(r"\s*\(\s*[+-]\$\d[\d,]*(?:\.\d+)?" + NOSUFFIX + r"\s*\)"), ""),                        # "(-$9.74)"
    (re.compile(r"(?:[,;]\s*|\s+)\b(?:(?:the|our|bot) )?book (?:(?:is|now|flat|stays flat|still flat|at)\s+)*\**\$\d[\d,]*(?:\.\d+)?\**" + NOSUFFIX, re.I), ""),
]


def _scrub_unit(text):
    """One logical line (a wrapped bullet joined into one). Returns new text, or None to drop it."""
    s = text.lstrip()
    if not s or s.startswith("#"):
        return text
    for rx, rep in INLINE:
        text = rx.sub(rep, text)
    if s.startswith("|"):
        return None if ACCT.search(text) else text
    b = BULLET.match(text)
    if b:
        prefix, body = b.groups()
        lead = LEAD.match(body)
        if lead:
            head, tail = lead.groups()
            if ACCT.search(head):
                return None                                    # the bullet is about the book: drop it whole
            rest = _drop_sentences(tail, DOLLARS if BOOKISH.search(head) else None)
            if not rest and (ACCT.search(tail) or (BOOKISH.search(head) and DOLLARS.search(tail))):
                return prefix + head if BOOKISH.search(head) else None
            sep = " " if tail[:1].isspace() and rest else ""
            return prefix + head + sep + rest
        rest = _drop_sentences(body)
        return prefix + rest if rest else None
    if ACCT.search(text):
        rest = _drop_sentences(text)
        return rest or None
    return text


def _units(lines):
    """Group physical lines into logical units: a bullet or paragraph line plus its indented continuation lines."""
    units = []
    for line in lines:
        if units and line.strip() and not BULLET.match(line):
            head = units[-1][0]
            if head.strip() and not head.lstrip().startswith(("#", "|")):
                if head.startswith(">") and line.startswith(">   "):
                    units[-1].append(line)
                    continue
                if not head.startswith(">") and re.match(r"^ {2,}\S", line):
                    units[-1].append(line)
                    continue
        units.append([line])
    return units


def scrub(text):
    text = SECTION.sub("", text)
    text = LOCATION.sub("", text)
    out = []
    for phys in _units(text.split("\n")):
        if len(phys) == 1:
            joined = phys[0]
        else:
            first = phys[0]
            rest = [re.sub(r"^>?\s+", "", l) for l in phys[1:]]
            joined = " ".join([first.rstrip()] + rest)
        new = _scrub_unit(joined)
        if new == joined:
            out.extend(phys)                                   # untouched: keep the original wrapping
        elif new is not None:
            out.append(new)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out))


if __name__ == "__main__":
    data = sys.stdin.buffer.read().decode("utf-8", errors="surrogateescape")
    sys.stdout.buffer.write(scrub(data).encode("utf-8", errors="surrogateescape"))
