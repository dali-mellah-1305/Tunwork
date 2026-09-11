"""Passe d'optimisation SEMANTIQUE du contenu d'un CV importe.

Regle : l'optimisation doit etre semantique AVANT d'etre graphique. Un CV
importe contient tres souvent, pour une meme experience, un paragraphe de
description PUIS une liste de puces qui redit la meme chose - une redondance
purement editoriale, heritee du document d'origine. La supprimer libere de la
hauteur sans rien retirer d'informatif, donc avant tout resserrement
d'espacement, toute reduction de police et tout zoom (voir fitLadder.ts cote
rendu).

Ce module est volontairement DETERMINISTE (aucun appel modele) :
- reproductible, gratuit, instantane - l'import est deja lent (OCR + appel de
  structuration), on n'y ajoute pas un aller-retour supplementaire ;
- surtout, il ne supprime que ce qu'il peut PROUVER redondant (une phrase
  quasi identique a une puce voisine), jamais sur un jugement de style. Aucune
  experience, formation, projet ni certification n'est supprime ici - seules
  des repetitions litterales le sont.

Il s'applique a l'import (cv_import_service), donc sur le brouillon que le
candidat relit avant enregistrement : rien ne disparait dans son dos.
"""

import re
import unicodedata
from typing import Iterable, List, Sequence, Tuple

# Mots vides ecartes de la comparaison : leur presence/absence ne dit rien de
# la redondance de deux formulations ("j'ai mis en place X" vs "Mise en
# place de X" partagent l'essentiel de leur contenu utile).
_STOPWORDS = frozenset(
    """
    a ai au aux avec avoir ce ces cet cette d dans de des du elle en et etait
    etaient ete etre eu il ils j je l la le les leur lors ma mais me mes mon
    ne nos notre nous on ou par pas pour qu que qui sa se ses son sur ta te
    tes toi ton tu un une vos votre vous y d l s n c m t
    """.split()
)

# Une phrase = fin de phrase ponctuee, ou passage a la ligne (les descriptions
# importees melangent souvent les deux).
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|\n+")
_WORD_RE = re.compile(r"[a-z0-9]+")

# Deux formulations sont tenues pour redondantes au-dela de ce recouvrement de
# leurs mots utiles. 0.7 est volontairement exigeant : en dessous, des phrases
# simplement proches par le vocabulaire metier ("developpement d'une API de
# paiement" / "developpement d'une API de facturation") seraient confondues.
_SIMILARITY_THRESHOLD = 0.7

# En dessous de ce nombre de mots utiles communs, le ratio n'est pas
# significatif : deux fragments de trois mots peuvent se recouvrir a 100% par
# hasard ("Support client", "Support client").  On exige donc AUSSI une
# matiere minimale avant de retirer quoi que ce soit.
_MIN_SHARED_TOKENS = 4


# Longueur du prefixe conserve pour comparer deux mots. Une redondance
# editoriale s'exprime presque toujours par une variation morphologique de la
# meme racine : "encadre" / "encadrement", "deploiement" / "deployer",
# "applicatif" / "applications". Comparer les mots entiers manquerait ces
# paires - c'est exactement le cas frequent qu'on cherche a detecter.
#
# Un vrai racinisateur francais (Snowball) serait plus fin mais ajouterait une
# dependance pour un gain marginal ICI : la troncature ne sert qu'a une
# comparaison, jamais a produire du texte, et elle est doublement bornee par
# le seuil de recouvrement et le minimum de mots communs.
_STEM_LENGTH = 5


def _content_tokens(text: str) -> frozenset:
    """Racines approchees des mots utiles : minuscules, sans accents, sans
    mots vides, tronquees a `_STEM_LENGTH`."""
    folded = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode("ascii").lower()
    return frozenset(
        word[:_STEM_LENGTH] for word in _WORD_RE.findall(folded) if word not in _STOPWORDS
    )


def _is_redundant(tokens: frozenset, others: Sequence[frozenset]) -> bool:
    """`tokens` redit-il l'un des fragments `others` ?"""
    if len(tokens) < _MIN_SHARED_TOKENS:
        return False
    for other in others:
        shared = tokens & other
        if len(shared) < _MIN_SHARED_TOKENS:
            continue
        union = tokens | other
        if union and len(shared) / len(union) >= _SIMILARITY_THRESHOLD:
            return True
        # Une phrase entierement CONTENUE dans une puce (ou l'inverse) est
        # redondante meme si l'autre ajoute du detail : le ratio de Jaccard
        # seul la manquerait des que la puce est nettement plus longue.
        if shared == tokens or shared == other:
            return True
    return False


def dedupe_bullets(bullets: Iterable[str]) -> List[str]:
    """Retire les puces qui redisent une puce precedente.

    L'ordre est conserve et la PREMIERE formulation est celle retenue :
    missions et realisations d'une meme experience se recouvrent souvent
    partiellement apres structuration automatique.
    """
    kept: List[str] = []
    kept_tokens: List[frozenset] = []
    for bullet in bullets:
        text = (bullet or "").strip()
        if not text:
            continue
        tokens = _content_tokens(text)
        if _is_redundant(tokens, kept_tokens):
            continue
        kept.append(text)
        kept_tokens.append(tokens)
    return kept


def condense_description(description: str, bullets: Sequence[str]) -> str:
    """Retire de `description` les phrases que `bullets` redit deja.

    Retourne une chaine vide si toute la description etait redondante : la
    liste de puces, plus lisible et plus compacte, porte alors deja
    l'integralite de l'information. Sans puces, la description est renvoyee
    telle quelle - il n'y a rien a comparer, et ce module ne resume jamais de
    son propre chef.
    """
    text = (description or "").strip()
    if not text or not bullets:
        return text

    bullet_tokens = [_content_tokens(bullet) for bullet in bullets if (bullet or "").strip()]
    if not bullet_tokens:
        return text

    kept = [
        sentence.strip()
        for sentence in _SENTENCE_SPLIT_RE.split(text)
        if sentence.strip() and not _is_redundant(_content_tokens(sentence), bullet_tokens)
    ]
    return " ".join(kept)


def condense_entry(description: str, *bullet_lists: Sequence[str]) -> Tuple[str, List[List[str]]]:
    """Applique les deux passes a une entree (experience, projet...).

    Les listes de puces sont dedoublonnees ENSEMBLE (une realisation qui
    reprend une mission est retiree), puis la description est allegee de ce
    qu'elles disent deja. L'ordre importe : dedoublonner d'abord evite de
    comparer la description a des puces elles-memes redondantes.
    """
    seen: List[str] = []
    results: List[List[str]] = []
    for bullets in bullet_lists:
        merged = dedupe_bullets([*seen, *(bullets or [])])
        # `merged` contient les puces deja retenues plus les nouvelles non
        # redondantes : on n'extrait que la part qui revient a cette liste.
        fresh = merged[len(seen):]
        results.append(fresh)
        seen = merged

    return condense_description(description, seen), results
