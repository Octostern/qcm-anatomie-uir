#!/usr/bin/env python3
"""Check data/questions.json against pdftotext and against a separate Docling parse.

Exits non-zero on any failure. Shares no code with parse.py.
"""
import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Questions for which the PDF itself has no answer line (see data/ANOMALIES.md).
NO_ANSWER_LINE = {"U-81", "U-142"}
INLINE_KEY = {"U-216", "U-217", "U-218", "U-219", "U-220"}
EMPTY_KEY = {"U-80", "U-81", "U-142"}

# Docling reorders text on these fields (read on the PDF page; pdftotext matches the page).
# Any other text that Docling does not contain as is, is a failure.
SPLIT_BY_DOCLING = {("U-14", "C"): "line 1 of the option is placed before the question header"}

ANSWER_LINE = re.compile(r"^\s*(?i:r[ée]ponses?\b|correction\b|R\s*:)")
GLUED_ANSWER = re.compile(r"\S\s+Réponses\s*:\s*[A-E]+\s*$")
# A key letter is not the start of a word, nor an option marker followed by its lowercase text.
LETTER = r"[A-Ea-e](?![a-zé]|[A-Z][a-z]|- *(?:[a-zé]{2}|[A-Z][a-zé`'’])| - *[a-zé]{2})"
ANSWER = re.compile(
    r"(?<![a-zé])(?:(?i:r[ée]ponses?|correction)(?=\s*[:;]|\s+[A-E](?![a-zé]))|R(?=\s*:))\s*[:;]?\s*"
    r"((?:%s(?:[\s,/\-–]*(?=%s))?)*)" % (LETTER, LETTER))
NONE_TRUE = "toutes les réponses sont fausse"


def canon(text):
    """Ignore only what differs between the two extractors: spacing and glyph variants."""
    text = unicodedata.normalize("NFKC", text)
    text = text.translate(str.maketrans({"’": "'", "ʼ": "'", "⁄": "/", "–": "-", "\u2060": ""}))
    return "".join(text.split())


def docling_text(path):
    """Docling markdown as one line, without its markdown and list marks."""
    lines = []
    for line in path.read_text(encoding="utf-8").split("\n"):
        line = re.sub(r"^(?:#+\s+|- (?!.*:\s*$))", "", line.strip())
        line = re.sub(r"^\d{1,2}\. (?=[A-E] ?[-.])", "", line)  # list numbers Docling adds to options
        lines.append(line.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">"))
    text = " ".join(" ".join(lines).split())
    return text[text.index("QCM1"):]


def docling_blocks(text):
    """Cut the Docling text into questions by following the printed numbering."""
    starts, previous = [], 0
    pattern = r"(?<![^\s])(?:QCM ?(\d{1,2}) ?[.:]|(\d{1,2})(?: ?(?:: ?-|[).\-:])|(?= ?(?:le|la|les) )))"
    for match in re.finditer(pattern, text):
        number = int(match.group(1) or match.group(2))
        if number == previous + 1 or number == 1:
            starts.append((match.start(), match.end(), number))
            previous = number
    ends = [s[0] for s in starts[1:]] + [len(text)]
    return [(number, text[begin:end].strip()) for (_, begin, number), end in zip(starts, ends)]


def split_block(block):
    """Return stem, options and key of one Docling question."""
    answer = ANSWER.search(block)
    key = sorted(set(re.findall("[A-E]", answer.group(1).upper()))) if answer else []
    body = block[:answer.start()] if answer else block
    marks, position = [], 0
    for letter in "ABCDE":
        found = (re.compile(r"(?<![\w(])%s ?[-.]" % letter).search(body, position)
                 or re.compile(r"(?<!\S)%s(?=\w)" % letter).search(body, position))
        if found:
            marks.append((letter, found.start(), found.end()))
            position = found.end()
    stem = body[:marks[0][1]] if marks else body
    ends = [m[1] for m in marks[1:]] + [len(body)]
    options = {letter: body[begin:end] for (letter, _, begin), end in zip(marks, ends)}
    inline = re.search(r"\s([A-E]{1,5})\s*$", stem)
    if not key and inline:
        key, stem = list(inline.group(1)), stem[:inline.start()]
    return stem, options, key


def main():
    data = json.loads((ROOT / "data" / "questions.json").read_text(encoding="utf-8"))
    questions = data["questions"]
    raw = (ROOT / "source" / "pdftotext.txt").read_text(encoding="utf-8").replace("\f", "")
    failures = []

    lines = raw.split("\n")
    own_line = sum(1 for line in lines if ANSWER_LINE.match(line))
    glued = sum(1 for line in lines if not ANSWER_LINE.match(line) and GLUED_ANSWER.search(line))
    total = own_line + glued + len(INLINE_KEY) + len(NO_ANSWER_LINE)
    print("Answer lines: %d own line + %d glued = %d; + %d key in stem + %d none = %d; questions: %d"
          % (own_line, glued, own_line + glued, len(INLINE_KEY), len(NO_ANSWER_LINE), total,
             len(questions)))
    if total != len(questions):
        failures.append("answer lines do not account for the number of questions")

    empty_keys, none_true = set(), []
    whole = canon(raw)
    for i, q in enumerate(questions, 1):
        qid = q["id"]
        if q["ordre"] != i or qid != "U-%d" % i:
            failures.append("%s: bad ordre/id" % qid)
        if not q["enonce"]:
            failures.append("%s: empty stem" % qid)
        if len(q["options"]) < 2 or not all(q["options"].values()):
            failures.append("%s: missing or empty option" % qid)
        if not q["correctes"]:
            empty_keys.add(qid)
        if not set(q["correctes"]) <= set(q["options"]):
            failures.append("%s: key letter without option" % qid)
        if q["correctes"] == ["E"] and q["options"].get("E", "").lower().startswith(NONE_TRUE):
            none_true.append(qid)
        for field in [q["enonce"], *q["options"].values()]:
            if canon(field) not in whole:
                failures.append("%s: text not found as is in pdftotext: %s" % (qid, field))
    if empty_keys != EMPTY_KEY:
        failures.append("empty keys %s, expected %s" % (sorted(empty_keys), sorted(EMPTY_KEY)))
    print("Empty keys (listed in ANOMALIES.md): %s" % ", ".join(sorted(empty_keys)))
    print("Key E = 'Toutes les réponses sont fausses' (legitimate): %s"
          % (", ".join(none_true) or "none"))

    text = docling_text(next((ROOT / "source" / "docling").glob("*.md")))
    blocks = docling_blocks(text)
    print("Docling questions: %d" % len(blocks))
    if len(blocks) != len(questions):
        failures.append("Docling parse finds %d questions, not %d" % (len(blocks), len(questions)))

    # Docling moves answer lines to the end of a page but keeps their order.
    found = [sorted(set(re.findall("[A-E]", m.group(1).upper()))) for m in ANSWER.finditer(text)]
    found = [k for k in found if k]
    ours = [q["correctes"] for q in questions if q["correctes"] and q["id"] not in INLINE_KEY]
    print("Keys in document order: pdftotext %d, docling %d, identical: %s"
          % (len(ours), len(found), ours == found))
    if ours != found:
        failures.append("answer keys in document order differ between Docling and pdftotext")

    elsewhere = canon(text)
    fields_off, keys_off, absent = 0, 0, []
    for q, (number, block) in zip(questions, blocks):
        stem, options, key = split_block(block)
        fields = [("stem", q["enonce"], stem)]
        fields += [(k, q["options"].get(k, ""), options.get(k, "")) for k in "ABCDE"]
        if number != q["n"]:
            failures.append("%s: number %s, Docling %s" % (q["id"], q["n"], number))
        for name, mine, theirs in fields:
            if canon(mine) != canon(theirs):
                fields_off += 1
                # Docling drops the hyphen of a line ending in "E-" and joins the next line.
                present = (canon(mine) in elsewhere
                           or mine.endswith("E-") and canon(mine[:-1]) in elsewhere)
                print("MISMATCH %s %s (%s)\n  pdftotext: %s\n  docling:   %s"
                      % (q["id"], name, "moved or merged" if present else "NOT in docling",
                         mine, theirs.strip()))
                if not present:
                    absent.append((q["id"], name))
        if key != q["correctes"]:
            keys_off += 1
            print("MISMATCH %s key (position)\n  pdftotext: %s\n  docling:   %s"
                  % (q["id"], q["correctes"], key))
    print("Docling mismatches: %d text fields (%d not found anywhere), %d keys by position"
          % (fields_off, len(absent), keys_off))
    for item in absent:
        if item in SPLIT_BY_DOCLING:
            print("  reviewed %s %s: %s" % (*item, SPLIT_BY_DOCLING[item]))
        else:
            failures.append("%s %s: text not found in Docling" % item)

    counts = Counter(q["chapitre"] for q in questions)
    print("Per chapter:")
    for c in data["chapitres"]:
        print("  %2d %-45s %d" % (c["num"], c["titre"], counts[c["num"]]))
        if not counts[c["num"]]:
            failures.append("chapter %d is empty" % c["num"])

    for failure in failures:
        print("FAIL", failure)
    print("RESULT: %s (%d questions, %d failures)"
          % ("FAIL" if failures else "PASS", len(questions), len(failures)))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
