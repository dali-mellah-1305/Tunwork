# Audit et correctifs du pipeline d'extraction de CV (OCR, LLM, MongoDB)

Date : 2026-10-28. Machine de mesure : i7-13620H (10 cœurs / 16 threads), 32 Go, CPU (RTX 5060 mesurée à titre de comparaison).

## 1. Pipeline réel (avant) vs attendu

**Attendu** : upload → routeur de format → (extraction directe | prétraitement + OCR) → texte normalisé (ordre de lecture, colonnes) → un appel LLM → validation Pydantic → MongoDB, en < 2 min sur CPU.

**Réel avant correctifs** :

```
POST /api/cv/import (synchrone, jusqu'à 870 s côté client)
  ├─ DOCX ──────────────► python-docx ───────────────────────────────┐
  ├─ DOC ───────────────► 422 refusé                                 │
  ├─ PDF (natif OU scanné) ─► runtime PaddleOCR-VL-1.5 (toutes pages) │
  │                           repli pypdf seulement si panne          │
  └─ JPG/PNG ───────────► runtime PaddleOCR-VL-1.5                    │
                                                                      ▼
                     LLM Gemini (sans schéma, 8192 tokens, réflexion par défaut)
                                                                      ▼
                     Pydantic (aucune relance) → brouillon renvoyé au front
                     → le front écrit le CV dans MongoDB après relecture
```

**Après** :

```
POST /api/cv/import/jobs → 202 {job_id}   (contrôles taille/type/signature synchrones)
  └─ pool de threads (hors boucle async), échéance globale 120 s
       ├─ DOCX : python-docx            ├─ DOC : piece table (legacy_doc.py)
       ├─ PDF : PyMuPDF page par page → pages texte = natif + colonnes (ocr_layout)
       │                                 pages image = OCR (sous-PDF des seules pages image)
       └─ JPG/JPEG/PNG : OCR
            OCR = runtime PP-OCRv5 CPU (modèles chargés 1 fois, 3 pages en parallèle)
            → lignes positionnées → ordre de lecture + colonnes (ocr_layout)
       → 1 appel LLM (schéma JSON imposé, reasoning_effort=low, délai borné)
         + 1 seule relance si validation Pydantic/JSON échoue
       → résultat JSON + durées par étape dans MongoDB (cv_import_jobs, TTL 24 h)
GET /api/cv/import/jobs/{job_id} → queued | running | done (brouillon) | error (statut + message)
```

## 2. Problèmes trouvés

Lignes « avant » = code d'origine ; « après » = emplacement du correctif.

| # | Fichier:ligne | Gravité | Cause | Correctif |
|---|---|---|---|---|
| 1 | `ocr-runtime/pipeline.py:6` (avant) | **Bloquant** | Moteur PaddleOCR-VL-1.5 (VLM 0,9 Md) : **644 s/page mesurés sur CPU**, 56 s/page sur GPU. Objectif < 2 min impossible. | Moteur `pp-ocr` (PP-OCRv5 mobile det + latin rec) par défaut, VL-1.5 conservé en option (`pipeline.py`, `runtime_config.yaml:6`). Décision validée par vous. |
| 2 | `ocr-runtime/runtime_config.yaml:2`, `start.ps1:15` (avant) | **Bloquant** (cible) | `device: gpu:0` et `.venv-gpu` choisi d'office : contredit « CPU sans GPU par défaut ». | `device: cpu` ; `start.ps1` choisit le venv selon `device`. |
| 3 | `backend/app/services/cv_import_service.py:256` (avant) → `:313` | **Bloquant / perf** | Tous les PDF, natifs compris, passaient par l'OCR (texte natif seulement en repli de panne). Mesure : PDF natif 2 pages → timeout OCR à 420 s. | Routage page par page PyMuPDF (`_page_needs_ocr` `:254`) : seules les pages sans couche texte exploitable partent à l'OCR, envoyées seules dans un sous-PDF puis renumérotées. |
| 4 | `cv_import_service.py:188` (avant) → `:433`, `services/legacy_doc.py` | **Bloquant** | `.doc` refusé (422). | Lecture native via la piece table [MS-DOC] (`olefile`), sans binaire externe. Chiffré / Word 6-95 → 422 actionnable. |
| 5 | `ai/service.py:26` (avant) → `:29`, `:473` | **Bloquant** (qualité) | Gemini « thinking » : les tokens de réflexion s'imputent sur `max_tokens=8192` → `finish_reason=length` sur un CV de 2 pages, avec les deux modèles (50 s + 44 s) → brouillon non structuré. | `reasoning_effort=low` (configurable `GEMINI_PARSE_REASONING_EFFORT`), `max_tokens` 16384. |
| 6 | `ai/service.py:436` (avant) → `:473`, `prompts.py:257` | Qualité | Pas de schéma imposé. Sonde réelle : sans schéma, `field_evidence` revient au mauvais format (`{"$.name": "p1:b01"}`) → valeurs effacées en aval. | `response_format: json_schema` (`PARSE_CV_RESPONSE_SCHEMA`), support vérifié sur l'API Gemini. |
| 7 | `cv_import_service.py:1362` (avant) → `:1438` | Qualité | Une seule valeur hors contrat (ex. texte > 150 car.) faisait perdre toute la structuration, sans relance. | Une seule relance avec les erreurs Pydantic (emplacements + règles, jamais les valeurs) ; JSON invalide traité pareil. |
| 8 | `ai/prompts.py:211` (avant) → `:212` | Qualité | Schéma du prompt : `experiences.start_date` absent (seule `start_date_precision` y figurait). | Champ ajouté. |
| 9 | `ocr-runtime/server.py:55` + VL non interruptible | **Bloquant** (charge) | Une inférence VL de 10 min occupe l'unique slot : mesuré, **tous les imports suivants échouent en « occupé »**. | Moteur rapide + deadline ; côté jobs, attente du slot dans la limite du budget (`ocr_service.py:434`) au lieu d'un 503 immédiat. |
| 10 | `api/routers/cv_import.py:121` (avant) → `:266`, `:324` | Perf / UX | Requête HTTP synchrone tenue jusqu'à 870 s (`apiClient.ts`, `proxyTimeout` 900 s). Pas de `job_id`. NB : la boucle async n'était **pas** bloquée (`run_in_threadpool`). | `POST /cv/import/jobs` (202 + `job_id`), `GET /cv/import/jobs/{id}`, pool `CV_IMPORT_WORKERS`. Frontend : polling (`services/cv.ts`). Route synchrone conservée. |
| 11 | `core/config.py:154-156` (avant) | Perf | Aucun budget global : OCR jusqu'à 660 s + LLM 170 s. | `CV_IMPORT_TIMEOUT_SECONDS=120` (`pipeline_timing.py`) : OCR et LLM bornés par le temps restant ; statut `error` / `reason: timeout` explicite (y compris si le worker reste bloqué). |
| 12 | `ai/service.py:246` (avant) → `:257` | Perf | Sur 503 « high demand », la chaîne réessayait le **même modèle** avec chaque clé (3-9 s perdues à chaque fois). | Panne de modèle (5xx, timeout, limite de tokens, réponse vide) → modèle suivant ; panne de clé (429, 401/403) → clé suivante. |
| 13 | `ocr-runtime/preprocessing.py:150` (avant) | Perf | Seul l'agrandissement existait ; une photo 4000 px partait telle quelle. | `_fit_dimensions` : borne haute 3000 px (INTER_AREA). |
| 14 | `ocr-runtime/server.py` (avant) | Perf | Pages traitées en séquence. | `page_workers: 3`, `cpu_threads: 4` (mesuré : 3 pages 46 s → 30 s). |
| 15 | Aucun chronométrage par étape | Observabilité | Logs partiels, résolution `time.monotonic` ~15 ms sous Windows. | `pipeline_timing.py` (perf_counter) + `timings` renvoyés par le runtime ; résumé `cv_import timings ...` par import, stocké dans le job. |
| 16 | Colonnes des PDF natifs | Qualité | En repli pypdf, aucun ordre de lecture ; en VL, natif. | Pages natives et lignes PP-OCR passent par `ocr_layout.reconstruct_blocks` (colonne latérale lue entièrement avant le corps — testé). |
| 17 | `ocr-runtime/smoke_test.py`, `tests/test_paddleocr_integration.py` | Qualité | Supposaient le contrat VL (`blocks`, confiance nulle). | Acceptent `lines` (PP-OCR) ou `blocks` (VL). |

**Vérifié, conforme** : modèle OCR chargé une seule fois au démarrage (pool d'instances créé à l'import de `server.py`) ; DPI de rendu 200 ; la route async ne bloque pas la boucle ; un seul appel LLM logique (la chaîne ne bascule qu'en cas d'échec) ; MKLDNN désactivé **à juste titre** (mesuré : `NotImplementedError ConvertPirAttribute2RuntimeAttribute` avec paddlepaddle 3.3.1, sur PP-OCRv5 et v6) ; API PaddleOCR 3.7 vérifiée dans le code installé (`PaddleOCR(...)`, `rec_texts/rec_scores/rec_boxes`, `doc_preprocessor_res.output_img`).

## 3. Mesures avant / après (CPU)

Fixtures : `backend/tests/fixtures/cv_formats/` (CV fictif, 2 pages, deux colonnes ; `generate.py`).

### Avant (VL-1.5 sur CPU, code d'origine)

| Format | Résultat | Total | Texte OK ? |
|---|---|---|---|
| PDF natif (2 p.) | Timeout OCR | 420 s (page 1 seule : 644 s d'OCR) | Non |
| PDF mixte (2 p.) | 503 « occupé » (runtime encore sur le fichier précédent) | — (≥ 1 288 s extrapolé) | Non |
| PDF scanné (2 p.) | 503 « occupé » | — (≥ 1 288 s extrapolé) | Non |
| DOCX | Texte 0,1 s ; LLM 106 s puis échec (`finish_reason=length` ×2, 503) | 106 s | Texte oui, JSON non |
| DOC | 422 refusé | 0 s | Non |
| JPG / JPEG / PNG | 503 « occupé » | — (~644 s extrapolé) | Non |

### Après (PP-OCRv5 CPU, jobs, 2e passage, vrai Gemini et vrai MongoDB) — ms

| Format | routeur | texte natif | rendu PDF | prétrait. | OCR | normalis. | LLM | MongoDB | **Total** | Texte OK ? |
|---|---|---|---|---|---|---|---|---|---|---|
| PDF natif (2 p.) | 0 | 6 | 0 | 0 | **0** | 14 | 45 408 | 2 | **46,0 s** | Oui (7/7) |
| PDF mixte (2 p.) | 0 | 4 | 62 | 47 | 7 661 | 0 | 11 613¹ | 1 | **19,4 s** | Oui (7/7) |
| PDF scanné (2 p.) | 0 | 1 | 141 | 93 | 19 996 | 16 | 33 455 | 1 | **53,7 s** | Oui (7/7) |
| DOCX | 0 | 10 | 0 | 0 | 0 | 3 | 42 180 | 2 | **42,2 s** | Oui (7/7) |
| DOC | 0 | 2 | 0 | 0 | 0 | 6 | 43 387 | 5 | **43,4 s** | Oui (7/7) |
| JPG (photo inclinée) | 18 | 0 | 0 | 61 | 11 265 | 14 | 10 856 | 1 | **22,2 s** | Oui (4/4 p. 1)² |
| JPEG (scan) | 0 | 0 | 31 | 46 | 12 663 | 12 | 14 174 | 1 | **26,9 s** | Oui (4/4 p. 1)² |
| PNG (capture) | 0 | 0 | 16 | 46 | 13 569 | 10 | 29 567 | 1 | **43,2 s** | Oui (4/4 p. 1)² |

¹ Gemini indisponible sur les 3 modèles (429/503) : brouillon dégradé (texte seul + avertissement), conformément au comportement existant.
² Les images ne contiennent que la page 1 ; les 3 ancres manquantes sont en page 2.

Sur 3 passages (2 scripts + test pytest réel), **tous les formats aboutissent sous 120 s : de 14 s à 111 s**. L'OCR est stable (7 à 20 s par document) ; **la variance vient entièrement de Gemini** (10 s quand il répond du premier coup, jusqu'à 100 s quand toutes les clés renvoient 429 et que le dernier modèle atteint son timeout de 90 s).

## 4. Tests

- `backend/tests/test_cv_import_pipeline.py` : un test par format (8, sur les vraies fixtures, OCR simulé), jobs (202, isolement par utilisateur, erreurs, timeout, budget), budget OCR, schéma imposé, relance unique ; **`test_pipeline_real_runtime_under_two_minutes`** (opt-in `RUN_PIPELINE_INTEGRATION=1`, runtime + Gemini réels, 8 formats, total < 120 s) : **8/8 réussis**.
- Réécrits car ils encodaient l'ancienne politique « tout PDF en OCR » (simulaient `pypdf.PdfReader`) : 9 tests de `test_ocr_service.py`, 2 de `test_cv_import.py` ; `test_ocr_vl_runtime.py` (adaptateur VL), `ImportDropzone.test.tsx` (`.doc` désormais accepté).
- Résultats : backend **761 réussis**, 13 ignorés (intégration opt-in) ; runtime OCR **40 réussis** ; frontend **198 réussis**, `tsc --noEmit` sans erreur.

Commandes :
```
cd backend; venv\Scripts\python.exe -m pytest
cd ocr-runtime; .venv\Scripts\python.exe -m unittest discover -s tests
cd frontend; npx vitest run
# réel : runtime démarré, puis
$env:RUN_PIPELINE_INTEGRATION="1"; venv\Scripts\python.exe -m pytest tests/test_cv_import_pipeline.py -k real_runtime -s
```

## 5. Mise à jour du 2026-11-01 : OCR par vision Gemini

**Erreur signalée** : « La reconnaissance de texte (OCR) a dépassé le délai autorisé ». Job réel : échec à 121 s sur l'étape OCR. **Cause** : PP-OCRv5 sur CPU coûte 0,5 à 1 s **par ligne** (133 lignes = 68 s machine au repos) ; mes premières fixtures (41 lignes/page) sous-estimaient les vrais CV denses.

**Correctifs** :

| # | Fichier | Gravité | Cause | Correctif |
|---|---|---|---|---|
| 18 | `services/vision_ocr.py` (nouveau), `cv_import_service.py::_recognize` | **Bloquant** | OCR local trop lent sur CV dense | Vision Gemini en moteur principal (une requête par page, en parallèle, schéma JSON, 30 s/appel, 45 s au total), PP-OCRv5 en repli automatique (429, 5xx, timeout, résultat vide). Mêmes blocs `pN:bNN` : l'aval ne change pas. |
| 19 | `cv_import_service.py::_validated_evidence`, `_supporting_block` | **Bloquant** (qualité) | Intermittent : le LLM n'envoie que 13 preuves pour 63 valeurs justes, et le filet efface les 50 autres (0 expérience sur un CV qui en a 3). | Valeur sans preuve conservée si elle figure **réellement** dans un bloc source (accents/casse ignorés, arabe géré, dates « Mars 2022 » = `2022-03`, téléphone/URL reformatés) ; sinon toujours effacée. Preuve explicitement rejetée : jamais récupérée. |
| 20 | `cv_import_service.py::_textbox_text` | Qualité | Zones de texte des modèles Word absentes de `python-docx` : texte perdu sans avertissement. | Extraites une seule fois (repli VML ignoré). |
| 21 | `cv_import_service.py::_docx_images_as_pdf` | **Bloquant** | DOCX réduit à des images collées : « fichier vide ». | Grandes images envoyées à l'OCR ; logos et petites photos exclus. |
| 22 | `ai/client.py`, `main.py` | Perf | Clients Gemini (un contexte TLS par clé) et imports du SDK créés dans la 1re requête, sur la boucle async : 1er upload à 10,8 s. | Client HTTP partagé, préchauffage au démarrage : 1er upload à 0,01 s. |
| 23 | `core/config.py` (`GEMINI_PARSE_TIMEOUT_SECONDS=60`) | Perf | Un modèle de repli bloqué consommait 90 s du budget de 120 s. | Délai dédié à la structuration. |
| 24 | `frontend/app/cv/import/page.tsx` | Exactitude | L'avis de confidentialité omettait l'envoi d'images au fournisseur et la conservation 24 h ; DOC absent de la liste. | Texte corrigé. |

**Mesures (vrais Gemini et runtime, parcours du job)** — s :

| Format | OCR local seul | OCR vision | Total |
|---|---|---|---|
| PDF natif / DOCX | 0 | 0 | 58,7 / 18,2 |
| DOC | 0 | 0 | 112,8 ¹ |
| PDF mixte (1 page OCR) | 7 | 6,4 | 30,7 |
| PDF scanné (2 p.) | 19 | 5,0 | 31,5 |
| JPG / JPEG / PNG (41 lignes) | 11 à 14 | 4,4 à 7,0 | 19,7 à 21,5 |
| **PNG dense (133 lignes)** | **68** | **12 à 23** | **34 à 71** |

¹ Gemini : 503 sur 2 modèles puis timeout de 60 s sur le 3e ; c'est le pire cas observé. Repli réel observé sur `cv_mixte.pdf` : vision en échec (429/503), PP-OCRv5 prend le relais, résultat complet en 76 s.

Après le correctif n° 19, revérifiés en réel : `cv_scan.jpeg`, `cv_mixte.pdf`, `cv_dense.png` (test pytest), puis `cv_dense.png`, `cv_scanne.pdf`, `cv_photo.jpg` (HTTP réel, instance isolée) : tous structurés, sans perte. Les 3 autres formats n'ont pas été rejoués après ce correctif, pour ménager le quota (le DOCX et le DOC ne sont pas concernés : pas de contrôle de preuves sans document OCR).

## 5 bis. Extraction de la photo du candidat (2026-11-01)

`services/cv_photo_extraction.py` trouve la photo d'identité et la propose dans le récapitulatif d'import ; elle n'est enregistrée (`POST /cv/{id}/photo`) que si le candidat continue en gardant la case cochée. Une panne d'extraction ne fait jamais échouer l'import.

| Source | Méthode | Envoi à Google |
|---|---|---|
| Page lue par la vision (scan, photo, capture) | Boîte `photo_box` renvoyée dans l'appel OCR, validée (surface, format) | Aucun envoi supplémentaire : la page part déjà pour l'OCR |
| PDF natif, DOCX, DOC | Images intégrées, gardées seulement si OpenCV y détecte un visage (écarte logos, icônes, QR codes) | Aucun |
| Page image lue par le moteur local (repli) | Recadrage autour du visage détecté | Aucun |

**Mesures** : boîte Gemini au pixel près sur la page de test (ligne 1335-1693 pour 1333-1694 réels), correcte sur pages inclinées, `null` sur une page sans photo. Détection locale sur pages entières : 15 photos sur 16, aucun faux positif sur 7 cas négatifs. L'étape coûte 15 à 22 ms par vision, environ 120 ms en local. Portraits de mesure : 2 portraits officiels du domaine public, gardés hors du dépôt ; les tests utilisent un visage dessiné, reconnu par le vrai détecteur.

**Limites** : pas de photo si la détection locale échoue sur une image intégrée (profil, illustration, photo très inclinée) ; PDF : 2 premières pages seulement ; `.doc` : JPEG et PNG uniquement (pas EMF/WMF) ; mesuré sur peu de portraits, pas sur de vrais CV variés.

## 6. Reste à améliorer

1. **Gemini reste l'étape dominante et le principal risque pour les 2 min** : 429 sur plusieurs clés (dont la plus récente) et surcharge 503 pendant les mesures. Pistes : quota payant ; alléger la sortie (une preuve par valeur double presque le volume de tokens, et le contrôle côté serveur rend ces preuves moins indispensables).
2. **Confidentialité** : les images des pages scannées (photo d'identité comprise) partent désormais chez Google. Vérifier les conditions de l'offre utilisée et, au besoin, `OCR_VISION_ENABLED=false` (moteur local seul).
3. **OCR local (repli)** : 0,5 à 1 s par ligne sans oneDNN. Gains possibles via paddlepaddle 3.2.x ou ONNX Runtime — changement de dépendances à décider.
4. Si une page échoue en vision, tout le document repasse par le moteur local (les pages déjà lues ne sont pas réutilisées).
5. La progression affichée par le frontend reste simulée ; le statut `running` pourrait exposer l'étape courante.
6. `.doc` Word 6/95 ou chiffré : refusé avec un message de conversion. Un `.doc` réduit à des images reste vu comme vide.
7. La route synchrone `POST /api/cv/import` est conservée pour compatibilité ; à retirer quand plus aucun client ne l'utilise.
