# Interface matching

Pages de rapprochement, confirmations par offre et conversations partagées.

[Retour à la couche web](../) · [Architecture](../../../docs/ARCHITECTURE_WEB.md)

## Fichiers

- [__init__.py](__init__.py) — Déclare le paquet Python, sans modèle ni effet au chargement.
- [offer_reviews.py](offer_reviews.py) — Présente les conditions d’une offre et recueille les réponses du candidat.
- [conversations.py](conversations.py) — Présente les conversations partagées et contrôle leurs accès ; ouvre le fil sur décision du conseiller après les deux accords actuels.
- [dialogue.py](dialogue.py) — Présente le dialogue de clarification candidat avec validation humaine.
- [dialogue_content.py](dialogue_content.py) — Prépare les formulations candidat, les exigences lisibles et les niveaux de langue sans modifier les preuves enregistrées.
- [urls.py](urls.py) — Associe les URL existantes aux vues, sans changer leur nom public.
- [views.py](views.py) — Traite les requêtes de ce parcours et prépare les réponses.

`/matching/<id>/` et `/matching/<id>/review/` conservent leurs deux vues distinctes : détail général et décision conseiller.

Le suivi conseiller est `/matching/offer-reviews/<id>/` ; la préparation de
conversation est `/matching/offer-reviews/<id>/conversation/` et son fil partagé
est `/matching/conversations/<id>/`. Les identifiants des deux premières routes
sont ceux de la confirmation par offre ; le dernier est celui de la conversation.

Le suivi candidat et les décisions conseiller suivent le [contrat de clôture](../../../docs/REVIEW_HANDOFF.md) ; `offer_reviews.py` expose les remises, compléments et choix de révision du profil.

L’affichage du temps de travail accepte le format structuré actuel et le texte
des anciens historiques, sans réécrire les réponses ni leurs instantanés.

Le [consentement employeur](employer_consent.py) se prépare depuis le suivi
conseiller. L'employeur retrouve la demande nominative dans son tableau de bord.
Les réponses sur le contact antérieur et les conditions sont enregistrées avant
la décision de mise en relation. La demande est rattachée à une autorisation
candidat précise et son accès cesse si celle-ci est retirée ou devient périmée.

Après le oui explicite de l’employeur, le conseiller relit le premier message
et ouvre directement le fil commun. Aucun nouvel accord candidat n’est demandé.
Un refus, une condition à revoir ou un accord périmé bloque l’ouverture, y compris
par les anciens écrans. Les fils déjà ouverts restent consultables.

Les confirmations métier/compétence/précision proposent une case distincte de réutilisation dans le profil. Les réponses actuelles recalculent le matching ; l’accord de transmission demeure séparé.

À l’ouverture de la conversation ou du formulaire guidé, les mentions techniques du descriptif sont préparées hors des transactions de réponse. Les citations, leur statut hors score et les rappels volontaires sont affichés ; les accès et réponses périmées gardent les contrôles habituels.

- [dialogue_scope.py](dialogue_scope.py) — Question de portée, relecture des
  modifications et champs nécessaires à la correction sans quitter le fil.
