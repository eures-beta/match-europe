# Dialogue privé candidat avec Albert

## Parcours et consignes

Après une demande du conseiller, le candidat examine une offre dans son espace
privé. Le serveur choisit les étapes ; Albert accompagne les réponses libres.

1. Présenter Albert et « Eric Barthélémy, conseiller France Travail », puis le
   poste et le lieu. Demander quelques minutes et attendre un oui explicite.
   Un report demande quand recontacter ; le souhait est enregistré et visible
   au conseiller, sans programmer de relance automatique.
2. Introduire le poste dans une phrase et reconfirmer l’intérêt ou le métier
   recherché à partir des déclarations explicites du profil.
3. Vérifier les conditions déterminantes. Les déclarations restent un point de
   départ, pas une confirmation pour cette offre. Un refus de la date ouvre
   immédiatement la question de disponibilité, avant la suite.
4. Ne pas interroger sur une langue unique. Pour plusieurs langues, décrire les
   capacités attendues puis indiquer le niveau européen entre parenthèses.
   Une langue non demandée ne devient ni une réponse positive ni une réserve.
5. Après les questions, proposer de lire l’offre complète ou de continuer sans
   la lire, sans récapitulatif des
   réponses dans le fil. Les réponses et réserves restent accessibles et
   modifiables depuis l’offre dans le tableau de bord candidat.
6. Demander explicitement la mise en relation après ce choix de lecture. Expliquer
   les points à sonder auprès de l’employeur, puis la validation d’Eric Barthélémy
   et l’invitation à une conversation à trois si elle est validée. Aucun envoi
   automatique ni accord employeur déduit.

Le prompt `matching/dialogue_albert.py` demande des phrases courtes, naturelles,
une seule question utile à la fois et des relances liées aux mots du candidat.
Pas de flatterie, de pression, de répétition mécanique ou de réponse inventée.
Une hésitation n'est pas un oui ; une réserve reste une réserve. Une information
absente de l'offre est à préciser par le conseiller, jamais à inventer.

Un refus du poste ou de l'employeur arrête la proposition, sans modification du
profil ni effacement de la décision conseiller. Le candidat peut corriger sa réponse.
Une demande de précision sur le poste ou l'employeur reste à confirmer. L'employeur
non identifié empêche une autorisation de transmission ; une réserve employeur
explicite peut rester dans le résumé soumis à la décision humaine.

## Garanties de l'application

La conclusion reprend les réserves en phrases, sans libellés techniques de date.
Un refus général du week-end couvre les créneaux du samedi/dimanche déjà refusés.
Une réponse conditionnelle reste un point à discuter, jamais une impossibilité
inventée. Le texte explique le sondage employeur et le retour d’Eric Barthélémy.

Un refus d’une condition de travail demande dans le fil s’il concerne
ce poste ou le profil général. « Seulement pour ce poste » conserve le profil.
« En général » prépare une correction explicite à confirmer avant l’enregistrement,
puis reprend le parcours. Les retraits et ajouts sont présentés séparément ;
les ajouts dérivés des créneaux choisis sont expliqués. L’historique ne dit
« retiré » ou « ajouté » qu’après confirmation et enregistrement.
La proposition signée expire après quinze minutes et
lie le candidat, l’offre, le profil et les réponses actuelles. Aucun accord de
transmission n’est conservé comme actuel si son contexte a changé.
Si le profil exclut déjà cette condition, demander confirmation de la portée sans
réécrire le profil ni annoncer un retrait fictif. La confirmation reste historisée.
Si retirer un créneau laisse les disponibilités vides, le candidat renseigne les
créneaux restants dans le fil ; les ajustements de conditions horaires associés
sont également montrés dans la confirmation. Rien n’est inventé ni enregistré
au seul clic « En général ». Le choix et la confirmation restent dans l’historique.

À chaque chargement et reprise, l’étape active se place sous l’en-tête fixe.
L’historique reste au-dessus et se consulte en remontant librement. Le placement
attend la restauration du navigateur et fonctionne avec le défilement interne
sur ordinateur ou celui de la page sur mobile. Le titre actif reçoit le focus.

Le serveur bloque les questions avant l’accord de disponibilité, l’offre complète
avant les réponses et le consentement final avant le choix de lire ou de passer.
`CandidateOfferReview.dialogue_progress` conserve ce parcours, le souhait de
relance et une éventuelle question finale au conseiller (migration additive 0035).
Les historiques et profils existants ne sont pas réécrits. L’employeur identifié
reste nécessaire au consentement. Les réserves sont conservées pour examen humain.
Le conseiller peut sonder l’employeur dès la prise en charge ; la création de la
conversation à trois exige toujours la validation et les deux accords actuels.
La lecture de l’offre est facultative ; le choix de passer est enregistré sans
prétendre que le candidat l’a lue. La case attestant la lecture est retirée.
Le lien de tableau de bord revient seulement après la décision finale.
L’offre complète affiche d’abord le descriptif et le profil recherché enregistrés
par l’employeur, intégralement et sans génération par Albert, ainsi que ses
précisions libres. Les critères internes du matching ne sont pas affichés dans
la lecture finale côté candidat.
Un descriptif absent est signalé, jamais remplacé par un texte inventé. Il s’agit
du contenu enregistré dans l’offre, pas d’une restitution du PDF importé d’origine.

Les niveaux sont reformulés d’après la [grille du Conseil de l’Europe](https://www.coe.int/en/web/common-european-framework-reference-languages/table-1-%20cefr-3.3-common-reference-levels-global-scale).

Un refus de la date de début propose une disponibilité libre ou « Date à discuter
avec mon conseiller ». Cette réponse est propre à l’offre, sans mise à jour du
profil ni accord de transmission. Les anciennes réponses ne sont pas réécrites.
Les consignes du modèle cadrent ses relances ; elles ne remplacent pas ces contrôles.

L’interlocuteur affiché est provisoirement « Eric Barthélémy, conseiller France Travail » ;
cela ne modifie ni les droits ni l’affectation des dossiers. La relance de
disponibilité suit aussi un refus en texte libre après sa confirmation.
Les suggestions de revue du profil issues de refus répétés restent dans la relecture
du tableau de bord, sans interrompre le dialogue.

Le clic « Non » à la date est enregistré immédiatement et ouvre la relance avant
toute autre étape. Une disponibilité précisée ensuite est rattachée à ce refus
dans le fil. Lors de la reprise d’un ancien échange, les réponses enregistrées
plus tard restent repliées sous la relance, sans réécriture des événements.

L’intérêt pour le poste est posé séparément des compétences. Les activités déjà
déclarées acquises sont proposées par groupes de cinq au maximum : le candidat peut
confirmer tout le groupe ou préciser chaque activité. Les activités nouvelles ou à apprendre sont posées une par une dans le fil,
avec des boutons explicites : autonomie, besoin d’aide ou de formation, pas
encore réalisé. Aucun formulaire parallèle ni lien « En parler avec Albert ».
Une précision sur une activité déjà déclarée ouvre sa question dans le même fil.
Une réponse actuelle n’est pas redemandée ; une précision technique est introduite
comme telle, sans déduire une maîtrise technique d’une compétence générale.
L’historique conserve le regroupement des confirmations acquises.
Le jeton signé lie les activités affichées, leurs empreintes, le candidat et le
contexte. L’enregistrement est atomique, sans modification implicite du profil ni
autorisation de transmission. Une formation nécessaire reste une réserve.

Propriété, rôle candidat actif et profil vérifié, CSRF, quotas, signatures et
empreintes du contexte sont vérifiés côté serveur. Les réponses et consentements
restent liés à l'offre et deviennent périmés si le contexte pertinent change.
Les anciens consentements ne dispensent pas de répondre à la nouvelle question
employeur. Les réponses utilisent
`CandidateOfferReviewAnswer`, la permission `CandidateProfileSharing`.
Le suivi durable est décrit dans [le contrat de clôture](REVIEW_HANDOFF.md).

Albert ne choisit pas la prochaine étape et ne dispose d'aucun outil d'écriture,
de score, d'envoi ou de transmission. Une réponse libre est une proposition à
relire et confirmer. Les modifications générales autorisées passent par le
brouillon de profil puis par ses formulaires et sa validation explicite.
Le poste et l'employeur ne peuvent pas produire de modification générale.
Les champs proposés exigent une preuve exacte dans les paroles du candidat ;
cette preuve ne remplace pas la relecture sémantique humaine.

## Données et transport

Client commun `integrations.albert`, JSON borné, sans outils ni streaming.
Le contexte contient la langue, la question, les conditions correspondantes,
les déclarations utiles et les échanges de cette condition ; pas le profil entier
ni les coordonnées candidat. Les compétences communes sont des références
traçables ; la question affichée contient leurs libellés traduits.
Pour la question employeur, son nom enregistré est nécessaire au dialogue.

Historique signé de quinze minutes, au plus six messages historiques et 2000
caractères de paroles candidat ; six tentatives réseau par quinze minutes.
Délai de 25 secondes, réponse limitée à 20 ko et 1800 tokens ; pas de relance
automatique. Une réponse hors schéma ou indisponible renvoie vers le formulaire
guidé sans écriture. Les messages sont échappés, HTML et liens modèle refusés.

Même parcours en local, recette et production avec le service configuré.
`ALBERT_SIMULATED=1` choisit explicitement le simulateur et interdit l'appel réel ;
sinon une clé privée est requise. Les tests automatisés simulent le transport.
Les textes libres peuvent contenir des données sensibles ; conservation, purge
et cadre de traitement doivent être évalués pour l'usage réel.

## Vérifications

- `make test TESTS=tests.matching` : parcours complets, refus, réserves, consentement,
  contexte modifié, droits, CSRF et transport simulé en FR/EN/DE.
- `make check`, `make format-check`, `make format-html-check`,
  `make translations-check translations-compile` : contrôles communs.
- `make run PORT=9045` : essai local avec la configuration du worktree.
- `make dialogue-live-evaluate` : évaluation réelle explicitement choisie, six
  échanges fictifs au plus, sans base. Consomme le quota du service.

Les tests simulés ne prouvent ni le ton du modèle réel, ni sa disponibilité,
ni l'absence d'hallucination. Un essai métier réel et une vérification sur téléphone
restent distincts de la validation automatisée.
