# Matching : correspondances explicables

## Périmètre et accès

Le matching compare les profils candidats confirmés et les offres validées.
Il fonctionne en développement, recette et production, avec les comptes actifs
réels ou fictifs autorisés. Le matching est permanent. Il n’existe pas de restriction métier liée à
l'environnement, à l'adresse réseau ou à l'activation des e-mails.

La console `/matching/` est accessible à tout conseiller connecté et actif,
en consultation comme pour les actions POST, sans permission Django supplémentaire.
Tous les conseillers ont les mêmes droits métier.
Le calcul ne modifie ni l'offre ni le profil. Il n'envoie pas de message, de
notification, d'appel Albert ou d'autorisation de transmission.

## Actions du conseiller

« À traiter » distingue les rapprochements à valider, les candidats à rechercher
pour une offre et les employeurs à prospecter pour un candidat. Les compteurs
incluent les dossiers dont tous les rapprochements ont été écartés. Un dossier
retenu ou ayant encore un rapprochement à examiner n'est pas une recherche externe.
Un candidat doit avoir un compte actif et une adresse vérifiée ; une offre complète
rattachée à un établissement est éligible, même sans envoi externe.

Un calcul absent/périmé et des informations insuffisantes sont signalés explicitement,
sans conclure à une absence de correspondance. La fraîcheur réutilise l'empreinte
exacte du calcul (profil, offre, faits, date et règles). Le compteur de recherche
inclut ces dossiers à vérifier. Une pastille rouge indique les actions à traiter,
masquée à zéro ; une recherche en cours avec relance future reste visible dans
la liste mais ne compte pas avant son échéance. Une recherche sans date compte. Les listes ne déclenchent aucun calcul ni contact.
Le lien vers la console de matching permet de vérifier/recalculer les évaluations.

Le suivi « Recherche en cours » et la date de relance sont partagés entre conseillers,
avec auteur et date de mise à jour, sans changer les décisions de matching. Les
relances arrivées à échéance remontent en tête ; les recherches déjà commencées
restent visibles. `JobOfferSupport` accompagne une offre (`job_offer`) ;
`CandidateSupport` accompagne un profil candidat (`candidate_profile`). Chaque
relation est obligatoire et unique en base : au maximum un accompagnement partagé
par offre ou profil, sans propriétaire conseiller. `updated_by_adviser` est le dernier auteur.
`is_searching` indique la recherche en cours. La migration 0015 répartit les anciens
suivis entre les deux tables, en conservant identifiants, état, relance, auteur et date.
La copie et la suppression sont atomiques et verrouillent les tables sources contre
les écritures concurrentes ; arrêter les anciens workers pendant ce changement de schéma.
Les migrations publiées 0012–0014 restent inchangées. Le retour arrière conserve
également les données ; si de nouveaux accompagnements ont acquis des identifiants
identiques dans les deux tables, il refuse atomiquement la fusion des tables plutôt
que de perdre ou renuméroter des lignes. Réconcilier ces identifiants avant ce retour.
Aucun e-mail ni rappel automatique n'est envoyé.
Les conversations existantes restent accessibles dans leur rubrique.

Validation : `make test TESTS=tests.users.test_adviser_action_queue` et `make check`.

## Décisions métier validées dans cette conversation

- Une information absente ou non sélectionnée reste inconnue, pas incompatible.
- Une exclusion de paire exige une incompatibilité explicite et une exigence
  non négociable. Premier périmètre : horaires stricts, date limite impérative,
  autorisation indispensable explicitement non détenue à la date requise.
- Les autres écarts restent soumis à examen humain. Aucune exclusion au score.
- Le métier souhaité apporte un signal d’intérêt de 10 points, distinct des compétences. Les compétences déclarées
  ne sont jamais inférées d’un métier. Aucune équivalence ESCO/ROME automatique.
- Apprentissage séparé des acquis ; savoir-être sans points ni exclusion.
- Recalcul et décision humaine sont distincts. Un recalcul conserve le refus.
- Cible conversationnelle ultérieure : Albert revient vers le candidat sur
  une correspondance possible pour confirmer les points saillants. Une réponse
  contradictoire exige de préciser « cette offre » ou « de manière générale ».
  Une exception propre à l’offre ne remplace pas le profil. Silence et accord
  de transmission restent distincts. Aucun de ces dialogues n’est implémenté ici.

## Calcul et limites explicites

`matching/engine.py` est une fonction déterministe sans ORM ni réseau. Les
états sont `match`, `mismatch`, `unknown`, `not_applicable`. Chaque élément
porte un motif stable, une dimension et un éventuel blocage. Les codes de
questions des inconnus sont disponibles pour le futur dialogue, sans envoi.
Les explications FR/EN/DE sont produites séparément dans `presentation.py`.

**Grille expérimentale après la PR #250**, privilégiant les compétences à la
demande d’Eric : compétences 40, métier souhaité 10, langues 15, pays souhaité 15,
disponibilité/conditions 15, salaire 5. Aucun calibrage statistique revendiqué.
Les savoir-être restent hors score. Dans une dimension, le budget est partagé à
parts égales entre les éléments évalués. Ce choix reste à calibrer et versionner.
L’écran privilégie les critères compatibles, incompatibilités et inconnus ; les points
expérimentaux restent consultables à la demande, jamais comme un pourcentage
de réussite, un classement ou un seuil de rejet. Les absences n’apportent pas
de points et ne sont pas des preuves négatives. Les exigences explicitement
absentes n’apportent pas de bonus ; leur budget n’est pas redistribué.
La couverture donne des nombres d’exigences évaluables par dimension, pas une
probabilité ni une certification de la personne. Le score ne décide d’aucun envoi.

`review` signifie au moins une correspondance établie sans blocage confirmé.
Il s’agit d’un état pour l’opérateur, **pas d’un critère validé de sollicitation
candidat**. Aucun fait favorable donne `insufficient` ; un blocage donne `blocked`.
Ces états ne prouvent pas que toutes les exigences sont satisfaites.

Adaptation aux données existantes :

- `CandidateProfile.acquired_skills` et `occupation_skills` : seules les URI
  explicitement déclarées sont utilisées. Compétences employeur dans
  `JobOffer.data.occupationSkills`. Plusieurs métiers employeur restent à
  clarifier : seules leurs compétences prioritaires communes peuvent établir
  un rapprochement ; les autres restent inconnues, sans fusion en obligations conjointes.
  Un métier sans sélection de compétences reste pris en compte dans cette ambiguïté.
- Les niveaux linguistiques sont comparés par codes ISO et niveaux CECRL
  lorsque les exigences employeur structurées existent.
- Un pays souhaité commun établit uniquement cet alignement, pas un trajet
  réalisable ou un droit au travail. Un pays non choisi n’est pas un refus.
- Les dates absolues et « maintenant » sont comparables. Les délais sous un ou
  trois mois utilisent `availability_declared_on`, sans déplacer leur origine à
  chaque calcul. L’échéance suit les mois calendaires (dernier jour si nécessaire).
  Une date limite après la fenêtre est compatible ; avant, le début reste à
  préciser, sans inventer une date minimale ou une incompatibilité.
- Les créneaux employeur des exigences structurées désignent une présence requise
  dans chacun des créneaux, pas des rotations alternatives.
- Un permis absent d’une liste candidat reste inconnu. La preuve négative
  déclarée est explicitement valable à la date de prise de poste requise ;
  l’absence actuelle seule ne permettrait pas de conclure à cette absence future.
- Le temps plein/partiel proposé est comparé aux choix explicites du candidat.
  Un choix non coché reste inconnu. Ce critère partage le budget conditions de
  15 points avec les critères existants ; les poids de dimensions ne changent pas.
- Un écart linguistique ou salarial ne bloque pas. Les salaires horaires sont
  comparables directement. Pour chaque montant mensuel/annuel, sa propre durée
  hebdomadaire explicite est nécessaire. L’équivalent horaire utilise 52 semaines
  et 12 mois par an, avec comparaison exacte avant arrondi, même devise et même
  brut/net. Un minimum mensuel/annuel exige la même durée hebdomadaire côté offre :
  aucune proratisation du revenu minimum vers une autre durée. Une durée variable
  reste inconnue ; aucun taux de change ni conversion de brut/net. Le maximum de
  la fourchette indique une possibilité, pas une promesse.
- Seuls les formats exacts des choix guidés employeur sont projetés en exigences ;
  le texte libre reste inconnu. Aucune durée légale ou qualification temps plein
  n’est déduite d’un nombre d’heures ou d’un pays.

## Données et accès

Trois modèles de matching après consolidation des exigences dans l'offre :

- `CandidateOfferMatch` : paire unique candidat/offre, décision courante et faits explicitement déclarés ;
- `CandidateOfferReview`, `CandidateOfferReviewAnswer` et `CandidateProfileSharing` :
  examen de l’offre par le candidat, réponses par question et choix de partage
  distincts ; voir [les confirmations par offre](CANDIDATE_OFFER_CONFIRMATIONS.md).
- `MatchEvaluation` : résultat, version, date et empreinte des entrées ; aucune copie
  complète de profil ni coordonnées ;
- `MatchDecision` : événement de décision rattaché au calcul, daté, libellé d'opérateur explicite. Ce libellé ne remplace pas le contrôle d'accès
  du compte conseiller connecté.

Les exigences explicites appartiennent à `JobOffer.structured_requirements`,
validées dans `employers` : langues, pays, date, horaires, permis et salaire.
Aucune contrainte n'est inférée automatiquement d'un texte libre.
`employers.0006` ajoute ce champ, puis `matching.0004` copie les valeurs de
l'ancien `OfferRequirements` avant de supprimer sa table. Les offres, leurs dates,
les paires et leurs calculs restent intacts ; des valeurs contradictoires font
échouer la migration. Le retour arrière restaure les valeurs structurées dans
l'ancienne table, avec de nouveaux identifiants et dates techniques de ces lignes.
Les exigences sont aussi recopiées lors de la duplication explicite d'une offre.

La paire et les suppléments sont dans PostgreSQL. Les décisions ne sont pas
écrasées par le recalcul. Une décision exige la dernière évaluation et des
entrées inchangées (profil, offre, révision, suppléments, faits, règles, jour).
Les décisions sont sérialisées par verrou de paire. Les modifications concurrentes
futures des profils demanderont une stratégie de révision partagée avant production.
Le bouton « Retenir pour examen » reste indisponible si blocage, données périmées
ou aucune correspondance. Un refus peut être révisé explicitement par l’opérateur,
avec un nouvel événement. Aucun consentement ni transmission n’en découle.

Les accès sont contrôlés côté serveur ; calcul et décisions utilisent POST et
CSRF. Seuls les profils confirmés de comptes candidats actifs et les offres
validées de comptes employeurs actifs sont éligibles. Les noms et titres sont
affichés, pas les e-mails. L'administration reste limitée aux métadonnées en
lecture seule, sans suppression ou exposition des résultats et faits.

Pas de purge automatique ajoutée. Pour un usage durable,
fixer la rétention des évaluations, des confirmations et des événements. Les
suppressions de profil/offre entraînent celles des objets de matching associés.

## Installer et essayer

Un `.venv` et un `.env` propres au dossier, avec le Python déclaré dans
[`.python-version`](../.python-version) et PostgreSQL.
Dépendances : `make install-test`, `make install-quality`.
Pour une instance locale séparée : `make matching-db-init`, puis
`make matching-db-start` (loopback, port 55441). Cette instance utilise le rôle
local `matching_local`, authentification de recette sans mot de passe, jamais
à exposer sur le réseau. Définir `PGHOST=127.0.0.1`, `PGPORT=55441`,
`PGUSER=matching_local` et un `PGDATABASE` propre au dossier dans `.env`.
Définir une clé Django locale, `DJANGO_DEBUG=1`,
`DJANGO_ENVIRONMENT=local`, `EMAIL_DELIVERY_ENABLED=0`.

Puis `make db-create`, `make migrate`, `make matching-translations`,
`make run PORT=9041`.
Ouvrir http://127.0.0.1:9041/matching/ avec un compte conseiller actif.
Pour des scénarios fictifs dans une base de développement ou de recette dédiée,
activer explicitement `DEMO_ACCOUNTS_ENABLED=1`, garder les e-mails désactivés,
puis utiliser `make matching-seed`. Ce peuplement est distinct de l'accès métier.
Choisir ensuite une paire ou un scénario.
Le peuplement ne remplace pas les réponses ni les décisions existantes.
Scénarios : correspondances favorables, inconnus/apprentissage, date bloquante,
horaires bloquants, autorisation explicitement absente à la date requise.
Chaque profil et offre est un objet des applications actuelles, pas un calcul
sur une copie statique. Les scénarios conservent leur date de création ; recréer
une base jetable pour des exemples datés plus tard.

Arrêter le serveur avec Ctrl-C et la base dédiée avec `make matching-db-stop`.
Ne pas modifier ou arrêter les autres instances PostgreSQL de la machine.

## Vérification

- `make test TESTS=tests.matching` : logique, inconnus, trois blocages, langues/salaire,
  intérêt métier et alias officiels, conservation des décisions, conflits, accès et langues.
- `make test` : suite complète PostgreSQL des domaines actuels.
- `make check`, `make translations-check`, `make format-check`,
  `make format-html-check` : cohérence et formatage.

La validation métier des poids, une recette métier étendue et l’audit complet
d’accessibilité restent distincts de ces contrôles techniques.

## Présentation des résultats

La liste affiche le score sur 100, l'état du calcul et la décision humaine,
puis les sous-scores et explications au dépliage. La fiche distingue points
forts, incompatibilités explicites et points à confirmer. Une évaluation périmée
reste signalée. La consultation n'enregistre ni calcul ni décision.
Les poids restent expérimentaux, sans seuil automatique de rejet.

Les listes et fiches distinguent les points établis des nombres de critères
compatibles, incompatibles, à préciser et sans objet. « Critères évalués » compte
les critères compatibles et incompatibles parmi ceux applicables, sans donner
un pourcentage de compatibilité. Les informations manquantes ne valent pas refus ;
les critères sans objet n'apportent toujours aucun point et la note n'est pas
renormalisée. Le compteur est calculé à l'affichage, y compris pour les résultats
existants, sans réécriture ni recalcul. Une offre sans priorités de compétences
historique est signalée. Avant confirmation ou modification, l’employeur doit
sélectionner 1 à 5 compétences et 1 à 3 savoir-être par métier. Le brouillon de
préparation peut rester incomplet ; aucun choix n’est automatique.

## Déclenchement après enregistrement candidat

La création d’un profil vérifié, par invitation ou confirmation d’inscription,
et sa modification confirmée via `candidates.registration` programment le
matching après commit. Les brouillons et la simple consultation ne le lancent pas.
Le service compare le candidat aux offres actuellement éligibles ; une offre
supprimée, devenue inéligible ou révisée pendant le traitement est ignorée.
Les évaluations identiques sont réutilisées et les décisions humaines conservées.
Comme pour une offre enregistrée, le traitement est synchrone après commit, sans
file de tâches ni relance automatique : une erreur est journalisée sans annuler
l’enregistrement du profil. Le temps de traitement augmente avec le nombre d’offres.
Ce déclenchement ne rattrape pas à lui seul les profils déjà enregistrés avant
son installation ; une nouvelle modification confirmée les fera recalculer.

## Suite de la PR #250 : priorités et intérêt métier

Version du calcul : `declared-offer-v4`. Le choix d’un métier exprime un intérêt,
pas la possession de toutes ses compétences. Seules les références métier
explicitement sélectionnées sont comparées ; intitulés libres et clés historiques
des sélections de compétences ne prouvent pas cet intérêt. Les alias exacts
conservateurs de `occupations.unified` comptent une fois. Un projet ouvert,
un autre métier ou une référence inconnue restent à confirmer, sans incompatibilité.

Les compétences sont les priorités choisies explicitement, non un inventaire
exhaustif des exigences ou acquis. Les identifiants communs donnent des points ;
une case non cochée reste inconnue. Aucun lien métier ROME–ESCO ne crée de lien
entre compétences et aucun rapprochement par libellé n’est ajouté. Cela laisse
à confirmer des compétences similaires exprimées avec deux identifiants distincts.
Les compétences déclarées restent transférables entre métiers.

L’intérêt métier est reconfirmé dans la revue candidat, avec un libellé lisible ;
les compétences du catalogue étendu y sont également nommées. Le changement
du projet invalide sa confirmation métier sans effacer les autres réponses.
Les versions et poids entrent déjà dans l’empreinte : les anciens calculs
sont périmés, sans suppression de l’historique ou des décisions. Pas de recalcul
global ni d’envoi déclenché par cette évolution ; droits et trois blocages explicites
restent identiques. Aucun changement de schéma ni migration.

## Raccordement des choix employeur au calcul

`employers.matching_requirements.for_matching` complète les exigences explicites
avec les formats exacts des choix guidés déjà enregistrés (FR/EN/DE) : langues
avec niveaux, salaire avec unité/devise/brut-net, date précise ou début immédiat.
Un code pays explicite est conservé ; aucune localisation n'est déduite d'une ville.
Les suppléments structurés ont priorité, y compris une absence d'exigence.
Le texte libre, ambigu ou accompagné d'une source non interprétée reste inconnu.
Aucune compétence, équivalence métier ou contrainte obligatoire n'est inventée.
Un début immédiat des deux côtés est compatible. Les choix guidés de durée
hebdomadaire fixe et de temps plein/partiel sont projetés sans déduire l’un de
l’autre. Le salaire est comparable selon les règles de durée ci-dessus.

La projection est utilisée par le calcul et la revue candidat sans réécrire les
offres, profils, décisions ou anciennes évaluations. La version invalide les
anciens calculs ; leur actualisation reste explicite. Aucun recalcul global.

## Conservation des nouvelles bases de comparaison

La migration additive candidat `0012` ajoute `availability_declared_on` et
`salary_weekly_hours`, nullable sans remplissage historique. La date de déclaration
est fixée à la demande d’inscription confirmée ; une modification sans réponse à
la disponibilité ne la décale pas. Une nouvelle réponse ou un changement de
disponibilité la renouvelle. Les anciennes données sans date restent à préciser.
Le candidat peut indiquer les heures hebdomadaires correspondant à son minimum
mensuel/annuel ; faute de durée, aucun équivalent n’est inventé.
La version `availability-hours-pay-v5` rend les anciens calculs périmés sans les
écraser, recalcul global, changement de décision humaine ou transmission.

## Métiers liés à examiner

La version `job-details-confirmations-v9` remplace l'absence de points de v6 :
des liens officiels ESCO/ROME (exact, proche, large ou étroit) vers une même fiche
ROME donnent 5/10 provisoires. Les 5 autres points restent à confirmer. Ce lien
ne prouve aucune compétence. Un intérêt explicite confirmé vaut 10/10 ; un refus
explicite vaut 0. Aucun rapprochement lexical ni appel Albert dans le calcul.
Les réponses actuelles de la conversation affinent aussi les autres critères ;
les réponses périmées sont ignorées et les décisions humaines restent conservées.

## Salaire explicitement à discuter

La version `salary-discussion-v7` attribue les 5 points salaire lorsque le candidat
a explicitement choisi « à discuter », même si le montant employeur manque.
Cette règle remplace l’état inconnu pour cette seule réponse ; elle ne vaut pas
acceptation du montant proposé. Une réponse absente reste inconnue et un minimum
explicite conserve les comparaisons de montant, devise, brut/net et durée.
Les autres poids restent inchangés ; les anciens calculs restent conservés et
deviennent périmés, sans recalcul global ni changement de décision humaine.

## Pays de travail et durée fixe

La version `country-full-time-v8` traite une durée hebdomadaire fixe d’au moins
35 heures comme du temps plein si aucun choix explicite plein/partiel n’est fourni.
Un choix explicite reste prioritaire ; moins de 35 heures ne devient pas
automatiquement du temps partiel et une plage variable ne devient pas une durée fixe.
Le motif distingue cette règle de la déclaration explicite.
Le pays est sélectionnable (FR/LU/BE/DE ou à préciser) dans la relecture partagée
employeur/conseiller et l’édition employeur. Le choix est conservé dans `data.country`
et remplace un éventuel ancien supplément pays lors d’une édition explicite.
Sans choix, le pays reste inconnu ; aucune ville n’est convertie automatiquement.
Les valeurs source historiques sont préservées à la relecture et restent à confirmer.
Aucun remplissage en masse ni migration ; recalcul explicite des anciens résultats.

## Précisions métier et réponses réutilisables

Les connaissances ESCO sont proposées à part des cinq compétences et trois
savoir-être. Une extension versionnée chauffage (I1308/I1316) associe équipement
(gaz, fioul, bûches, pellets, PAC) et intervention ; citer une énergie ne suffit
pas à déclarer la maîtrise d'une intervention. L'offre distingue indispensable,
un plus et formation possible ; le candidat autonomie, accompagnement, apprentissage
et jamais pratiqué. Une absence reste inconnue. Ces précisions sont hors score
et ne déclenchent aucun rejet automatique. Voir [le catalogue](COMMON_OCCUPATION_SKILLS.md).

Albert peut proposer des choix depuis le descriptif, avec extrait justificatif et
validation explicite. Pendant la conversation, les réponses restent liées à l'offre.
Une case distincte autorise la conservation d'une réponse générale métier, compétence
ou précision dans `CandidateProfile.matching_answers`, pour les prochains calculs.
Aucun souhait sur les conditions de l'offre n'est généralisé automatiquement.
Le candidat voit et peut retirer ces réponses dans son profil. Les confirmations
propres à chaque offre et l'accord de transmission restent distincts.

## Mentions du descriptif hors catalogue

Les formulaires gardent le catalogue commun candidat/employeur. Lorsqu’une revue
est ouverte, Albert peut extraire au plus huit mentions techniques explicites des
missions et du profil recherché, même absentes du catalogue. Chaque libellé est un
extrait littéral et comporte une citation vérifiée ; aucune maîtrise, exigence,
importance ou compétence de catalogue n’en est déduite. La validation prouve la
présence du texte, pas la pertinence sémantique du choix du modèle.

Ces mentions deviennent des questions d’expérience dans le dialogue candidat et
le formulaire guidé, avec citation et avertissement hors score. Pas de points,
de pénalité, de rejet ou d’alerte de trois refus lié à ces mentions. Une réponse
absente reste inconnue ; un accompagnement ou un apprentissage peut être expliqué
dans la réponse sous conditions. Oui/non ne se conserve dans le profil qu’avec
la case distincte de réutilisation. Une prochaine offre avec le même libellé
littéral peut rappeler cette réponse, mais demande sa reconfirmation. Aucun
rapprochement par synonyme, traduction, matériau ou équipement voisin.

`JobOffer.conversation_topics` est un cache interne partagé, versionné et invalidé
par les champs source, la méthode/modèle et le mode de simulation. Appels externes
hors transactions ; un bail empêche les appels simultanés et les retours périmés.
Échec explicite, sans invention ; nouvel essai après cinq minutes. Le calcul du
score et la validation d’une réponse n’appellent jamais Albert. La migration
employers.0014 ajoute seulement ce cache vide, régénérable ; offres, réponses et
consentements historiques restent conservés. Une modification du descriptif
invalide les confirmations des mentions concernées, sans invalider les autres
questions inchangées. Les poids restent ceux de v9.
