# Confirmations candidat par offre

## Modèles et relations

La mise en relation à trois utilise `CandidateOfferConversation` : zéro ou une
conversation par `CandidateOfferReview`, liée par `offer_review` (accès inverse
`candidate_offer_conversation`). Ses messages sont des
`CandidateOfferConversationMessage`, liés par `conversation` et accessibles via
`messages`. Le nom des tables suit celui des modèles :
`matching_candidateofferconversation` et
`matching_candidateofferconversationmessage` ; la colonne de revue est
`offer_review_id`. Les vues sont dans `www/matching/conversations.py`.
La migration `0009_candidate_offer_conversation_names` renomme en place les objets
PostgreSQL et les métadonnées administratives. Les identifiants, textes, dates,
états, participants et abonnements aux permissions restent conservés, y compris
au retour arrière. Les anciens noms ne subsistent que dans l’historique de
migrations et les tests qui reconstruisent cet ancien état. Vérification :
`make test TESTS=eures_beta.matching.tests.test_shared_conversation_migration`.

- `CandidateOfferMatch` représente le rapprochement unique candidat–offre.
- `CandidateOfferReview` représente l’examen de cette offre par le candidat,
  ouvert par un conseiller : zéro ou un examen par rapprochement.
- `CandidateOfferReviewAnswer` conserve les réponses aux questions et leurs
  versions : plusieurs réponses par examen.
- `CandidateProfileSharing` conserve les choix successifs d’autoriser ou refuser
  le partage du profil avec l’employeur de cette offre. Il ne signifie pas que
  le partage a effectivement eu lieu.

L’accès inverse depuis le rapprochement est `candidate_offer_review`. Les champs
de relation `pair` et `request`, ainsi que `answers` et `agreements`, gardent leur
structure et les mêmes identifiants. Les routes publiques restent identiques.

La migration `matching.0006_candidate_offer_model_names` renomme les quatre
modèles dans l’état Django et conserve les tables physiques historiques
`matching_matchpair`, `matching_confirmationrequest`, `matching_confirmationanswer`
et `matching_transmissionagreement`. Elle conserve aussi les identifiants des types
de contenu et permissions administratives, en actualisant leurs noms ; aucune
permission supplémentaire n’est requise pour les actions des conseillers.
Des métadonnées concurrentes incompatibles provoquent un refus explicite.

Les migrations déjà publiées et les fixtures qui représentent un ancien schéma
gardent leurs anciens noms : ne pas les réécrire. Le retour arrière restaure les
noms précédents sans supprimer les réponses, choix, relations ou dates.

## Fonctionnement

La PR #162 s’appuie sur les paires candidat–offre du matching. Le portefeuille
d’équipe et son modèle de données (#161) sont reportés.

Tout conseiller connecté et actif peut ouvrir le détail d’une paire
éligible, demander une confirmation et lire le récapitulatif. Tous les
conseillers ont les mêmes droits, sans permission Django supplémentaire.
Une demande apparaît dans l’espace
privé du candidat propriétaire. Elle porte sur un profil vérifié et une offre
validée. La perte de l’éligibilité de la paire ferme cet accès.

Le candidat répond pour cette offre, y compris lorsque son profil paraît
compatible. Les créneaux sont indépendants. Les informations manquantes côté
employeur restent à clarifier avec l’employeur. Les réponses actuelles affinent le score sans modifier la décision humaine.
Seule une confirmation distincte autorise la conservation d’une réponse générale
métier, compétence ou précision métier pour les prochains matchings. Les réponses
aux conditions de l’offre ne sont pas généralisées. Le candidat peut retirer les
réponses conservées depuis son profil ; ses réponses passées aux offres restent tracées.
Un autre changement général renvoie vers l’édition du profil, validée séparément.

L’autorisation de transmission est recueillie séparément et peut être retirée.
Elle devient périmée si les réponses ou les informations pertinentes changent.
La sollicitation et l’accord ne déclenchent aucun envoi à l’employeur ni accès employeur.
La clôture et le suivi partagé suivent [le contrat actuel](REVIEW_HANDOFF.md).
Les pages sont privées et les formulaires protègent contre les réponses périmées.

La migration `matching.0005_offer_confirmations` crée les demandes, réponses et
accords sur une installation vierge. Elle reconnaît aussi l’ancienne migration
`0003_confirmationrequest_confirmationanswer_and_more`, déjà exécutée dans
certaines recettes avant le réagencement de la pile.

Dans ce cas, elle vérifie les trois tables : colonnes et types, nullabilité,
identités et valeurs par défaut, clés primaires, unicité, clés étrangères et
index. Si le schéma correspond, Django conserve les tables, leurs données,
identifiants et séquences, puis enregistre normalement la nouvelle migration.
L’ancien enregistrement est conservé. Aucun `--fake` ni effacement n’est requis.
Un schéma partiel, incompatible ou sans cet historique précis est refusé.

Le retour arrière d’une migration ayant repris le schéma historique conserve
ces tables et leur ancien historique ; une installation neuve conserve le retour
arrière habituel avec suppression des trois tables nouvellement créées.

`make test TESTS=tests.matching.test_confirmation_migration` reproduit l’ancien schéma à partir de sa
migration figée, avec des données non vides. Il vérifie leur conservation,
l’aller-retour, les séquences, la création vierge et le refus des divergences.

Utiliser `make test TESTS=tests.introductions.test_offer_reviews` pour les tests ciblés, `make test` pour
la suite PostgreSQL et `make check` pour les contrôles Django et de migration.

Les anciennes tables conservées lors du renommage initial sont ensuite renommées
en place par les migrations d’harmonisation ; voir [les noms actuels](MODEL_NAMING.md).
