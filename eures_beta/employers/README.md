# Domaine employeur

Offres, propriété par compte et lecture des sources. Les pages et endpoints sont dans [www/employer/](../www/employer/).

[Paquet applicatif](../) · [Architecture web](../../docs/ARCHITECTURE_WEB.md)

## Dossiers

- [management/](management/) — Commandes du domaine, indépendantes des pages web.
- [migrations/](migrations/) — Historique Django et jonction ordonnée du dépôt conseiller avec le retrait des établissements.

## Fichiers

- [__init__.py](__init__.py) — Déclare le paquet métier.
- [admin.py](admin.py) — Enregistre les modèles dans l’administration en consultation.
- [adviser_deposit.py](adviser_deposit.py) — Dépôt pour un employeur et confirmation téléphonique, avec création explicite du compte employeur si nécessaire.
- [apps.py](apps.py) — Configure l’application Django et son identité stable.
- Le contact d’équipe vient du [contexte web commun](../www/contact.py).
- [employer_ownership.py](employer_ownership.py) — Applique les règles de propriété des offres par compte employeur.
- [eures_import.py](eures_import.py) — Règles et fonctions propres au domaine, réutilisables par ses interfaces.
- [models.py](models.py) — Définit les données persistantes, leurs relations et contraintes.
- [matching_requirements.py](matching_requirements.py) — Raccorde les formats exacts des choix guidés au calcul, sans inférence depuis le texte libre ni écriture en base.
- [occupation_selection.py](occupation_selection.py) — Valide les références métiers sélectionnées pour une offre.
- [offer_ingestion.py](offer_ingestion.py) — Lit les sources d’offres avec des limites de taille et de réseau.
- [offer_requirements.py](offer_requirements.py) — Valide les conditions et critères structurés d’une offre.
- [offer_structuring.py](offer_structuring.py) — Structure les offres avec Albert puis valide le résultat.
- [offer_validation.py](offer_validation.py) — Valide les données communes et impose compétences et savoir-être par métier lors de la confirmation ou modification.
- [profile.py](profile.py) — Définit les choix métier des habitudes de réponse employeur.
- [test_data.py](test_data.py) — Prépare les offres fictives des environnements explicitement autorisés.

Le dépôt conseiller rattache directement l’offre au compte employeur ; `adviser`
conserve le déposant. L’email reste uniquement dans User. Voir le guide de dépôt.

La migration additive 0013 distingue le conseiller confirmateur (`confirmed_by_adviser`) du déposant historique et du compte employeur propriétaire. Les précisions métier de l’offre restent dans son JSON `technicalDetails`.

`conversation_topics` (migration 0014) est un cache interne de sujets tirés du descriptif, distinct du JSON des exigences et des choix de formulaire. Il ne valide aucune exigence.
