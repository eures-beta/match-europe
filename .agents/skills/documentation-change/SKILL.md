---
name: documentation-change
description: Mettre à jour la documentation, les consignes ou les guides de Match Europe et vérifier leurs budgets.
---

# Modifier la documentation

Lire les [budgets documentaires](../../../docs/DOCUMENTATION.md) et lancer `make docs-check` avant de publier une PR qui modifie les consignes ou une skill.

## Consignes complémentaires

- Mettre à jour les README des dossiers touchés : rôle, liens vers les sous-dossiers
  (pas leurs README), fichiers et descriptions. Garder les guides spécifiques cohérents.
- `HANDOFF.md` décrit seulement la reprise actuelle ; `DECISIONS.md` garde les
  choix durables et leur pourquoi. Statuts vérifiés et limites datés, jamais de succès promis.
- Git et les PR archivent les anciennes versions : pas de fichier d'archives
  ni de recopie chronologique. Remplacer une décision en expliquant ce qu'elle supplante.
  Les guides actuels ne doivent pas affirmer une ancienne restriction.
- Les retours génériques utiles vont dans `docs/AGENT_FEEDBACK.md` avec exemple,
  règle et vérification ; pas de procès personnel ni de transcript privé.
  Déplacer un retour résolu vers un guide/test pertinent puis retirer l'entrée.
- Les plafonds de `docs/DOCUMENTATION.md` sont des maxima, pas des objectifs.
  Scinder par sujet utile plutôt qu'augmenter le budget ou multiplier les consignes globales.
