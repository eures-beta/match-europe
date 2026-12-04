# Domaine des rapprochements

Calcul explicable, décisions, confirmations et conversations. Les interfaces sont dans [www/matching/](../www/matching/) et [www/adviser/](../www/adviser/).

La présentation distingue points établis, critères évalués, incompatibilités,
inconnus et critères sans objet. Le composant `templates/matching/evidence.html`
et sa feuille `static/matching/evidence.css` sont partagés avec le conseiller,
sans modifier les calculs enregistrés ni les pondérations. Les points expérimentaux
sont consultables à la demande ; les critères compatibles et inconnus sont prioritaires.
Les liens ROME partagés donnent 5 points métier provisoires, puis la réponse
explicite du candidat affine cette partie à 10 ou 0. Les précisions métier sont
affichées à part, hors score. Les confirmations actuelles affinent le calcul ; une
autorisation distincte permet de conserver les réponses générales pour les futurs matchings.
Le choix candidat explicite « salaire à discuter » apporte les 5 points salaire,
avec un motif distinct d’une comparaison de montants ou d’un accord salarial.
Une durée fixe ≥ 35 h vaut temps plein sauf choix explicite contraire.

[Paquet applicatif](../) · [Architecture web](../../docs/ARCHITECTURE_WEB.md)

## Dossiers

- [management/](management/) — Commandes du domaine, indépendantes des pages web.
- [migrations/](migrations/) — Historique Django du schéma, conservé lors du déplacement des interfaces.
- [static/](static/) — Ressources du navigateur conservées à leur emplacement actuel.

Le dialogue candidat utilise `static/matching/candidate-conversation.css` :
palette EURES, bulles sobres et cadre téléphone sur ordinateur seulement.
- [templates/](templates/) — Templates du domaine conservés à leur emplacement actuel.

Le fragment `templates/matching/dialogue_history.html` partage le rendu des
réponses du fil actif et de l’historique replié lors d’une relance de disponibilité.

## Fichiers

- [__init__.py](__init__.py) — Déclare le paquet métier.
- [access.py](access.py) — Contrôle les rôles et objets accessibles pour le matching.
- [admin.py](admin.py) — Enregistre les modèles dans l’administration en consultation.
- [adviser_opinion.py](adviser_opinion.py) — Prépare un avis Albert soumis à validation du conseiller.
- [offer_review_services.py](offer_review_services.py) — Recueille les réponses par offre, les intérêts poste/employeur, les refus et l’accord de partage ; calcule l’avancement candidat sans dépendre de l’email.
- [review_email.py](review_email.py) — Envoie la proposition d’offre avec connexion personnelle, conserve le résultat du transport et contrôle les relances.
- [dialogue_albert.py](dialogue_albert.py) — Porte les consignes de conversation naturelle et adapte les clarifications au client Albert commun.
- [dialogue_journey.py](dialogue_journey.py) — Accord d’entrée, souhait de relance et clôture après lecture de l’offre, sans envoi automatique.
- [dialogue_services.py](dialogue_services.py) — Valide les propositions du dialogue, les confirmations groupées signées et leurs modifications de profil explicites.
- [employer_consent.py](employer_consent.py) — Questions employeur, décision explicite et contrôle des deux accords actuels avant ouverture du fil commun.
- [match_followup.py](match_followup.py) — Suivi partagé des mises en relation, échéances et relances ciblées ; [contrat](../../docs/MATCH_FOLLOWUP.md).
- [comparability.py](comparability.py) — Bornes calendaires et équivalents salariaux à partir des durées déclarées, sans arrondi avant comparaison.
- [engine.py](engine.py) — Calcule les critères et explications du rapprochement.
- [models.py](models.py) — Définit les données persistantes, dont JobOfferSupport et CandidateSupport, accompagnements partagés à cible unique.
- [presentation.py](presentation.py) — Prépare les libellés et données de présentation des résultats.
- [search_queue.py](search_queue.py) — Distingue recherches externes, calculs absents/périmés et informations insuffisantes.
- [services.py](services.py) — Orchestre calculs et décisions, dont les déclenchements après enregistrement d’une offre ou d’un profil candidat.
- [validation.py](validation.py) — Valide les données métier du rapprochement.

- [review_workflow.py](review_workflow.py) — Clôture, synthèses durables, prises en charge, décisions et refus répétés.
- [review_notifications.py](review_notifications.py) — Notifications minimales après commit, hors notes internes.

Contrat : [clôture et traitement conseiller](../../docs/REVIEW_HANDOFF.md).

Les [auteurs et leurs rôles](../../docs/MATCHING_AUTHORS.md) sont contrôlés en base :
conseillers explicites pour décisions/demandes, candidat déduit du profil pour
réponses et partage, auteur multirôle pour les messages.

La revue employeur `EmployerCandidateReview` est visible dans l’admin en métadonnées
seulement. La migration additive `0026` renomme le modèle, sa table et ses objets
PostgreSQL en place ; les données et la relation `agreement` sont conservées.
La migration `0027` précise le conseiller demandeur : `requested_by_adviser`,
avec colonne, clé étrangère, index et contrainte NOT NULL harmonisés.

- [match_lifecycle.py](match_lifecycle.py) — Étapes réelles du matching, planification et conclusion employeur/conseiller.

- [description_topics.py](description_topics.py) — Prépare au plus huit mentions techniques littérales du descriptif pour le dialogue candidat, hors score et hors catalogue. Cache par offre avec bail, citations vérifiées, invalidation sur changement de texte et état indisponible explicite. Aucun appel réseau dans les calculs ou sous les verrous de réponse.

Le composant partagé `templates/matching/evidence.html` affiche la note sur 100
directement, avant les critères évalués, sauf si le panneau conseiller la présente
déjà dans son en-tête ; seuls les détails des poids expérimentaux
sont repliables. Les inconnus et incompatibilités restent séparés de la note.

Le fragment `templates/matching/employer_offer_text.html` affiche le descriptif,
le profil recherché et les précisions employeur enregistrés, sans synthèse, dans
la lecture finale et la consultation des réponses.

`static/matching/dialogue-current-step.js` et `dialogue-position.css` positionnent
l’étape active sous l’en-tête à la reprise, sans empêcher de relire l’historique.

- [dialogue_scope.py](dialogue_scope.py) — Corrections générales confirmées dans
  le fil ; jeton lié au contexte, validation du profil et reprise des questions.
