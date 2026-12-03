# Interface skills

Adaptateur HTTP des suggestions de compétences ; les références et services restent dans skills.

[Retour à la couche web](../) · [Architecture](../../../docs/ARCHITECTURE_WEB.md)

## Fichiers

- [__init__.py](__init__.py) — Déclare le paquet Python, sans modèle ni effet au chargement.
- [views.py](views.py) — Traite les requêtes de ce parcours et prépare les réponses.

L’endpoint distingue les listes communes par métier des propositions propres au
descriptif d’une offre. Ces dernières sont réservées aux employeurs et conseillers
actifs, ne lisent aucune offre tierce et n’écrivent ni déclaration ni cache partagé.

Le catalogue inclut une liste `jobDetails` séparée des priorités et les propositions contextuelles peuvent contenir des précisions avec un niveau d’exigence.
