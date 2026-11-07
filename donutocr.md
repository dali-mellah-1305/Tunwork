> **Document historique** (migration PP-OCRv5, 2026-09). Le moteur actuel est **PaddleOCR-VL-1.5** :
> voir `ocr-runtime/README.md` et `ocr_audit.html`. Les mesures et choix ci-dessous concernent l'ancien moteur.

# Import d'un ancien CV — passage à PaddleOCR PP-OCRv5 Mobile

Spécification de travail. Objectif : importer un ancien CV (PNG / JPEG / PDF **uniquement**), en
extraire les informations par OCR **PaddleOCR PP-OCRv5 Mobile**, les structurer, les mapper sur le
modèle CV existant et préremplir le formulaire, sans jamais inventer une information absente.

> **Point de départ important** : le pipeline d'import complet **existe déjà** dans ce dépôt et
> fonctionne (moteur EasyOCR). Ce document n'est donc pas une construction depuis zéro mais un
> **remplacement de moteur OCR + un durcissement des formats acceptés**. Voir §2 et §3.

---

## 0. Migration réalisée (2026-09-05) — résultats réels

EasyOCR a été **entièrement retiré** et remplacé par PaddleOCR PP-OCRv5 Mobile, vérifié par
inférence réelle (pas seulement une installation) sur ce poste. Trois points bloquants identifiés
en cours de route, chacun avec sa solution :

1. **`paddlepaddle==3.0.0` est incompatible avec `paddleocr==3.7.0`** (échec à l'instanciation :
   `ValueError: Type of attribute: strides is not right`, format PIR trop ancien). Résolu en
   montant à `paddlepaddle==3.3.1` (dernière roue win_amd64 cp39 disponible).
2. **Même en 3.3.1, l'exécution échoue encore** avec l'accélération oneDNN activée par défaut sur
   CPU (`NotImplementedError: ConvertPirAttribute2RuntimeAttribute not support [...]`), reproduit
   avec le détecteur par défaut *et* avec `PP-OCRv5_mobile_det` explicite — pas spécifique à un
   modèle. Résolu via `PADDLE_PDX_ENABLE_MKLDNN_BYDEFAULT=False`, positionné en variable
   d'environnement **avant tout import de `paddle`** (voir `ocr-runtime/server.py`).
3. **Ne jamais hériter du réglage `OMP_NUM_THREADS=1`/`MKL_NUM_THREADS=1` de l'ancien script
   EasyOCR** : mesuré à **293 s** contre **75 s** (×3,9) sur la même page réelle une fois oneDNN
   désactivé — ce réglage empêchait Paddle d'utiliser plusieurs cœurs pour ses noyaux CPU "plain".
   Retiré de `start.ps1`.

Résultats mesurés sur le vrai CV `Dali cv (1).pdf` (page dense, deux colonnes, ~90 lignes) :

| | EasyOCR (avant) | PaddleOCR PP-OCRv5 Mobile (après) |
|---|---|---|
| Latence OCR | 60 s à >350 s, très variable | ~75 s, stable |
| Ordre de lecture | Titres multi-lignes éclatés/inversés, catégories de compétences totalement mélangées | Nettement plus cohérent (les mêmes limites de colonnes subsistent, corrigées en aval par `ocr_layout.py`) |
| Accents français | Non re-testé isolément | Vérifiés explicitement (`é è ê à ç ô û` + majuscules) : tous corrects sauf une confusion Ç/ç isolée sur un caractère |

Fichiers modifiés pour la migration : `ocr-runtime/server.py`, `requirements.txt`,
`runtime_config.yaml`, `README.md`, `setup.ps1`, `start.ps1`, `download_models.py/.ps1`,
`smoke_test.py/.ps1`, `warmup.ps1` ; côté backend, uniquement des renommages de commentaires/nom de
moteur (`ocr_service.py`, `ocr_layout.py`, `cv_import_service.py`, `schemas/cv_import.py`,
`core/config.py`, `main.py`) — **le contrat HTTP `/ocr` et le contrat interne
`OcrDocument`/`OcrPage`/`OcrBlock` n'ont pas changé**, donc aucune logique de mapping/évidence n'a
eu besoin d'être touchée. Tests : `test_easyocr_integration.py` renommé
`test_paddleocr_integration.py` (marqueur `paddleocr_integration`, variable
`RUN_PADDLEOCR_INTEGRATION=1`), fixtures `engine="EasyOCR"` → `"PaddleOCR"` dans `test_cv_import.py`,
`test_cv_import_enriched.py`, `test_ocr_service.py`.

---

## 1. Objectif fonctionnel

```
Ancien CV importé
  → validation du format (extension + MIME + magic bytes + taille + pages)
  → préparation du document (PDF → images ; image → passe directe)
  → OCR PP-OCRv5 Mobile
  → structuration sémantique (IA)
  → normalisation
  → mapping vers le modèle CV de l'application
  → préremplissage du formulaire
  → vérification / correction par l'utilisateur avant enregistrement
```

L'OCR ne produit **jamais** le résultat final : son texte est une entrée pour l'étape de
structuration, pas une sortie utilisateur.

---

## 2. État des lieux (analyse de l'existant)

Les 8 points demandés, avec les fichiers réels.

| # | Élément | Où |
|---|---|---|
| 1 | Composant d'import | `frontend/app/cv/import/page.tsx`, `frontend/components/cv-import/ImportDropzone.tsx`, `ImportSummary.tsx` |
| 2 | Modèle de données d'import | `backend/app/schemas/cv_import.py` (`CvImportDraft`, `CvImportPersonalInfo`, `CvImportExperience`, `CvImportEducation`, `CvImportSkill`, `CvImportLanguage`, `CvImportCertification`, `CvImportProject`, `CvImportCustomSection`, `CvImportFieldEvidence`) — miroir TS : `frontend/types/cvImport.ts` |
| 2b | Modèle CV cible | `backend/app/schemas/cv.py`, `backend/app/models_mongo/`, `frontend/types/cv.ts` |
| 3 | Formulaire à préremplir | `frontend/components/cv-editor/CvEditorShell.tsx` + `frontend/context/CvEditorContext.tsx` ; le préremplissage passe par `frontend/utils/cvImportMapping.ts` (`buildCorePatchFromDraft`, `buildExperiencesFromDraft`, …) appelé depuis `ImportSummary.handleContinue()` |
| 4 | Services fichiers | `backend/app/services/cv_import_service.py` (validation, extraction, structuration), `backend/app/services/ocr_service.py` (client HTTP du runtime), `backend/app/services/ocr_layout.py` (reconstruction de l'ordre de lecture) |
| 5 | API | `POST /api/cv/import` → `backend/app/api/routers/cv_import.py` ; runtime OCR séparé : `POST /ocr` (`ocr-runtime/server.py`, port 8080 par défaut) |
| 6 | Dépendances déjà présentes | runtime (`ocr-runtime/.venv`, **Python 3.9.13**) : `torch==2.7.0` CPU, `torchvision==0.22.0`, `easyocr==1.7.2`, `pymupdf==1.26.4`, `opencv`, `fastapi`, `PyYAML` — backend : `pypdf`, `Pillow`, `python-docx`, `httpx`, `phonenumbers`, `email-validator` |
| 7 | Emplacement pour PP-OCRv5 | **`ocr-runtime/`**, en remplacement de l'instance `easyocr.Reader` de `server.py`. Le backend n'importe jamais de moteur d'inférence : il ne connaît que le contrat HTTP `POST /ocr`. C'est le point d'insertion correct et le seul à toucher côté modèle. |
| 8 | Conversion PDF → image | **Déjà en place** : `ocr-runtime/preprocessing.py::rasterize_pdf()` via PyMuPDF, 200 DPI, RGB, ordre des pages préservé, refus au-delà de `max_pages`. Rien à réécrire — pas de poppler/pdf2image à ajouter. |

### Ce qui est déjà conforme à la demande

- PDF → PNG/JPEG → OCR page par page, ordre conservé (`rasterize_pdf`, boucle `server.py::ocr`).
- Image PNG/JPEG → OCR direct, sans conversion inutile (`decode_image`).
- Validation extension + MIME + **magic bytes** + taille (`detect_document_type`, `_verify_signature`,
  `MAX_IMPORT_FILE_SIZE_MB=10`) + limite de pages (`OCR_MAX_PAGES=5`, doublée côté runtime).
- Le fichier n'est **jamais écrit sur disque** ; aucun contenu de CV n'est journalisé (seulement des
  compteurs et des durées).
- Étape sémantique séparée de l'OCR : `ai_service.parse_cv_text()` +
  `prompts.parse_cv_system_prompt()` (schéma JSON strict, `temperature=0`, clause anti-hallucination).
- Anti-invention déjà implémenté : `null` / `""` / `[]`, expériences incomplètes écartées, âge
  contredisant la date de naissance annulé, URL/e-mail/téléphone invalides écartés avec avertissement.
- Traçabilité : `field_evidence` ancre chaque champ sur un bloc OCR (`p1:b03`) validé contre le
  document, et `ImportSummary` l'affiche à l'utilisateur.
- Correction utilisateur : rien n'est enregistré avant `handleContinue()`, qui crée le CV puis
  redirige vers `/dashboard/{id}?section=review`.
- Multipage : blocs identifiés par page, fusion en un seul document, `_document_markdown()` conserve
  l'ordre.
- Timeouts déjà dimensionnés : `CV_IMPORT_TIMEOUT_MS=420000` et `proxyTimeout: 450000`
  (`frontend/next.config.*`) — le piège des 30 s du proxy Next.js est déjà traité.

### Ce qui n'est pas conforme

1. **Le DOCX est accepté** partout (`DocumentType.DOCX`, `_extract_docx_text`, message du routeur,
   `ACCEPTED_TYPES` du dropzone, texte de la page d'import, README). La demande l'interdit
   explicitement.
2. **Le moteur OCR est EasyOCR**, pas PP-OCRv5 Mobile.

Tout le reste est déjà en place : **ne pas reconstruire un second pipeline**, ni un second modèle de
données.

---

## 3. Écarts à traiter (le vrai périmètre)

### 3.1 Retirer le DOCX du chemin d'import

À modifier :

- `backend/app/services/cv_import_service.py` : supprimer `DocumentType.DOCX`, `DOCX_CONTENT_TYPE`,
  l'entrée `.docx` de `_EXTENSION_TYPES` / `_CONTENT_TYPE_TYPES`, la signature `PK\x03\x04` de
  `_SIGNATURES`, `_extract_docx_text()`, `_iter_block_text()` et la branche DOCX de
  `extract_document()`. Un `.docx`/`.doc` doit tomber dans `UnsupportedFileTypeError`.
- `backend/app/api/routers/cv_import.py` : messages d'erreur (`"Formats acceptés : PDF, PNG, JPG,
  JPEG."`) et suppression des deux suggestions « envoyez une version DOCX » des cas timeout et
  indisponibilité.
- `frontend/components/cv-import/ImportDropzone.tsx` : retirer le MIME OOXML et `.docx` de
  `ACCEPTED_TYPES` / `ACCEPTED_EXTENSIONS`, corriger le message.
- `frontend/app/cv/import/page.tsx` : texte de description.
- `README.md`, `backend/.env.example` si mentionné, tests concernés.

**Attention** : `python-docx` doit **rester** dans `backend/requirements.txt` — il sert à l'**export**
DOCX (`cv_export_service.py`), pas seulement à l'import. Ne pas supprimer la dépendance.

Message de rejet attendu, explicite :
> « Le format Word (.doc / .docx) n'est pas accepté. Formats acceptés : PDF, PNG, JPG, JPEG. »

### 3.2 Remplacer EasyOCR par PP-OCRv5 Mobile

Périmètre : **`ocr-runtime/` uniquement**. Le contrat HTTP `POST /ocr` et le contrat interne
`OcrDocument`/`OcrPage`/`OcrBlock` sont **conservés à l'identique** : `ocr_service.py`,
`ocr_layout.py`, `cv_import_service.py` et tout l'aval ne changent pas.

---

## 4. Pourquoi PP-OCRv5 Mobile s'intègre bien ici

PP-OCRv5 est un OCR **classique en deux étages** : détection de texte (`PP-OCRv5_mobile_det`) puis
reconnaissance ligne à ligne (`PP-OCRv5_mobile_rec`). Il renvoie, pour chaque ligne détectée, un
**polygone de 4 points + le texte + un score de confiance** — exactement la forme de sortie
qu'`ocr-runtime/server.py::_run_ocr()` produit déjà avec EasyOCR.

Conséquences concrètes, toutes favorables :

1. **Le contrat de réponse ne change pas.** `{pageNumber, width, height, lines:[{text, confidence,
   bbox}]}` reste valable ; la conversion quadrilatère → `bbox` min/max existe déjà dans `_run_ocr()`.
   Le remplacement est un **drop-in** de la fonction d'inférence.
2. **`ocr_layout.reconstruct_blocks()` fonctionne tel quel.** La détection de colonnes, le
   regroupement en paragraphes et l'ordre de lecture reposent uniquement sur les coordonnées — elles
   restent disponibles. Aucun CV à deux colonnes n'est cassé.
3. **`field_evidence` est préservé.** L'ancrage `block_id` + `bbox`, sa validation contre le document
   (`_validated_evidence()`) et son affichage dans `ImportSummary` continuent de fonctionner.
4. **Aucun risque d'invention par le moteur.** PP-OCRv5 n'a pas de décodeur autorégressif libre : il
   reconnaît, il n'écrit pas. C'est aligné avec la règle « ne jamais inventer », contrairement à un
   modèle génératif de type Donut.
5. **Empreinte mémoire nettement plus faible.** Les modèles *mobile* se comptent en dizaines de Mo, et
   `paddlepaddle` CPU remplace `torch`+`torchvision` (plusieurs centaines de Mo). Gain réel sur ce
   poste à 8 Go de RAM, et démarrage du runtime plus rapide.
6. **Confiance par ligne documentée**, comme aujourd'hui : `OcrBlock.ocr_confidence` (moyenne des
   lignes du bloc) garde son sens, ainsi que `LOW_CONFIDENCE_THRESHOLD` / 
   `UNCERTAIN_CONFIDENCE_THRESHOLD` dans `cv_import_service.py`.

### Points à vérifier **avant** de s'engager

Ces trois points sont bloquants et se vérifient en moins d'une demi-journée (§13, étape 2).

1. **Langue : le français avec ses accents.** Le modèle de reconnaissance PP-OCRv5 par défaut cible
   le chinois / l'anglais / le japonais. Pour un CV français il faut le modèle de reconnaissance
   **latin** de la famille PP-OCRv5 (`latin_PP-OCRv5_mobile_rec`, ou son équivalent PP-OCRv3 si la
   déclinaison v5 n'est pas publiée dans la version installée). Remplace le `languages: [fr, en]`
   d'EasyOCR. **Vérifier sur des CV français réels que `é è ê à ç ô û` ne sont pas perdus** — c'est le
   critère d'acceptation n°1, un accent perdu corrompt un nom propre et donc le champ mappé.
2. **Roues Windows / Python 3.9.** `ocr-runtime/.venv` est en **Python 3.9.13**. PP-OCRv5 exige
   `paddleocr` 3.x, donc `paddlepaddle` 3.x. Historique de ce dépôt : `backend/venv` contient encore
   `paddleocr 2.9.1` + `paddlepaddle 3.0.0`, la dernière paire connue comme fonctionnelle sur cette
   configuration ; mais `ocr-runtime/.cache/paddlex` prouve qu'un Paddle 3.x plus récent a déjà été
   installé et exécuté ici. **Installer d'abord dans un venv jetable et vérifier l'import + une
   inférence réelle**, avant de toucher `requirements.txt`.
3. **Retour à une pile dont le projet avait migré.** L'ancien pipeline était **PaddleOCR-VL servi via
   PaddleX serving** — un pipeline *document-parsing* lourd. PP-OCRv5 Mobile n'est pas la même chose :
   modèles légers, appelés directement via la classe `PaddleOCR`, **sans couche PaddleX serving**. La
   raison de la migration précédente (lourdeur, complexité de service) ne s'applique donc pas — mais
   il faut le dire explicitement dans le README du runtime pour qu'une session future ne « corrige »
   pas ce choix par méprise.

### Règle à ne pas enfreindre

Ne **jamais** réintroduire `paddleocr` / `paddlepaddle` dans `backend/requirements.txt`. Le backend
parle à l'OCR par HTTP et n'a aucune raison d'importer un moteur d'inférence. Ces paquets
n'appartiennent qu'à `ocr-runtime/requirements.txt`.

**Nettoyage adjacent** (hors périmètre strict, mais à signaler) : `backend/venv/Lib/site-packages`
contient encore `paddleocr 2.9.1` et `paddlepaddle 3.0.0` installés, alors que plus aucune ligne de
`backend/requirements.txt` ne les référence. Ce sont des résidus morts de l'ère « OCR dans le
backend » : plusieurs centaines de Mo inutiles, et un risque qu'un `import paddle` accidentel
fonctionne en local mais casse ailleurs.

---

## 5. Architecture cible

```
frontend/app/cv/import/page.tsx
  └─ ImportDropzone  (validation client : PNG/JPG/JPEG/PDF, ≤ 10 Mo, DOCX refusé)
        │ POST /api/cv/import (multipart, timeout 420 s)
        ▼
backend/app/api/routers/cv_import.py       ← run_in_threadpool, mapping erreurs → HTTP
        ▼
backend/app/services/cv_import_service.py
   1. taille / type déclaré / magic bytes / non vide
   2. PDF : pypdf ouvre + compte les pages (garde OCR_MAX_PAGES) — jamais de DOCX
   3. appel OCR                                  ─────────┐
   4. ai_service.parse_cv_text(raw_text)                  │
   5. normalisation + anti-invention + field_evidence     │
   6. CvImportDraft                                       │
        ▼                                                 │
frontend/utils/cvImportMapping.ts → cvService.create()    │
   + replaceExperiences / replaceEducation / …            │
        ▼                                                 │
/dashboard/{id}?section=review  (vérification utilisateur)│
                                                          │
backend/app/services/ocr_service.py  ◄────────────────────┘
   client HTTP + ocr_layout.reconstruct_blocks()
   → OcrDocument / OcrPage / OcrBlock            [INCHANGÉ]
        │ POST /ocr  {file: base64, fileType: 0|1, correctOrientation}
        ▼
ocr-runtime/server.py   (processus isolé, 1 slot d'inférence)
   PDF  → preprocessing.rasterize_pdf() 200 DPI → [page RGB]
   IMG  → preprocessing.decode_image()          → [page RGB]
   page → preprocessing.preprocess() (upscale / deskew / CLAHE conditionnels)
   page → PP-OCRv5_mobile_det + latin_PP-OCRv5_mobile_rec
        → {pageNumber, width, height, lines:[{text, confidence, bbox}]}   [MÊME FORME]
```

Seule la boîte du bas change. Tout ce qui est au-dessus est déjà écrit et testé.

---

## 6. Fichiers à créer / modifier

### Runtime OCR — le cœur du changement

| Fichier | Action |
|---|---|
| `ocr-runtime/server.py` | **modifier** — remplacer l'instance `easyocr.Reader` par une instance `PaddleOCR` unique chargée au démarrage ; réécrire `_run_ocr()` (polygone → bbox min/max, texte, score) ; `engine: "PP-OCRv5-mobile"` et version dans `/health` et la réponse |
| `ocr-runtime/runtime_config.yaml` | **modifier** — `det_model_name`, `rec_model_name`, `lang`, `use_textline_orientation`, seuils de détection ; retirer les réglages EasyOCR (`decoder`, `text_threshold`, `low_text`, `link_threshold`, `canvas_size`, `mag_ratio`, `contrast_ths`, `adjust_contrast`) ; **conserver** `max_pages` et `gpu: false` |
| `ocr-runtime/requirements.txt` | **modifier** — `paddlepaddle` (roue CPU) + `paddleocr` 3.x épinglés ; **retirer** `torch`, `torchvision`, `easyocr` et l'`--extra-index-url` PyTorch si EasyOCR n'est pas conservé en secours |
| `ocr-runtime/download_models.py` / `.ps1` | **modifier** — pré-télécharger les modèles det/rec dans `.cache/`, pour un démarrage hors ligne |
| `ocr-runtime/setup.ps1`, `start.ps1`, `warmup.ps1`, `smoke_test.py` | **modifier** — moteur, warm-up d'une première inférence, assertions du smoke test |
| `ocr-runtime/README.md` | **modifier** — moteur, modèles choisis, empreinte mémoire et latence **mesurées**, et la note du §4.3 (pourquoi ce retour à Paddle n'est pas un retour à PaddleOCR-VL/PaddleX) |
| `ocr-runtime/preprocessing.py` | **inchangé** — rasterisation PDF et prétraitement conditionnel restent valables. Option à évaluer seulement après mesure : déléguer le redressement à `use_textline_orientation` de Paddle plutôt qu'au deskew OpenCV. Ne pas cumuler les deux à l'aveugle. |

### Backend — surface minimale

| Fichier | Action |
|---|---|
| `backend/app/services/ocr_service.py` | **modifier** — `_ENGINE_NAME`, `_ENGINE_VERSION_FALLBACK`, et les commentaires qui décrivent EasyOCR. **Aucun changement de logique** : le parsing des lignes et l'appel à `ocr_layout` restent identiques |
| `backend/app/services/ocr_layout.py` | **inchangé** — seul le commentaire d'en-tête citant EasyOCR est à corriger |
| `backend/app/services/cv_import_service.py` | **modifier** — suppression complète du DOCX (§3.1) + docstring du module. Rien d'autre |
| `backend/app/api/routers/cv_import.py` | **modifier** — messages d'erreur sans DOCX |
| `backend/.env.example` | **modifier** — nettoyer les `OCR_*` hérités de PaddleX qui n'existent plus dans `config.py` (`OCR_USE_IMAGE_UNWARPING`, `OCR_USE_LAYOUT_DETECTION`, `OCR_FORMAT_BLOCK_CONTENT`, `OCR_MERGE_LAYOUT_BLOCKS`) et le commentaire « PaddleOCR-VL 1.6 » devenu faux |
| `backend/app/core/config.py` | **inchangé** — `OCR_SERVICE_URL`, timeouts, `OCR_MAX_CONCURRENCY`, `OCR_MAX_PAGES`, `OCR_USE_DOC_ORIENTATION_CLASSIFY` gardent tout leur sens |
| `backend/app/services/ai/prompts.py` | **inchangé** — `_OCR_CONFUSION_PAIRS` (`0/O`, `1/l/I`, `rn/m`…) décrit exactement les confusions d'un OCR caractère par caractère ; c'est adapté à PP-OCRv5 |

### Frontend

| Fichier | Action |
|---|---|
| `frontend/components/cv-import/ImportDropzone.tsx` | **modifier** — formats acceptés, message d'erreur explicite pour Word |
| `frontend/app/cv/import/page.tsx` | **modifier** — texte de description |
| `frontend/utils/cvImportMapping.ts`, `frontend/types/cvImport.ts` | **inchangés** — le contrat `CvImportDraft` ne bouge pas |

---

## 7. Mapping vers le modèle existant — ne pas créer de second modèle

Le contrat est déjà défini et **ne doit pas être dupliqué** :

`CvImportDraft` (backend) ≡ `CvImportDraft` (`frontend/types/cvImport.ts`) → `cvImportMapping.ts` →
schémas `backend/app/schemas/cv.py` via `cvService.update` + `replace*`.

Champs déjà couverts par `CvImportPersonalInfo` : `first_name`, `last_name`, `full_name`, `headline`,
`email`, `phone`, `birth_date`, `age`, `address`, `postal_code`, `city`, `region`, `country`,
`nationality`, `driving_license`, `website_url`, `portfolio_url`, `linkedin_url`, `github_url`,
`other_links`. Expériences, formations, compétences (avec catégorie/niveau), langues, certifications,
projets et sections libres ont chacun leur schéma. **Aucun champ demandé ne manque** : ne pas en
ajouter sans besoin réel.

Cas de la **photo** : non extraite aujourd'hui. `cv_photo_service.py` existe pour la photo de profil.
Hors périmètre sauf demande explicite — si elle est ajoutée, passer par ce service, pas par le
brouillon d'import.

---

## 8. Normalisation (déjà implémentée — à préserver)

- espaces et ponctuation nettoyés, accents/UTF-8 préservés (`unicodedata`) ;
- e-mails validés (`email-validator`) — un e-mail invalide est écarté, pas corrigé ;
- téléphones via `phonenumbers`, **indicatif conservé** ;
- dates normalisées en `YYYY`, `YYYY-MM`, `YYYY-MM-DD` avec une `date_precision` explicite plutôt
  qu'une date inventée ;
- « Présent / Actuellement / En cours » → `is_current = true`, `end_date = null` ;
- URL sans schéma complétées en `https://` (piège déjà connu et traité) ;
- ordre chronologique des expériences et formations préservé ;
- `years_experience` recalculé depuis les périodes, avec avertissement en cas de contradiction.

Ne jamais modifier le sens du contenu original.

---

## 9. Règles d'extraction

- Donnée absente ⇒ `null` / `""` / `[]` selon le schéma. Jamais de valeur plausible inventée.
- Ne pas déduire une ville depuis une entreprise, un niveau depuis la seule mention d'une langue, une
  date de fin absente, ou un intitulé de poste qui n'apparaît pas.
- Deux postes dans la même entreprise restent **deux expériences distinctes**.
- Une description à plusieurs responsabilités est découpée en `missions` / `achievements` lisibles, pas
  laissée en bloc OCR brut.
- Multipage : en-têtes et coordonnées répétés en tête de chaque page sont dédupliqués ; une section
  coupée entre deux pages est fusionnée ; une page n'est jamais traitée comme un CV indépendant.

---

## 10. Gestion des erreurs

Mapping en place à conserver (`routers/cv_import.py`) :

| Cas | Exception | HTTP |
|---|---|---|
| Format non supporté / signature incohérente / **DOC ou DOCX** | `UnsupportedFileTypeError` | 422 |
| Fichier trop volumineux (> 10 Mo) | `FileTooLargeError` | 413 |
| Fichier vide, aucun texte exploitable | `EmptyExtractionError` | 422 |
| PDF/image corrompu, illisible | `CorruptedFileError` | 422 |
| Trop de pages (> `OCR_MAX_PAGES`) | `TooManyPagesError` | 422 |
| Timeout OCR | `OcrTimeoutError` | 504 |
| Runtime OCR saturé | `OcrBusyError` | 503 + `Retry-After` |
| Runtime OCR indisponible / échec du moteur | `OcrUnavailableError` | 503 |
| IA indisponible / réponse tronquée ou invalide | — | 200 + `ai_structured: false` + texte brut |

À ajouter lors du portage : **une page en échec ne fait pas perdre les autres**. Aujourd'hui la boucle
de `server.py` est tout-ou-rien ; l'entourer d'un `try/except` par page, renvoyer les pages réussies
avec un compteur d'échecs, et remonter un avertissement dans `CvImportDraft.warnings` (« la page N n'a
pas pu être analysée »). Échec **total** seulement si aucune page n'aboutit.

Ne jamais recopier un message d'exception brut vers le client ni dans les journaux : il peut contenir
un fragment du CV (règle déjà appliquée partout dans ce code).

---

## 11. Sécurité

Le contenu extrait est une **donnée utilisateur non fiable** : jamais exécutée, jamais interprétée
comme une instruction.

Déjà en place, à conserver : magic bytes vérifiés contre le type déclaré, taille et nombre de pages
bornés, fichier jamais écrit sur disque, nom de fichier jamais utilisé comme chemin, `base64` validé
côté runtime, journalisation sans contenu, un seul slot d'inférence.

À surveiller lors du portage : PaddleOCR écrit volontiers des fichiers de sortie et télécharge des
modèles à la volée. Fixer explicitement le répertoire de modèles sous `ocr-runtime/.cache/`, désactiver
toute écriture de résultat sur disque, et ne jamais lui passer un chemin dérivé du nom de fichier
utilisateur — l'inférence se fait sur un tableau NumPy en mémoire, comme aujourd'hui.

---

## 12. Tests

| Fichier | Action |
|---|---|
| `backend/tests/test_cv_import.py` | **modifier** — remplacer les cas DOCX par des cas de **rejet** DOCX (extension, MIME OOXML, `.doc`, et un ZIP renommé `.pdf`) |
| `backend/tests/test_cv_import_enriched.py` | **modifier** — retirer ce qui dépend de l'extraction DOCX |
| `backend/tests/test_ocr_service.py` | **modifier** — mise à jour du nom de moteur et de la version attendus ; ajouter le cas « page en échec parmi plusieurs » |
| `backend/tests/test_easyocr_integration.py` | **renommer** en `test_ppocr_integration.py`, marqueur et variable d'environnement associés ; réutiliser `fixtures/cv_corpus/` |
| `backend/tests/test_ocr_layout.py` | **inchangé** — c'est le test qui garantit que la reconstruction de colonnes survit au changement de moteur |
| `frontend/components/cv-import/*.test.tsx` | **créer** — le dropzone refuse un `.docx` avec le bon message et accepte PDF/PNG/JPG |
| `frontend/utils/cvImportMapping.test.ts` | **inchangé** (le contrat ne bouge pas) |

Ajouter un test spécifique **accents français** dans le smoke test du runtime : un CV du corpus
contenant `é/è/ê/à/ç` doit ressortir avec ses accents intacts (voir §4, point de vérification n°1).

Tests unitaires du moteur : mocker l'appel `PaddleOCR.predict` (ne jamais charger les modèles réels en
test unitaire) et couvrir la sortie vide, la ligne sans texte, le polygone dégénéré.

---

## 13. Ordre d'implémentation proposé

1. **Retrait du DOCX** (backend + frontend + tests + README) — indépendant du moteur OCR, testable
   seul, livrable immédiatement.
2. **Vérification d'installation, dans un venv jetable** : `paddlepaddle` CPU + `paddleocr` 3.x sur
   Python 3.9.13 / Windows, puis une inférence réelle avec les modèles mobile det/rec latins sur 3–4
   CV de `backend/tests/fixtures/cv_corpus/`. Mesurer **latence par page**, **pic mémoire** et
   **restitution des accents**, et comparer le texte à celui d'EasyOCR. **Sans ce résultat, ne pas
   engager la suite** — les trois points de vérification du §4 s'y jouent.
3. Portage de `ocr-runtime/server.py` + `runtime_config.yaml` + `requirements.txt`, chargement unique
   au démarrage, warm-up.
4. Mise à jour des scripts (`setup.ps1`, `start.ps1`, `warmup.ps1`, `smoke_test.py`) et de
   `download_models.py` pour un démarrage hors ligne.
5. Retouche cosmétique de `ocr_service.py` (nom/version du moteur, commentaires) — la logique ne bouge
   pas.
6. Tolérance aux échecs par page + avertissements remontés à l'utilisateur.
7. Tests, puis vérification sur le **serveur réellement lancé** (pas seulement `pytest`/`tsc`) : le
   runtime OCR est un processus séparé, un ancien processus EasyOCR encore vivant donnerait une
   fausse validation.

---

## 14. Contraintes non négociables

- PaddleOCR **PP-OCRv5 Mobile** est le moteur OCR, dans `ocr-runtime/` uniquement — jamais dans le
  backend.
- PNG / JPG / JPEG → OCR direct, aucune conversion inutile.
- PDF → PNG/JPEG (PyMuPDF, 200 DPI) → OCR, **toutes** les pages, dans l'ordre.
- `.doc` et `.docx` rejetés explicitement à l'import ; aucune conversion vers Word nulle part dans le
  pipeline (l'export DOCX, lui, reste inchangé).
- L'OCR n'est jamais le résultat final : structuration sémantique obligatoire ensuite.
- Les données extraites préremplissent le **modèle CV existant** — pas de second modèle concurrent.
- Aucune information inventée.
- L'utilisateur vérifie et corrige avant tout enregistrement définitif.
- Pas de refactoring hors périmètre ; conventions du projet conservées (docstrings et commentaires en
  français expliquant le *pourquoi*, journalisation sans données personnelles).
- Avant toute modification importante, vérifier le comportement actuel pour ne pas le casser.
