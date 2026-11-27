# Domaine matching

Rapprochement explicable entre candidats et offres : calcul, évaluations et présélection humaine. Ce domaine ne dépend ni des mises en relation ni de leur suivi.

La présentation distingue points établis, critères évalués, incompatibilités,
inconnus et critères sans objet. Le composant `templates/matching/evidence.html`
et sa feuille `static/matching/evidence.css` sont partagés avec le conseiller,
sans modifier les calculs enregistrés ni les pondérations. Les points expérimentaux
sont consultables à la demande ; les critères compatibles et inconnus sont prioritaires.
Les liens ROME partagés donnent 5 points métier provisoires, puis la réponse
explicite du candidat affine cette partie à 10 ou 0. Les précisions métier sont
affichées à part, hors score. Les confirmations actuelles affinent le calcul ; une
autorisation distincte permet de conserver les réponses générales pour les futurs matchings.
Le choix candidat explicite « salaire à discuter » apporte les 5 points salaire,
avec un motif distinct d’une comparaison de montants ou d’un accord salarial.
Une durée fixe ≥ 35 h vaut temps plein sauf choix explicite contraire.

[Paquet applicatif](../) · [Découpage des domaines](../../docs/MATCHING_DOMAINS.md)

## Dossiers

- [management/](management/) — Commandes Django du domaine, indépendantes des pages web.
- [migrations/](migrations/) — Historique versionné du schéma ; les migrations déplacent les tables en conservant les données.
- [static/](static/) — Ressources CSS du navigateur.
- [templates/](templates/) — Templates Django de présentation de ce domaine.

Le fragment `templates/matching/dialogue_history.html` partage le rendu des
réponses du fil actif et de l’historique replié lors d’une relance de disponibilité.

## Fichiers

- [__init__.py](__init__.py) — Déclare le paquet Python.
- [access.py](access.py) — Contrôle l’éligibilité et les droits communs du rapprochement.
- [admin.py](admin.py) — Expose les métadonnées dans l’administration Django en consultation uniquement.
- [engine.py](engine.py) — Calcule les critères et explications du rapprochement.
- [models.py](models.py) — Définit les modèles persistants de ce domaine et leurs contraintes.
- [presentation.py](presentation.py) — Prépare les libellés lisibles des critères de rapprochement.
- [services.py](services.py) — Orchestre calculs, décisions et recalculs après modification du profil ou de l’offre.
- [validation.py](validation.py) — Valide les données métier du rapprochement.

Le [journal `MatchEvent`](../../docs/MATCH_EVENTS.md) appartient au matching et
rassemble les événements de revue, de suivi et de conclusion sans dépendre de leurs modèles.
