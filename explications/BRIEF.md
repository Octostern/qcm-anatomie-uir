# Commented answer key for a French anatomy QCM chunk

Work ONLY in /home/tripple7/Documents/qcm-anatomie-uir/explications. No network. Write only `out/NN.json`
and a helper script `tmp_NN.py`.

Audience: a 2nd-year medical student in Morocco (UIR, "Anatomie IV": head and neck) revising for exams on
a phone. After answering, the app shows each proposition as true or false, with the wrong words struck and
the right words beside them, one short reason per proposition, a "Nota" and a line to remember.

Input `chunks/NN.json`: a list of questions with `id`, `chapitre`, `enonce`, `options` (A to E), `cle_pdf`
(the options the source PDF says are TRUE) and `avis_relecteur` (null, or a reviewer's note saying why this
key is doubtful). The text was typed by students: typos, missing accents, glued words. Never correct it.

Write `out/NN.json`, keyed by question id:
```
{ "U-12": {
   "expl": { "A": {"v": false, "t": "la caisse du tympan est remplie d'air, non vide."},
             "B": {"v": true,  "t": "muqueuse tapissant une cavité aérienne, ventilée par la trompe auditive."}, ... },
   "hl":   { "A": [{"t": "vide d’air", "fix": "remplie d’air"}], "B": [{"t": "remplie d’air"}] },
   "retenir": "…", "nota": "…", "doute": null } }
```
Rules
1. `expl`: one entry for EVERY option. `v` MUST equal the PDF key (letter in `cle_pdf` → true, else false).
   Never change the key. `t`: 1–2 short sentences, 35 words at most, lower-case start, correct French
   anatomy terms. False option: name the precise error and give the right fact. True option: the fact that
   makes it true, not a restatement. For "Toutes les réponses sont fausses/justes": one short sentence.
2. Follow the COURSE convention shown by the key. If standard anatomy (Rouvière, Kamina, Gray) differs,
   keep the explanation on the key's side but do not invent a justification you believe is false: write
   what the course teaches ("selon le cours, …") and put the difference in `doute`.
3. `doute`: null normally. Text (1–2 sentences) when `avis_relecteur` is given (reuse its substance) or
   when you are confident the key or the wording is questionable. Specific, honest, few.
4. `hl` (pen marks on the proposition text):
   - `t` is an EXACT substring of that option's text: copy it character for character, typos, apostrophes
     (' or ’) and accents included. Marks of one option in reading order, not overlapping.
   - TRUE option: 1–2 marks WITHOUT `fix` on the key words that make it true (2–5 words each).
   - FALSE option: mark the precise wrong words with `fix` = the short right words (1–5 words) so that the
     sentence read with the fix is true, e.g. {"t": "3 parties", "fix": "2 parties"}. It must agree with
     `expl`. If no honest short fix exists, mark the wrong words without `fix`, or leave the option out.
   - No marks on "Toutes les réponses…" / "Aucune…" options or on garbled text.
5. `retenir`: one line, 25 words at most: the single fact to remember.
6. `nota`: one paragraph, 2–4 sentences, 70 words at most: the anatomy to understand, tying the options
   together; not option by option, not a copy of `retenir`.
7. Build the file with a Python script (json.dump, ensure_ascii=False, indent=1) and run
   `python3 check.py NN` until it prints OK.

Final report, under 100 words: the OK line, the number of `doute` you wrote beyond the given
`avis_relecteur`, and any question you found impossible to explain honestly (id + why).
