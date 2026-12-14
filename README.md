# QCM IA

Transforme un questionnaire PDF en QCM interactif corrigé par une IA locale (Qwen3.5 4B, via llama.cpp).

## Utilisation
1. Télécharger `QCM-IA-windows.zip` dans Releases et le décompresser.
2. Lancer `QCM-IA.exe`, choisir un PDF.
3. Le QCM s'ouvre dans le navigateur (fichier `nom-qcm.html` à côté du PDF).

Au premier lancement, le modèle (environ 3 Go) est téléchargé automatiquement ; ensuite tout fonctionne hors ligne.

## Barème
Points proportionnels aux bonnes réponses cochées ; une mauvaise réponse donne 0.

## Limites
- Le corrigé vient d'une IA : il peut être faux, à vérifier avec le cours.
- PDF avec texte sélectionnable, questions `1.` et choix `A.`.

## Compiler
Pousser sur `main` (zip dans l'onglet Actions) ou un tag `v1.0.0` (Release).
