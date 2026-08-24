# Runtime EasyOCR

Ce dossier isole EasyOCR (PyTorch) du backend FastAPI. Il cible le poste
Windows en **CPU** et n'est jamais charge dans un worker Uvicorn du backend :
ni PyTorch ni EasyOCR ne sont importes par `backend/`, qui dialogue avec ce
runtime en HTTP (`OCR_SERVICE_URL`).

Remplace l'ancien runtime PaddleOCR-VL 1.6/PaddleX : EasyOCR ne fait que de la
detection (CRAFT) + reconnaissance (CRNN) de texte ligne par ligne, sans
analyse de mise en page. La reconstruction de l'ordre de lecture (colonnes,
paragraphes) est faite cote backend, dans
[`backend/app/services/ocr_layout.py`](../backend/app/services/ocr_layout.py),
a partir des seules coordonnees renvoyees par ce service.

## Installation Windows

Depuis PowerShell, dans ce dossier :

```powershell
.\setup.ps1
```

Le script recree `.venv` (Python 3.9 : voir `requirements.txt` pour la raison
de ce pin), installe torch/torchvision CPU, EasyOCR, PyMuPDF, FastAPI/Uvicorn,
puis pre-telecharge les modeles EasyOCR dans `.cache/easyocr`. Si `.venv`
contient encore l'ancien environnement PaddleOCR-VL, il est detecte et
recree proprement. Indiquez `-Python` si `python` ne pointe pas vers 3.9 :

```powershell
.\setup.ps1 -Python "C:\Python39\python.exe"
```

Le cache modeles/pip/temp (`.cache/`) et l'environnement (`.venv/`) ne sont
pas versionnes. L'ancien cache PaddleX/Hugging Face (plusieurs Gio) laisse
par le pipeline precedent n'est pas supprime automatiquement ; une fois
EasyOCR valide, `.cache/huggingface` et `.cache/paddlex` peuvent etre
supprimes manuellement pour liberer l'espace disque.

## Demarrage et warmup

Terminal 1 :

```powershell
.\start.ps1
```

Le modele (detecteur + reconnaisseur, langues `fr`+`en` par defaut, voir
`runtime_config.yaml`) est charge une seule fois au demarrage du processus,
jamais recree par requete. Un seul document est traite a la fois
(`_inference_slot`), a l'image de l'ancien pipeline PaddleX : EasyOCR/PyTorch
n'est pas garanti thread-safe pour de l'inference concurrente sur CPU, et ce
poste n'a de toute facon pas la marge memoire pour deux inferences
simultanees.

Terminal 2, une fois le service pret :

```powershell
.\warmup.ps1
```

Le warmup appelle le smoke test avec un delai allonge. Il cree en memoire un
faux CV sans donnee personnelle, appelle `POST /ocr` et verifie qu'au moins
une ligne de texte est reconnue. Pour un controle ulterieur plus court,
utilisez `.\smoke_test.ps1`. `GET /health` renvoie l'etat, le moteur, sa
version et les langues chargees.

Le backend doit utiliser `OCR_SERVICE_URL=http://127.0.0.1:8080`. Le service
accepte une requete a la fois et l'import limite les documents a cinq pages
(seconde limite independante de celle deja appliquee par le backend).

## Pretraitement

`preprocessing.py` rasterise les PDF (PyMuPDF, 200 DPI), puis applique de
facon conditionnee (jamais systematique, pour ne pas degrader une image deja
propre) :

- mise a l'echelle si la plus grande dimension est sous 2000 px (seuil aligne
  sur la rasterisation PDF a 200 DPI, qui donne les meilleurs resultats du
  corpus ; une image de CV fournie a ~1000 px est nettement moins bien
  reconnue sans cette mise a l'echelle) ;
- redressement (deskew) si un angle d'inclinaison reel est detecte, entre 0,5°
  et 20° (au-dela, la detection est jugee peu fiable et ignoree) ;
- amelioration de contraste (CLAHE) uniquement si l'image mesure un contraste
  faible.

`correctOrientation` (issu de `OCR_USE_DOC_ORIENTATION_CLASSIFY` cote backend)
controle le redressement. Il n'existe pas d'equivalent au redressement de
perspective (UVDoc) de l'ancien pipeline : une photo prise avec un angle de
prise de vue important (pas juste une rotation) n'est pas corrigee par ce
runtime.

## Configuration

`runtime_config.yaml` regroupe les langues, la limite de pages et les
parametres de `reader.readtext()` (seuils de detection/reconnaissance,
`canvas_size`, etc. - voir la documentation EasyOCR). Les valeurs par defaut
reprises ici sont celles de la bibliotheque, rendues explicites pour pouvoir
etre ajustees sans toucher au code.

## GPU

`gpu: false` dans `runtime_config.yaml` par defaut. EasyOCR (detecteur +
reconnaisseur, quelques dizaines de Mio de poids) est nettement plus leger que
l'ancien pipeline PaddleOCR-VL (modele vision-langage 0,9 Md de parametres) et
`gpu: true` est une simple bascule de configuration - mais la GeForce MX330
locale (2 Gio) n'a pas ete validee sur ce pipeline : ne l'activez qu'apres
verification sur le materiel cible.

En production, le meme contrat HTTP peut etre expose par une instance privee
sous Linux/GPU, puis selectionnee uniquement par `OCR_SERVICE_URL`.

Ne publiez jamais ce service sans authentification/reseau prive : les
requetes contiennent les pages du CV encodees en Base64. Les fichiers, leur
Base64 et le texte reconnu ne doivent pas etre journalises (voir `server.py`
et `ocr_service.py` cote backend, qui appliquent deja cette regle).
