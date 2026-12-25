# QCM Anatomie UIR

QCM d’anatomie « Anatomie IV » (tête et cou), 2AMG UIR : 295 questions en 13 chapitres, extraites du PDF fait par les étudiants.

- `data/questions.json` : énoncés, propositions et réponses telles qu’imprimées dans le PDF. Rien n’est corrigé, fautes de frappe comprises.
- `data/ANOMALIES.md` : ce qui manque ou paraît abîmé dans le PDF (3 questions sans réponse, 4 doublons, textes collés ou coupés).
- `tools/parse.py` et `tools/verify.py` : extraction et contrôle (Docling et pdftotext comparés, 295 questions, 0 échec).

Les réponses sont celles du document source. Ce n’est pas un corrigé officiel.

L’appli de révision hors ligne est `index.html` (un seul fichier, mêmes écrans que notre autre QCM d’anatomie).
Pour la reconstruire, après de nouvelles explications par exemple : `python3 tools/build.py`.
