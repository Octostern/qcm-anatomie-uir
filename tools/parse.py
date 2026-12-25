#!/usr/bin/env python3
"""Build data/questions.json and data/ANOMALIES.md from source/pdftotext.txt.

The text of the PDF is kept as printed: only whitespace is normalised, wrapped
lines are rejoined and items run together on one line are split.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LETTERS = "ABCDE"

QUESTION = re.compile(r"^\s*(?:QCM\s*)?(\d{1,2})\s*(?::\s*-|[.)\-:])\s*(.*)$")
OPTION = re.compile(r"^\s*([A-EN])\s*[-.]\s*(.*)$")
KEYS = r"[A-Ea-e](?:[\s,/\-–]*[A-Ea-e])*"
ANSWER = re.compile(
    r"^\s*(?:r[ée]ponses?|correction|r(?=\s*:))\s*[:;]?\s*((?:%s)?)\s*((?:\.\s.*)?)$" % KEYS,
    re.I)
GLUED_ANSWER = re.compile(r"^(.*?\S)\s+(R[ée]ponses?\s*:\s*%s)\s*$" % KEYS)
SUBHEADINGS = {"L’oreille externe", "l’oreille moyenne:", "Glandes endocrines du cou :", "Larynx :"}
OSTEO_HEADING = "Osteo"

# Found by reading the whole text: printed like this in the PDF, kept as is.
# (chapter, printed number): (fragment that must be in the question, note)
MANUAL = {
    (4, 11): ("mamelonnéE-", "Options C et E se terminent par « E- » (artefact de saisie). Conservé."),
    (4, 15): ("languE-", "L'énoncé se termine par « E- » (artefact) et dit « phase » au lieu de « face ». Conservé."),
    (5, 12): ("Sacontractionrépétée", "Mots collés dans le PDF (options A, B). Conservé."),
    (5, 14): ("Estlemuscledelamoue", "Mots collés dans le PDF (option A). Conservé."),
    (5, 18): ("Nombrede", "Mots collés dans le PDF (options B, D). Conservé."),
    (5, 19): ("Musclerisorius", "Mots collés dans le PDF (options A, B). Conservé."),
    (5, 20): ("Sontdesmuscles", "Mots collés dans le PDF (option E). Conservé."),
    (7, 18): ("mandibulE-", "Option E se termine par « E- » (artefact). Conservé."),
    (7, 19): ("cervicalE-", "Options A et D se terminent par « E- » (artefact). Conservé."),
    (8, 19): ("Naitdelaveinefaciale", "Mots collés dans le PDF (option B). Conservé."),
    (10, 8): ("se détache", "Option C semble coupée (« ... à gauche se détache »)."),
    (10, 11): ("GrubeRéponses:", "Énoncé « ...ligaments de GrubeRéponses: » (artefact pour « Gruber: »). Conservé."),
    (10, 13): ("aortiquE-", "Options A, C, D se terminent par « E- » (artefact). Conservé."),
    (12, 14): ("fibreusE-", "Option B se termine par « E- » (artefact). Conservé."),
    (12, 17): ("arrièr", "Options D et E semblent coupées (« arrièr », « musculair »)."),
}


def clean(text):
    return " ".join(text.replace("\u2060", "").split())


def read_lines(path):
    """Yield (pdf page, line); pdftotext marks each new page with a form feed."""
    page = 1
    for line in path.read_text(encoding="utf-8").split("\n"):
        page += line.count("\f")
        yield page, line.replace("\f", "")


def title_page(lines):
    text = [clean(line) for page, line in lines if page == 1]
    profs = [t for t in text if t.startswith("Pr.")]
    titles = [m.group(1) for m in (re.match(r"^- (.+?) ?:$", t) for t in text) if m]
    return text[0] if text[0] else next(t for t in text if t), profs, titles


def parse(path):
    lines = list(read_lines(path))
    titre, profs, titles = title_page(lines)
    chapters = [{"num": i, "titre": t} for i, t in enumerate(titles, 1)]
    questions, stray, chapter, q = [], [], 0, None

    def add(text, page):
        """Append a text line to the open question, splitting glued items."""
        answer = ANSWER.match(text)
        if answer and q["answer"] is None:
            q["answer"] = (answer.group(1), answer.group(2))
            return
        if q["answer"] is not None:
            stray.append((page, text))
            return
        glued = GLUED_ANSWER.match(text)
        if glued:
            q["splits"].append("réponse collée")
            add(glued.group(1), page)
            add(glued.group(2), page)
            return
        got = len(q["options"])
        start = OPTION.match(text)
        if start and got < 5 and start.group(1) in (LETTERS[got], "N"):
            if start.group(1) == "N":
                q["relabel"] = text.strip()
            q["options"].append("")
            text = start.group(2)
            got += 1
        if got < 5:
            inline = re.search(r"\s%s\s?[-.](?=\s|[^\W\d]|$)" % LETTERS[got], text)
            if inline:
                q["splits"].append("option %s collée" % LETTERS[got])
                add(text[:inline.start()], page)
                add(text[inline.start():].strip(), page)
                return
        if q["options"]:
            q["options"][-1] += " " + text
        else:
            q["stem"] += " " + text

    for page, line in lines:
        text = clean(line)
        if page == 1 or not text:
            continue
        heading = re.match(r"^- ?(.+?) ?:$", text)
        if (heading and heading.group(1) in titles) or text == OSTEO_HEADING:
            chapter = len(titles) if text == OSTEO_HEADING else titles.index(heading.group(1)) + 1
            q = None
            continue
        if text in SUBHEADINGS:
            continue
        start = QUESTION.match(line)
        if start:
            q = {"chapter": chapter, "n": int(start.group(1)), "page": page,
                 "stem": "", "options": [], "answer": None, "splits": [],
                 "relabel": None, "raw": []}
            questions.append(q)
            q["raw"].append(line.rstrip())
            add(start.group(2), page)
        elif q is None:
            stray.append((page, text))
        else:
            q["raw"].append(line.rstrip())
            add(line.strip(), page)

    return titre, profs, chapters, questions, stray


def finish(q, ordre):
    """Turn a parsed block into the output record plus its anomaly notes."""
    notes = []
    stem = clean(q["stem"])
    options = {LETTERS[i]: clean(o) for i, o in enumerate(q["options"])}
    keys, remarks = [], ""
    if q["answer"] is None:
        inline = re.search(r"\s([A-E]{1,5})$", stem)
        if inline:
            keys = list(inline.group(1))
            stem = stem[:inline.start()]
            remarks = "Réponse imprimée à la fin de l’énoncé : %s" % inline.group(1)
            notes.append("Pas de ligne réponse : la clé « %s » est imprimée en fin d'énoncé ; "
                         "retirée de l'énoncé et utilisée." % inline.group(1))
        else:
            notes.append("AUCUNE ligne réponse dans le PDF : clé laissée vide.")
    else:
        letters, extra = q["answer"]
        keys = sorted(set(re.findall("[A-E]", letters.upper())))
        if extra:
            remarks = "Réponse imprimée : %s%s" % (letters, extra.rstrip())
        if not keys:
            notes.append("Ligne réponse VIDE (« Reponse: ») : clé laissée vide.")
    if q["relabel"]:
        notes.append("Option imprimée « N- » à la place de « B- » ; rangée sous B : « %s »."
                     % clean(q["relabel"]))
    if len(options) != 5:
        notes.append("%d options au lieu de 5." % len(options))
    missing = [k for k in keys if k not in options]
    if missing:
        notes.append("Lettres de la clé sans option : %s." % "".join(missing))
    exclusive = [k for k in keys if k in options and re.match(
        r"(?i)(aucune|(toutes|tous) les (réponses|propositions|qcms) sont (fausse|juste|vraie|ci))",
        options[k])]
    if exclusive and len(keys) > 1:
        notes.append("Clé contradictoire : %s contient %s (« %s ») avec d'autres lettres. Conservée."
                     % ("".join(keys), exclusive[0], options[exclusive[0]]))
    manual = MANUAL.get((q["chapter"], q["n"]))
    if manual:
        assert manual[0] in " ".join([stem, *options.values()]), manual
        notes.append(manual[1])
    record = {"id": "U-%d" % ordre, "ordre": ordre, "chapitre": q["chapter"], "n": q["n"],
              "enonce": stem, "options": options, "correctes": keys, "page": q["page"],
              "remarques": remarks}
    return record, notes


def document_notes(records):
    """Notes about numbering and repeated questions."""
    notes = []
    by_chapter = {}
    for r in records:
        by_chapter.setdefault(r["chapitre"], []).append(r["n"])
    for num, ns in by_chapter.items():
        first = ns[0]
        if ns != list(range(first, first + len(ns))):
            notes.append("Chapitre %d : numérotation non continue : %s." % (num, ns))
        elif first != 1:
            notes.append("Chapitre %d : la numérotation commence à %d." % (num, first))
    seen = {}
    for r in records:
        key = (r["enonce"].lower(), tuple(r["options"].values()))
        if key in seen:
            notes.append("%s répète %s (même énoncé, mêmes options ; clés %s / %s)."
                         % (r["id"], seen[key]["id"], "".join(seen[key]["correctes"]),
                            "".join(r["correctes"])))
        else:
            seen[key] = r
    return notes


def main():
    titre, profs, chapters, blocks, stray = parse(ROOT / "source" / "pdftotext.txt")
    records, report, splits = [], [], []
    for ordre, block in enumerate(blocks, 1):
        record, notes = finish(block, ordre)
        records.append(record)
        if block["splits"]:
            splits.append("%s (p. %d) : %s" % (record["id"], record["page"], ", ".join(block["splits"])))
        if notes:
            raw = "\n".join(line for line in block["raw"] if line.strip())
            report.append("## %s — page %d, chapitre %d, n° %s\n\n%s\n\n```\n%s\n```\n"
                          % (record["id"], record["page"], record["chapitre"], record["n"],
                             "\n".join("- " + n for n in notes), raw))
    data = {"titre": titre, "profs": profs, "chapitres": chapters, "questions": records}
    (ROOT / "data").mkdir(exist_ok=True)
    (ROOT / "data" / "questions.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    anomalies = ["# Anomalies\n\nFichier généré par tools/parse.py. Rien n'a été corrigé.\n"]
    anomalies += ["## Document\n\n" + "\n".join("- " + n for n in document_notes(records)) + "\n"]
    anomalies += report
    anomalies.append("## Éléments collés sur une même ligne, séparés\n\n"
                     + "\n".join("- " + s for s in splits) + "\n")
    if stray:
        anomalies.append("## Lignes non attribuées\n\n"
                         + "\n".join("- p. %d : %s" % s for s in stray) + "\n")
    (ROOT / "data" / "ANOMALIES.md").write_text("\n".join(anomalies), encoding="utf-8")
    print("%d questions, %d chapitres, %d avec anomalie, %d lignes non attribuées"
          % (len(records), len(chapters), len(report), len(stray)))


if __name__ == "__main__":
    main()
