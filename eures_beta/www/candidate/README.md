# Interface candidate

Accueil, questionnaire, confirmation, profil et installation PWA du candidat.

[Retour à la couche web](../) · [Architecture](../../../docs/ARCHITECTURE_WEB.md)

## Fichiers

- [__init__.py](__init__.py) — Déclare le paquet Python, sans modèle ni effet au chargement.
- [journey.py](journey.py) — Orchestre le questionnaire et la relance facultative des langues non renseignées, avec les règles du domaine candidat.
- [landing.py](landing.py) — Présente l’accueil candidat et l’aide à l’installation PWA.
- [push.py](push.py) — Valide la requête HTTP d’abonnement Web Push candidat, sans déplacer le service d’envoi.
- [registration.py](registration.py) — Présente la confirmation d’adresse et les pages du profil candidat.
- [urls.py](urls.py) — Associe les URL existantes aux vues, sans changer leur nom public.

Les confirmations par offre utilisent `/candidate/offer-reviews/`,
`/candidate/offer-reviews/<id>/` et `/candidate/offer-reviews/<id>/dialogue/`.
Le routeur réutilise les vues du parcours matching, sans déplacer les modèles
ni les règles métier.

Le profil signale les offres à commencer et mène aux cartes de suivi candidat.
Leurs états proviennent du domaine matching, indépendamment de l’envoi d’email ;
voir [le parcours email et espace candidat](../../../docs/CANDIDATE_OFFER_EMAIL.md).

Le profil ouvert depuis un e-mail utilise toujours la page web, même si Push
est configuré. Aucune installation PWA ni activation de notifications n’est
proposée dans ce parcours ; les routes techniques existantes sont conservées.

Le profil présente les réponses explicitement conservées pour les prochains matchings et permet leur retrait par POST propriétaire, avec CSRF et contrôle de version. Les réponses par offre restent tracées.

Le profil présente et permet de retirer aussi les réponses conservées à une mention littérale de descriptif, sans transformer cette mention en choix du catalogue.
