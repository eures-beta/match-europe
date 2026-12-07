# Interface candidate

Accueil, questionnaire, confirmation, profil du candidat.

[Retour à la couche web](../) · [Architecture](../../../docs/ARCHITECTURE_WEB.md)

## Fichiers

- [__init__.py](__init__.py) — Déclare le paquet Python, sans modèle ni effet au chargement.
- [journey.py](journey.py) — Orchestre les étapes du questionnaire avec les règles de validation du domaine candidat.
- [landing.py](landing.py) — Présente l’accueil candidat.
- [registration.py](registration.py) — Présente la confirmation d’adresse et les pages du profil candidat.
- [urls.py](urls.py) — Associe les URL existantes aux vues, sans changer leur nom public.

Les confirmations par offre utilisent `/candidate/offer-reviews/`,
`/candidate/offer-reviews/<id>/` et `/candidate/offer-reviews/<id>/dialogue/`.
Le routeur réutilise les vues du parcours matching, sans déplacer les modèles
ni les règles métier.

Le profil signale les offres à commencer et mène aux cartes de suivi candidat.
Leurs états proviennent du domaine matching, indépendamment de l’envoi d’email ;
voir [le parcours email et espace candidat](../../../docs/CANDIDATE_OFFER_EMAIL.md).
