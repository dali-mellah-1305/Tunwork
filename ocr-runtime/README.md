# Runtime PaddleOCR

Ce dossier isole PaddleOCR (PaddlePaddle) du backend FastAPI. Il cible le
poste Windows en **CPU** et n'est jamais charge dans un worker Uvicorn du
backend : ni PaddlePaddle ni PaddleOCR ne sont importes par `backend/`, qui
dialogue avec ce runtime en HTTP (`OCR_SERVICE_URL`).

Remplace l'ancien runtime EasyOCR (lui-meme un remplacement de
PaddleOCR-VL 1.6/PaddleX) : PaddleOCR ici utilise le pipeline **PP-OCRv5
Mobile** - detection (`PP-OCRv5_mobile_det`) + reconnaissance latine
(`latin_PP-OCRv5_mobile_rec`), sans analyse de mise en page. La
reconstruction de l'ordre de lecture (colonnes, paragraphes) est faite cote
backend, dans
[`backend/app/services/ocr_layout.py`](../backend/app/services/ocr_layout.py),
a partir des seules coordonnees renvoyees par ce service - le contrat HTTP
`/ocr` (lignes + bbox + confiance) est identique a celui d'EasyOCR.

## Gotcha materiel/logiciel important - a lire avant de toucher aux pins

Verifie par une inference reelle sur ce poste (pas une simple installation) :

1. **`paddlepaddle==3.0.0` est incompatible avec `paddleocr==3.7.0`** :
   l'instanciation du pipeline echoue avec `ValueError: (InvalidArgument)
   Type of attribute: strides is not right` (format PIR trop ancien).
   `paddlepaddle==3.3.1` (derniere roue win_amd64 cp39 disponible au moment
   de l'ecriture) resout ce probleme.
2. **Meme avec 3.3.1, l'execution (pas le chargement) echoue encore** avec
   l'acceleration oneDNN activee par defaut sur CPU :
   `NotImplementedError: (Unimplemented) ConvertPirAttribute2RuntimeAttribute
   not support [pir::ArrayAttribute<pir::DoubleAttribute>]`. Reproduit avec
   le detecteur PP-OCRv6_medium (pipeline par defaut) **et** avec le
   detecteur PP-OCRv5_mobile explicite : ce n'est pas specifique a un
   modele. La variable d'environnement `PADDLE_PDX_ENABLE_MKLDNN_BYDEFAULT=
   False` (positionnee dans `server.py`/`download_models.py`, AVANT tout
   import de `paddle`) desactive cette acceleration et resout le probleme.
   Ne retirez jamais ce reglage sans revalider une inference reelle (pas
   seulement le demarrage du service) sur ce materiel.
3. **Les accents francais sont corrects** avec `latin_PP-OCRv5_mobile_rec` :
   verifie explicitement sur une image de test dediee (`é è ê à ç ô û` et
   leurs majuscules), tous restitues correctement sauf une confusion Ç/ç
   isolee sur un caractere - pas un probleme systemique.
4. Mesure sur une vraie page de CV dense (deux colonnes, ~90 lignes de
   texte) : **~75 secondes** de bout en bout (oneDNN desactive), contre
   **60 a plus de 350 secondes, tres variable**, pour l'ancien runtime
   EasyOCR sur la meme page. L'ordre de lecture des lignes est egalement
   nettement plus coherent (les titres/sous-titres multi-lignes ne sont
   plus eclates ni inverses comme cela arrivait avec EasyOCR).

## Installation Windows

Depuis PowerShell, dans ce dossier :

```powershell
.\setup.ps1
```

Le script recree `.venv` (Python 3.9 : voir `requirements.txt` pour la raison
de ce pin), installe PaddlePaddle/PaddleOCR CPU, PyMuPDF, FastAPI/Uvicorn,
puis pre-telecharge les modeles PaddleOCR (dans le cache PaddleX, voir plus
bas). Si `.venv` contient encore un ancien environnement (EasyOCR ou
PaddleOCR-VL), il est detecte et recree proprement. Indiquez `-Python` si
`python` ne pointe pas vers 3.9 :

```powershell
.\setup.ps1 -Python "C:\Python39\python.exe"
```

Le cache pip/temp (`.cache/`) et l'environnement (`.venv/`) ne sont pas
versionnes. **Les modeles PaddleOCR ne sont PAS mis en cache sous
`ocr-runtime/.cache/` comme l'etaient ceux d'EasyOCR** : PaddleX (dependance
de PaddleOCR) les stocke dans `%USERPROFILE%\.paddlex\official_models`, hors
de ce repository - a nettoyer manuellement la si necessaire. L'ancien cache
PaddleX/Hugging Face laisse par le pipeline PaddleOCR-VL precedent peut
egalement s'y trouver et etre supprime une fois ce runtime valide.

## Demarrage et warmup

Terminal 1 :

```powershell
.\start.ps1
```

Le modele (detecteur + reconnaisseur PP-OCRv5 Mobile, voir
`runtime_config.yaml`) est charge une seule fois au demarrage du processus,
jamais recree par requete. Un seul document est traite a la fois
(`_inference_slot`) : PaddleOCR/PaddlePaddle n'est pas garanti thread-safe
pour de l'inference concurrente sur CPU, et ce poste n'a de toute facon pas
la marge memoire pour deux inferences simultanees.

Terminal 2, une fois le service pret :

```powershell
.\warmup.ps1
```

Le warmup appelle le smoke test avec un delai allonge. Il cree en memoire un
faux CV sans donnee personnelle, appelle `POST /ocr` et verifie qu'au moins
une ligne de texte est reconnue. Pour un controle ulterieur plus court,
utilisez `.\smoke_test.ps1`. `GET /health` renvoie l'etat, le moteur, sa
version et les modeles charges.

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
controle ce redressement - independant de l'option `use_doc_orientation_classify`
de PaddleOCR (classification d'orientation de page entiere), volontairement
desactivee ici (voir `runtime_config.yaml`) pour rester au plus proche du
comportement precedent. Il n'existe pas d'equivalent au redressement de
perspective (UVDoc, egalement desactive) : une photo prise avec un angle de
prise de vue important (pas juste une rotation) n'est pas corrigee par ce
runtime.

`server.py` convertit l'image RGB produite par `preprocessing.py` en BGR
avant de l'envoyer a PaddleOCR : PaddleX/OpenCV attendent cet ordre de canaux
par convention.

## Configuration

`runtime_config.yaml` regroupe les noms de modeles (`det_model_name`,
`rec_model_name`), la limite de pages et les etapes annexes desactivees
(`use_textline_orientation`). Les modeles retenus (`PP-OCRv5_mobile_det` +
`latin_PP-OCRv5_mobile_rec`) couvrent le francais, l'anglais et plus
largement les langues a alphabet latin.

## GPU

`gpu: false` dans `runtime_config.yaml` par defaut. PP-OCRv5 Mobile (detecteur
+ reconnaisseur, quelques dizaines de Mio de poids) est nettement plus leger
que l'ancien pipeline PaddleOCR-VL (modele vision-langage 0,9 Md de
parametres) - mais la GeForce MX330 locale (2 Gio) n'a pas ete validee sur ce
pipeline : ne l'activez qu'apres verification sur le materiel cible (et apres
avoir adapte `server.py`, qui n'expose pas encore ce choix a PaddleOCR).

En production, le meme contrat HTTP peut etre expose par une instance privee
sous Linux/GPU, puis selectionnee uniquement par `OCR_SERVICE_URL`.

Ne publiez jamais ce service sans authentification/reseau prive : les
requetes contiennent les pages du CV encodees en Base64. Les fichiers, leur
Base64 et le texte reconnu ne doivent pas etre journalises (voir `server.py`
et `ocr_service.py` cote backend, qui appliquent deja cette regle).
