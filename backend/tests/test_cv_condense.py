"""Passe d'optimisation semantique (cv_condense).

Regle couverte : "l'optimisation doit etre semantique avant d'etre graphique"
- retirer une phrase que les puces voisines redisent deja libere de la hauteur
sans rien perdre. Le pendant de cette regle est tout aussi important : ce
module ne doit JAMAIS supprimer une information qui n'est pas prouvee
redondante (aucune experience, formation, projet ou certification perdue).
"""

from app.services.cv_condense import condense_description, condense_entry, dedupe_bullets


def test_a_description_repeating_its_bullets_is_removed():
    description = (
        "J'ai mis en place une chaîne d'intégration continue avec GitLab CI. "
        "J'ai également encadré deux développeurs juniors sur le projet."
    )
    bullets = [
        "Mise en place d'une chaîne d'intégration continue GitLab CI",
        "Encadrement de deux développeurs juniors sur le projet",
    ]

    assert condense_description(description, bullets) == ""


def test_only_the_redundant_sentences_are_removed():
    description = (
        "Migration du monolithe PHP vers une architecture de microservices. "
        "Le service traitait 400 000 commandes par jour."
    )
    bullets = ["Migration du monolithe PHP vers une architecture de microservices"]

    result = condense_description(description, bullets)

    assert "400 000 commandes" in result
    assert "monolithe" not in result


def test_a_description_that_says_something_else_is_kept_untouched():
    description = "Conception d'un moteur de recommandation temps réel pour le catalogue produit."
    bullets = ["Animation des rituels agiles de l'équipe", "Rédaction de la documentation technique"]

    assert condense_description(description, bullets) == description


def test_two_nearby_topics_are_not_confused():
    """Le seuil doit distinguer deux realisations proches par le vocabulaire
    metier mais differentes sur le fond - sinon la passe detruirait du contenu."""
    description = "Développement d'une API REST de facturation pour les clients grands comptes."
    bullets = ["Développement d'une API REST de paiement pour la marketplace interne"]

    assert condense_description(description, bullets) == description


def test_a_description_without_bullets_is_never_touched():
    """Sans puces, il n'y a rien a comparer : ce module ne resume jamais de sa
    propre initiative."""
    description = "Un paragraphe long mais unique, sans liste en regard pour le corroborer."

    assert condense_description(description, []) == description


def test_short_fragments_are_never_treated_as_redundant():
    """Deux fragments de trois mots peuvent se recouvrir par hasard : on exige
    une matiere minimale avant de retirer quoi que ce soit."""
    assert condense_description("Support client.", ["Support client"]) == "Support client."


def test_bullets_repeating_each_other_are_deduplicated_keeping_the_first():
    bullets = [
        "Réduction du temps de chargement de 40 % sur la page d'accueil",
        "Le temps de chargement de la page d'accueil a été réduit de 40 %",
        "Mise en place du cache Redis côté API",
    ]

    result = dedupe_bullets(bullets)

    assert result == [bullets[0], bullets[2]]


def test_condense_entry_deduplicates_across_missions_and_achievements():
    """Une realisation qui reprend une mission est retiree, et la description
    est ensuite comparee a ce qui RESTE."""
    description = "Industrialisation du déploiement applicatif sur Kubernetes."
    missions = ["Industrialisation du déploiement applicatif sur Kubernetes"]
    achievements = [
        "Industrialisation du déploiement des applications sur Kubernetes",
        "Division par trois de la durée des mises en production",
    ]

    description_out, (missions_out, achievements_out) = condense_entry(description, missions, achievements)

    assert description_out == ""
    assert missions_out == missions
    assert achievements_out == ["Division par trois de la durée des mises en production"]


def test_condense_entry_preserves_everything_when_nothing_repeats():
    description = "Refonte du parcours d'inscription mobile."
    missions = ["Animation des ateliers de cadrage produit"]
    achievements = ["Hausse de 12 points du taux de conversion"]

    description_out, (missions_out, achievements_out) = condense_entry(description, missions, achievements)

    assert description_out == description
    assert missions_out == missions
    assert achievements_out == achievements
