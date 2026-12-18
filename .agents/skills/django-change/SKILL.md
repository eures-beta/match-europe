---
name: django-change
description: Modifier un service, un modèle ou un parcours Django de Match Europe, avec droits, stockage, migrations et validation PostgreSQL. Ne pas utiliser pour une simple édition documentaire.
---

# Changement Django

Lire les règles racine, les [décisions](../../../docs/DECISIONS.md), les
[retours pertinents](../../../docs/AGENT_FEEDBACK.md) et le guide du domaine touché.

Identifier le rôle utilisateur, les données transitoires/durables, les relations,
les effets externes et les autorisations/refus attendus. Respecter la séparation
www/domaines décrite dans [l'architecture](../../../docs/ARCHITECTURE_WEB.md).

Le nom de l'environnement et les comptes de démonstration ne conditionnent jamais
le parcours métier. Tester aussi les requêtes distantes et les adresses ordinaires
fictives dans les trois configurations, avec les frontières externes simulées.

Réutiliser les validations et services du domaine. Pour une migration, préserver
les données, identifiants et permissions ; tester les anciennes lignes et le retour
arrière quand pertinent. Ne pas modifier une migration déjà publiée.

Chaque modèle actif et géré doit, dans sa PR, être enregistré en admin
lecture seule (masquer secrets, métadonnées si sensible) et recevoir des
instances fictives utiles, déterministes, sans effet externe ni écrasement
d'essais. Utiliser des destinations fictives inopérantes pour les appareils.
Tester `tests.users.test_readonly_admin` et `tests.users.test_preview_data`,
notamment la répétition du peuplement. Exception sur décision humaine.

Utiliser le .venv et la base du worktree ; [préparer PostgreSQL](../../../docs/DEVELOPPEMENT.md)
avec les cibles communes. Valider via `make check`, `make test` et les contrôles
de qualité adaptés ; sélectionner des tests avec TESTS/TEST_ARGS, sans nouvelle cible
par domaine. Voir [les dispositifs de test](../../../docs/TESTS.md).

Décrire comportement, modèles/migrations, données et preuves exécutées.
Actualiser le guide métier et les seuls points utiles à la reprise.

## Consignes complémentaires

- `ALBERT_SIMULATED` est explicite et désactivé par défaut.
  `EMAIL_DELIVERY_ENABLED` est l'unique autorisation d'envoi, avec le transport configuré.
  Tous les e-mails passent par le backend Django commun, jamais par un accès direct.
- `DEMO_ACCOUNTS_ENABLED` concerne seulement les comptes et données fictifs :
  local/recette, base fictive, envoi réel désactivé ; jamais en production.
  Ces protections ne doivent pas restreindre un parcours métier.
- Renommer ensemble modèle, fichiers, relations, colonnes et objets SQL ; conserver
  données, droits et migrations historiques. Vérifier `make check` et l'aller-retour
  PostgreSQL ; [convention](../../../docs/MODEL_NAMING.md). Traiter la cryptographie à part.
- Une seule entrée Django : `make run PORT=…`. Tests : `make test`,
  `make test TESTS=module.Classe.methode` ou `TEST_ARGS='-k motif'` ;
  JavaScript : `make test-js JS_TESTS=chemin.test.cjs`. Pas de cible par catégorie de test.
- Chaque worktree a son `.venv` (`make install-test`), son `.env` ignoré et sa base
  `PGDATABASE` unique. `PGHOST`, `PGPORT`, `PGUSER` sont explicites.
  Réutiliser le serveur/rôle identifié, jamais des identifiants de production.
- `make db-check` diagnostique ; `make db-create` prépare la seule base locale
  absente. `make test` exécute le précontrôle. Pas de création de rôle, attribution
  de droits, arrêt d'un serveur partagé ou recherche automatique d'un autre compte.
- Valider le comportement réel et les refus d'accès, pas seulement HTTP 200.
  Corriger le contrat d'un test erroné ; ajouter une régression pour un bug important.
  Utiliser PostgreSQL, tester les migrations et les données non vides quand pertinent.

## Retirer un parcours ou une route

Suivre le [contrôle de retrait](retirer-un-parcours.md) depuis le point d’entrée
jusqu’aux dépendances et aux tests. Justifier les éléments conservés.
