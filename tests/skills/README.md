# tests — compétences

Ce dossier contient les tests des suggestions, de leur intégration et du transfert des données.

Voir [l'application skills](../../eures_beta/skills/).

- [test_common_labels.py](test_common_labels.py) : traductions ciblées,
  références inconnues et refus d'une archive altérée, même après le libellé demandé.

- [test_offer_suggestions.py](test_offer_suggestions.py) : extraits, références, limites,
  droits employeur/conseiller, CSRF et réutilisation des propositions confirmées.
- [continuous.test.cjs](continuous.test.cjs) : validation explicite, choix existants
  conservés, réponse tardive et invalidation après modification du descriptif.

`test_job_details.py` vérifie les valeurs, le catalogue et l’absence de points ; `job_details.test.cjs` couvre la saisie séparée, le filtre et les propositions.
