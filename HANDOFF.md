# Reprise — précisions métier et confirmations

Branche locale `codex/matching-evidence-occupation`, worktree
`/Users/ericbarthelemy/Documents/EURES-beta-matching-evidence`, base main après #312.
Aucun push, PR, fusion ni déploiement demandé pour ce lot.

## Comportement livré localement

- Salaire explicitement à discuter : 5/5 ; durée fixe ≥ 35 h : temps plein sauf
  indication contraire ; pays choisi explicitement dans la relecture et l’édition.
- Liens officiels entre métiers : 5/10 provisoires, puis réponse candidat : 10 ou 0.
  Les six poids restent 40/10/15/15/15/5, sans renormalisation des inconnus.
- Précisions métier distinctes des 5 compétences et 3 savoir-être : connaissances
  ESCO et extension chauffage I1308/I1316 (équipement + intervention, techniques).
  Rubrique facultative repliable et filtrable, hors score et sans rejet automatique.
- Albert propose des choix étayés par des extraits ; cases précochées dans la liste
  de propositions puis ajout explicite, sans écrasement des choix existants.
- La conversation affine le matching à partir des réponses actuelles. Une case
  distincte permet de conserver une réponse générale métier/compétence/précision.
  Le candidat peut retirer ces réponses dans son profil. Accord de partage distinct.
- Tout conseiller actif peut compléter une offre d’employeur actif et consigner sa
  confirmation téléphonique. Confirmateur, déposant et propriétaire sont distincts.

## Données et limites

Migrations additives candidates.0013 et employers.0013 : JSON `technical_details`
et `matching_answers` vides ; `confirmed_by_adviser` nullable, rôle contrôlé.
Aucun remplissage de données réelles ni modification du cas TEST Eric / AL Intérim.
Catalogue chauffage pilote versionné ; les autres métiers utilisent leurs connaissances
ESCO, sans prétendre couvrir tous leurs équipements ou techniques.
Albert réel non sollicité : simulation explicite en navigateur, API simulée en tests.

## Vérification

Suite PostgreSQL : 1 129 tests, 9 ignorés, sans échec ; puis 115 régressions
ciblées réussies après les derniers ajustements. 54 tests JavaScript réussis.
Contrôles Django, migrations, format, budgets et traductions FR/DE réussis.
Recette candidat locale : précision entretien gaz autonome conservée après navigation.
Recette conseiller : offre sans déposant, propositions 5+3 et entretien gaz, ajout
explicite, France, confirmation datée et recalcul vérifiés. Recette candidat :
réponse métier conservée volontairement puis retirée du profil, historique préservé.

Serveur local sur `http://127.0.0.1:9072/`, base fictive propre au worktree.
E-mails désactivés et `ALBERT_SIMULATED=1` dans le `.env` ignoré. Pour les tests,
neutraliser la simulation et activer les métriques attendues par leurs tests :
`make test 'MANAGE=$(LOAD_ENV) ALBERT_SIMULATED=0 REQUEST_METRICS_ENABLED=1 "$(PYTHON)" manage.py'`.
Voir [matching](docs/MATCHING.md), [catalogue](docs/COMMON_OCCUPATION_SKILLS.md),
[dépôt conseiller](docs/ADVISER_OFFER_DEPOSIT.md) et [confirmations](docs/CANDIDATE_OFFER_CONFIRMATIONS.md).
