# Consignes communes aux dépôts EURES Beta

Ce document s’applique aux personnes et aux agents qui contribuent à l’organisation. Lire ensuite les consignes propres au dépôt et au dossier concernés.

## Issues GitHub

Dans l’organisation `eures-beta`, créer les issues exclusivement dans le dépôt privé `eures-beta/eures-beta-team`, quel que soit le dépôt du code concerné. Avant toute création, vérifier la destination et sa visibilité privée. Si le dépôt d’équipe est inaccessible, signaler le blocage. Cette règle s’applique aux issues et laisse les PR dans le dépôt du code concerné.

## Descriptions des pull requests

Avant de créer ou de modifier une description de PR, lire le modèle commun :
https://github.com/eures-beta/.github/blob/main/pull_request_template.md

Cette lecture est obligatoire, y compris avec la CLI ou l’API GitHub : le modèle
hérité n’est pas présent dans le clone local. Rédiger en français, conserver les
rubriques pertinentes et remplacer les textes d’aide par le pourquoi, le comment
et les instructions de test propres à la PR. Les sections indiquées comme
optionnelles peuvent être omises si elles ne s’appliquent pas.

Distinguer les tests exécutés de ceux restant à faire ; ne cocher que les
vérifications réalisées. Si le modèle est inaccessible, le signaler et utiliser
les rubriques Pourquoi, Comment, À vérifier et Comment tester, sans inventer
son contenu. Ne pas recopier le modèle dans ce dépôt : GitHub utilise le modèle
commun en l’absence de modèle local.

## Périmètre et confidentialité

- Préserver les changements en cours et limiter le travail au périmètre demandé.
- Une demande de pull request n’autorise ni fusion ni déploiement.
- Garder les secrets, les données personnelles réelles et les procédures d’exploitation privées hors des dépôts publics.
