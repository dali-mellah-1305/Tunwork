"""Catalogues d'options des boutons Contenu et Forme.

Une cle = un libelle affiche + un fragment de consigne envoye au modele. Les
deux vivent cote serveur et sont versionnes ensemble : le frontend n'envoie
que des cles, jamais du texte de prompt. Consequences voulues :

- les consignes evoluent sans redeploiement du client ;
- un libelle ne peut pas deriver de la consigne qu'il declenche ;
- les prompts restent testables independamment de l'interface.

`fragment=None` marque une option traitee en code (voir `cv_formatting`) :
elle apparait dans le catalogue mais n'atteint jamais le modele.
"""

from typing import Any, Dict, List, Optional


def _option(key: str, label: str, fragment: Optional[str], hint: Optional[str] = None) -> Dict[str, Any]:
    return {"key": key, "label": label, "fragment": fragment, "hint": hint, "deterministic": fragment is None}


# ---------------------------------------------------------------------------
# Bouton Contenu (§5) - ce que le CV raconte
# ---------------------------------------------------------------------------

CONTENT_GROUPS: List[Dict[str, Any]] = [
    {
        "key": "impact",
        "label": "Impact et valorisation",
        "options": [
            _option(
                "action_verbs",
                "Commencer chaque puce par un verbe d'action",
                "Commence chaque puce par un verbe d'action conjugue, jamais par un substantif "
                "(\"Concu\" plutot que \"Conception de\") ni par \"Participation a\".",
            ),
            _option(
                "achievements",
                "Transformer les tâches en réalisations mesurables",
                "Reformule les taches en realisations. N'AJOUTE AUCUN chiffre : utilise uniquement "
                "ceux deja presents. Si une puce gagnerait a etre chiffree mais qu'aucun chiffre "
                "n'existe, ajoute une entree `missing_info` au lieu d'inventer.",
            ),
            _option(
                "highlight_results",
                "Mettre en avant les résultats déjà présents",
                "Remonte en tete de puce les resultats et effets deja mentionnes, qui sont "
                "actuellement noyes en fin de phrase.",
            ),
            _option(
                "punchy",
                "Rendre les descriptions plus percutantes",
                "Rends les descriptions plus directes : supprime les tournures d'attenuation et "
                "les formules d'introduction sans contenu.",
            ),
            _option(
                "job_title",
                "Ajouter un titre professionnel accrocheur",
                "Propose un titre professionnel court et precis, deduit UNIQUEMENT des postes et "
                "competences reellement presents. Cible le champ `headline`.",
            ),
            _option(
                "summary",
                "Renforcer le résumé (spécialisation + valeur ajoutée)",
                "Reecris le resume pour qu'il enonce la specialisation et la valeur apportee, en "
                "3 a 5 phrases, sans repeter mot pour mot le contenu des experiences.",
            ),
        ],
    },
    {
        "key": "structure",
        "label": "Structure et hiérarchie",
        "options": [
            _option(
                "reorder_bullets",
                "Classer les puces par ordre d'impact",
                "Reordonne les puces de chaque experience de la plus a la moins marquante. "
                "Conserve exactement le meme nombre de puces et le meme contenu.",
            ),
            _option(
                "harmonize_detail",
                "Harmoniser le niveau de détail entre les expériences",
                "Egalise le niveau de detail : une experience recente merite plus de place qu'une "
                "experience ancienne, mais aucune ne doit rester a une seule ligne quand les "
                "autres en ont quatre.",
            ),
            _option(
                "condense_old",
                "Condenser les expériences de plus de 10 ans",
                "Condense en une a deux puces les experiences anterieures a dix ans, sans "
                "supprimer l'intitule, l'entreprise ni les dates.",
            ),
            _option(
                "merge_redundant",
                "Fusionner les puces redondantes",
                "Fusionne les puces qui disent deux fois la meme chose au sein d'une meme "
                "experience, sans perdre d'information distinctive.",
            ),
        ],
    },
    {
        "key": "cleanup",
        "label": "Nettoyage",
        "options": [
            _option(
                "remove_redundancy",
                "Supprimer les répétitions entre sections",
                "Supprime ce qui est deja dit ailleurs a l'identique, en gardant l'occurrence "
                "situee a l'endroit le plus pertinent.",
            ),
            _option(
                "remove_filler",
                "Supprimer les informations sans valeur ajoutée",
                "Retire les mentions sans valeur pour un recruteur (taches evidentes du poste, "
                "formules de politesse, evidences).",
            ),
            _option(
                "remove_generic_skills",
                "Supprimer les compétences trop génériques",
                "Signale dans `missing_info` les competences trop generiques pour apporter quoi "
                "que ce soit (Word, Internet, e-mail, bureautique). Ne les supprime pas toi-meme.",
            ),
        ],
    },
    {
        "key": "completeness",
        "label": "Complétude",
        "options": [
            _option(
                "flag_missing",
                "Signaler les informations manquantes",
                "Reperes les manques qui affaibliraient la candidature et decris-les dans "
                "`missing_info`, avec une question precise adressee au candidat.",
            ),
            _option(
                "ask_questions",
                "Proposer des puces à compléter",
                "Quand une puce gagnerait a etre precisee, formule la question correspondante "
                "dans `missing_info`. N'ecris jamais de valeur a la place du candidat.",
            ),
        ],
    },
]

CONTENT_PARAMETERS: List[Dict[str, Any]] = [
    {
        "key": "intensity",
        "label": "Intensité",
        "default": "moderate",
        "options": [
            {"value": "light", "label": "Légère", "hint": "Reformulation minimale", "fragment": "Interviens le moins possible : ne touche qu'aux formulations reellement problematiques."},
            {"value": "moderate", "label": "Modérée", "hint": None, "fragment": "Reformule ce qui gagne clairement a l'etre, sans tout reecrire."},
            {"value": "deep", "label": "Approfondie", "hint": "Réécriture large", "fragment": "Reecris largement, en conservant strictement les faits."},
        ],
    },
    {
        "key": "tone",
        "label": "Ton",
        "default": "sober",
        "options": [
            {"value": "sober", "label": "Sobre", "hint": None, "fragment": "Ton sobre et factuel."},
            {"value": "dynamic", "label": "Dynamique", "hint": None, "fragment": "Ton energique, oriente impact, sans emphase creuse."},
            {"value": "technical", "label": "Technique", "hint": None, "fragment": "Ton oriente expertise technique, vocabulaire precis du domaine."},
            {"value": "managerial", "label": "Managérial", "hint": None, "fragment": "Ton oriente pilotage, responsabilite et encadrement."},
        ],
    },
    {
        "key": "length",
        "label": "Longueur",
        "default": "keep",
        "options": [
            {"value": "shorter", "label": "Raccourcir ~20 %", "hint": None, "fragment": "Reduis la longueur d'environ 20 %."},
            {"value": "keep", "label": "Conserver", "hint": None, "fragment": "Conserve une longueur equivalente."},
            {"value": "longer", "label": "Développer", "hint": None, "fragment": "Developpe legerement, sans ajouter de fait nouveau."},
        ],
    },
]

CONTENT_SECTIONS: List[Dict[str, str]] = [
    {"key": "headline", "label": "Titre professionnel"},
    {"key": "summary", "label": "Résumé / accroche"},
    {"key": "experiences", "label": "Expériences"},
    {"key": "education", "label": "Formation"},
    {"key": "projects", "label": "Projets"},
    {"key": "custom", "label": "Autres sections"},
]


# ---------------------------------------------------------------------------
# Bouton Forme (§6) - comment c'est ecrit
# ---------------------------------------------------------------------------

FORM_GROUPS: List[Dict[str, Any]] = [
    {
        "key": "writing",
        "label": "Rédaction",
        "hint": "Traité par l'assistant",
        "options": [
            _option("passive_voice", "Supprimer la voix passive", "Remplace toute tournure passive par une tournure active."),
            _option("long_sentences", "Raccourcir les phrases de plus de 25 mots", "Coupe les phrases de plus de 25 mots en phrases courtes et autonomes."),
            _option(
                "filler_words",
                "Supprimer les mots vides et adverbes inutiles",
                "Supprime les mots vides et locutions creuses : tres, vraiment, afin de, dans le "
                "cadre de, il est a noter que.",
            ),
            _option(
                "empty_qualifiers",
                "Éliminer les qualificatifs creux",
                "Supprime les qualificatifs invérifiables (dynamique, motive, polyvalent, esprit "
                "d'equipe, rigoureux) ou remplace-les par le fait qui les demontre, s'il figure "
                "deja dans le texte.",
            ),
            _option("first_person", "Supprimer la première personne", "Supprime les \"je\", \"mon\", \"ma\" : le CV s'ecrit sans pronom personnel."),
            _option("verb_repetition", "Éviter les répétitions de verbes", "Varie les verbes d'action repetes d'une puce a l'autre, sans changer le sens."),
            _option(
                "standalone_bullets",
                "Rendre chaque puce compréhensible hors contexte",
                "Rends chaque puce autonome : elle doit se comprendre sans lire celle qui precede.",
            ),
            _option(
                "verb_tenses",
                "Uniformiser les temps verbaux",
                "Present pour le poste actuel, passe compose ou infinitif pour les postes "
                "precedents. Applique le meme choix a toutes les puces d'une meme experience.",
            ),
        ],
    },
    {
        "key": "consistency",
        "label": "Cohérence",
        "hint": "Corrigé automatiquement, sans assistant",
        "options": [
            _option("date_format", "Uniformiser le format des dates (MM/AAAA)", None),
            _option("bullet_punctuation", "Uniformiser la ponctuation de fin de puce", None),
            _option("capitalization", "Uniformiser les majuscules en début de puce", None),
            _option("number_units", "Uniformiser l'écriture des nombres et unités", None),
            _option("quotes", "Uniformiser guillemets et apostrophes", None),
            _option("spacing", "Supprimer espaces doubles et espaces avant ponctuation", None),
        ],
    },
]

FORM_PARAMETERS: List[Dict[str, Any]] = [
    {
        "key": "bullet_length",
        "label": "Longueur de puce",
        "default": "free",
        "options": [
            {"value": "one_line", "label": "1 ligne max", "hint": None, "fragment": "Chaque puce tient sur une seule ligne (environ 90 caracteres)."},
            {"value": "two_lines", "label": "2 lignes max", "hint": None, "fragment": "Chaque puce tient sur deux lignes au maximum."},
            {"value": "free", "label": "Libre", "hint": None, "fragment": "Pas de contrainte de longueur de puce."},
        ],
    },
    {
        "key": "vocabulary",
        "label": "Vocabulaire",
        "default": "standard",
        "options": [
            {"value": "simple", "label": "Simple", "hint": None, "fragment": "Vocabulaire simple, comprehensible par un recruteur non specialiste."},
            {"value": "standard", "label": "Standard", "hint": None, "fragment": "Vocabulaire professionnel standard."},
            {"value": "expert", "label": "Expert du domaine", "hint": None, "fragment": "Vocabulaire technique du domaine, termes precis attendus par un pair."},
        ],
    },
    {
        "key": "register",
        "label": "Registre",
        "default": "neutral",
        "options": [
            {"value": "neutral", "label": "Neutre", "hint": None, "fragment": "Registre neutre."},
            {"value": "formal", "label": "Formel", "hint": None, "fragment": "Registre formel."},
        ],
    },
]


# ---------------------------------------------------------------------------
# Acces
# ---------------------------------------------------------------------------


def _index(groups: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    return {option["key"]: option for group in groups for option in group["options"]}


CONTENT_INDEX = _index(CONTENT_GROUPS)
FORM_INDEX = _index(FORM_GROUPS)


def _parameter_fragment(parameters: List[Dict[str, Any]], key: str, value: Optional[str]) -> Optional[str]:
    for parameter in parameters:
        if parameter["key"] != key:
            continue
        for option in parameter["options"]:
            if option["value"] == value:
                return option["fragment"]
    return None


def content_fragments(option_keys: List[str]) -> List[str]:
    """Consignes correspondant aux options cochees, dans l'ordre du catalogue."""
    selected = set(option_keys)
    return [
        option["fragment"]
        for group in CONTENT_GROUPS
        for option in group["options"]
        if option["key"] in selected and option["fragment"]
    ]


def form_fragments(option_keys: List[str]) -> List[str]:
    selected = set(option_keys)
    return [
        option["fragment"]
        for group in FORM_GROUPS
        for option in group["options"]
        if option["key"] in selected and option["fragment"]
    ]


def content_parameter_fragment(key: str, value: Optional[str]) -> Optional[str]:
    return _parameter_fragment(CONTENT_PARAMETERS, key, value)


def form_parameter_fragment(key: str, value: Optional[str]) -> Optional[str]:
    return _parameter_fragment(FORM_PARAMETERS, key, value)


def _public(groups: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Catalogue expurge des fragments de prompt (jamais exposes au client)."""
    return [
        {
            "key": group["key"],
            "label": group["label"],
            "hint": group.get("hint"),
            "options": [
                {
                    "key": option["key"],
                    "label": option["label"],
                    "hint": option["hint"],
                    "deterministic": option["deterministic"],
                }
                for option in group["options"]
            ],
        }
        for group in groups
    ]


def _public_parameters(parameters: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [
        {
            "key": parameter["key"],
            "label": parameter["label"],
            "default": parameter["default"],
            "options": [
                {"value": option["value"], "label": option["label"], "hint": option["hint"]}
                for option in parameter["options"]
            ],
        }
        for parameter in parameters
    ]


def content_catalog() -> Dict[str, Any]:
    return {
        "sections": CONTENT_SECTIONS,
        "groups": _public(CONTENT_GROUPS),
        "parameters": _public_parameters(CONTENT_PARAMETERS),
        "free_note_max_length": 200,
    }


def form_catalog() -> Dict[str, Any]:
    return {
        "groups": _public(FORM_GROUPS),
        "parameters": _public_parameters(FORM_PARAMETERS),
        "free_note_max_length": 200,
    }
