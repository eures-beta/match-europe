---
name: update-python-version
description: Mettre à jour et vérifier le runtime Python de Match Europe et son déploiement Clever Cloud.
---

# Mettre à jour Python

Lire [la maintenance du runtime](../../../docs/PYTHON_RUNTIME.md) et les procédures du contrôleur privé Clever pour la configuration des recettes et de la production.

1. Préparer `.python-version` et `.python-image-digest` ensemble via `make python-update`. Confirmer la disponibilité du correctif exact, la compatibilité des dépendances et la présence de l’image verrouillée pour les architectures utilisées.
2. Examiner les sélecteurs effectifs dans le contrôleur privé et l’environnement Clever, en particulier `CC_PYTHON_VERSION` pour la recette et la production. Une branche mineure acceptée ou un réglage dans le dépôt seul ne prouve pas la version chargée. Si une surcharge impose un autre runtime, proposer un changement coordonné du contrôleur et de sa configuration, sans copier de valeurs sensibles dans le dépôt public.
3. Vérifier la CI du SHA candidat : suite PostgreSQL, transitions de données, parcours HTTP, formatage et traductions. Pour une PR créée automatiquement, regarder aussi les workflows déclenchés séparément. CodeQL seul ne suffit pas.
4. Construire une recette sur ce SHA. Vérifier dans le journal du build la version Python exacte et le bon démarrage, puis exercer les parcours principaux. Avant fusion, répéter les migrations du SHA exact sur une sauvegarde récente restaurée en isolation.
5. Pour une livraison autorisée, vérifier le build de production, la version Python effectivement utilisée, le commit servi et la santé de l’application. En cas d’écart, suspendre les livraisons suivantes et diagnostiquer la configuration effective. Conserver les preuves sans secrets.
