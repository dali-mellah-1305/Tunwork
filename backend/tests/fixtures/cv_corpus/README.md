# Corpus synthétique OCR

Corpus generique, reutilise pour tester successivement PaddleOCR-VL, EasyOCR,
puis PaddleOCR PP-OCRv5 Mobile (voir `test_paddleocr_integration.py`) : rendu
en texte propre, il ne favorise aucun moteur en particulier.

Ce corpus ne contient aucune donnée personnelle réelle. Il couvre :

- français et anglais ;
- une et deux colonnes ;
- PDF avec couche texte et PDF scanné ;
- document multipage ;
- image basse résolution ;
- photo inclinée pour tester le redressement.

Les fichiers sont déterministes et peuvent être régénérés depuis le backend :

```powershell
.\venv\Scripts\python.exe tests\fixtures\cv_corpus\generate.py
```

`manifest.json` liste quelques ancres sémantiques attendues. Les tests avec le
vrai modèle doivent vérifier ces ancres et la structure des pages/blocs, pas une
égalité exacte du Markdown, susceptible de varier entre builds du moteur.
