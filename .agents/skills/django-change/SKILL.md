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

Utiliser le .venv et la base du worktree ; [préparer PostgreSQL](../../../docs/DEVELOPPEMENT.md)
avec les cibles communes. Valider via `make check`, `make test` et les contrôles
de qualité adaptés ; sélectionner des tests avec TESTS/TEST_ARGS, sans nouvelle cible
par domaine. Voir [les dispositifs de test](../../../docs/TESTS.md).

Décrire le changement de comportement, les modèles/migrations, les données
sauvegardées et les preuves réellement exécutées. Actualiser le guide métier
et seulement les points encore utiles à la reprise, pas un journal de commandes.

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

Avant la revue, partir du point d’entrée retiré et examiner ses références dans le diff et dans le dépôt : liens, noms de routes, vues, formulaires, templates, ressources, services, données de démonstration et tests. Supprimer le code qui n’a plus de point d’entrée ni d’appelant utile dans le même changement. Suivre aussi les références indirectes (registre Django, signaux, tâches et commandes), les obligations de compatibilité et le graphe des migrations.

Pour chaque élément conservé, identifier son appelant actif ou documenter la raison du maintien. Vérifier la destination du parcours de remplacement, les droits et refus, et la réponse attendue de l’ancienne URL. Dans la PR, donner les points d’entrée vérifiés et les vestiges retirés.

Rejeu sur la PR #305 : l’ancienne liste et le détail par revue étaient sortis de la navigation. La règle demande de retirer les deux templates, l’adaptateur et la route remplacée, puis de remplacer l’appel du peuplement à l’ancien service de planification. Elle conserve le formulaire et les fonctions de relance parce que la fiche de suivi actuelle s’en sert.
