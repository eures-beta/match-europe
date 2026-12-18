---
name: pull-request-opening
description: Ouvrir une pull request Match Europe avec le dernier template partagé, ses aperçus visuels et une base vérifiée dans la pile active. Ne concerne pas la fusion ou le déploiement.
---

# Ouvrir une pull request

Lire AGENTS.md et [le guide commun](../../../docs/AGENT_WORKFLOW.md).
Une ouverture ne donne aucune autorisation de fusion ou déploiement.

## Préparer la description

À chaque ouverture, récupérer sur GitHub la version actuelle de
`eures-beta/.github`, branche `main`, fichier `pull_request_template.md`.
Vérifier sa version avant publication. Signaler tout échec.

Remplir en français toutes les sections pertinentes, remplacer les aides,
décrire données/modèles/migrations, tests effectivement exécutés et limites.
Pour chaque changement visible, préciser dans « Comment tester ? » le compte
fictif, les actions et les résultats attendus sur une recette neuve. Si les
données ne permettent pas de distinguer les cas, compléter leur peuplement
dans la même PR, sans préparation manuelle. Pour les nouveaux modèles,
appliquer la checklist Django ; corriger les CI à leur étage d’origine.

Respecter les instructions visuelles du template actuel : avant/après avec
données et cadrage comparables, légendes claires, six images maximum au total.
Utiliser des données fictives et préciser aperçu local ou application réelle.
Inspecter les images avant publication : aucune capture blanche ou trompeuse.
Joindre les images dans GitHub (éditeur ou CLI officielle avec pièces jointes),
jamais dans un commit ou une branche d'hébergement. Vérifier ensuite leur rendu
et leur accessibilité aux relecteurs. « Sans objet » seulement si une capture
n'apporte aucune information utile ; annoncer une limite réelle au lieu d'inventer.

## Labels de pull request

Les seuls labels autorisés dans Match Europe sont `recette 4h`, `recette 8h`,
`recette 24h` et `recette 7j`. Appliquer le label correspondant uniquement
si une recette a été demandée. Sinon, laisser la PR sans label. Ne jamais
créer ni recréer de label à l’initiative de l’agent.

## Choisir la base au dernier moment

Par défaut, ouvrir en tête de l'unique pile active ; respecter les exceptions
explicites (urgence sur main, travail indépendant, brouillon isolé).
Relire les PR ouvertes, bases, SHA et ascendance avant création. Si le sommet
a changé, rebaser et valider sa branche ; préserver les travaux concurrents.

## Vérifier après ouverture

Étendre la pile GitHub native existante via l'API
`POST /repos/{owner}/{repo}/stacks/{stack_number}/add` avec le nouveau numéro
de PR. Relire la pile avant l'ajout, puis vérifier son numéro, ses membres
précédents et la nouvelle PR au sommet. Une base Git correcte ne suffit pas.
Si aucune pile n'existe et que deux PR forment une chaîne, créer la pile native.
Relire les PR ouvertes (brouillons compris), bases et SHA, détecter une fourche,
et vérifier le diff propre, la description et les images du SHA final.
Si l’ajout natif échoue, relire la pile avant reprise et signaler le blocage.
En cas de fork, corriger sa propre PR par rebase/retarget avec vérifications et
lease explicite si nécessaire ; préserver le travail et les auteurs concurrents.
Ne jamais pousser une tête qui deviendrait ancêtre de la base d'une PR ouverte :
sécuriser d'abord les bases concernées selon la maintenance de pile. Si la
correction exige de changer le travail d'autrui, coordonner ou signaler le blocage.

Assigner au demandeur identifié, demander la relecture à `dejafait` et
signaler les refus. Fournir le lien et les vérifications, sans fusionner.

## Consignes complémentaires

- GitHub : `make pr-description PR=…`, puis lire le fichier produit ; CI :
  `make ci-status RUN=…` et `make ci-errors RUN=…`. Voir le guide des agents.
- Si le template est inaccessible, utiliser Pourquoi, Comment, À vérifier
  et Comment tester, sans inventer son contenu.
