# Recette jetable — assistant conseiller Albert

**Ne jamais fusionner cette branche de test ni la déployer en production.**
Le laboratoire est un outil de démonstration isolé (pas un parcours métier).
Il utilise exclusivement un compte conseiller fictif dans une base de recette
ou locale, avec envoi réel d'e-mails désactivé. Aucun modèle et aucune migration.
Le texte fictif saisi est envoyé à Albert API avec le transport partagé.
La conversation est conservée uniquement dans la mémoire de l'onglet. La
reconnaissance vocale propose Whisper Large V3 via Albert API (option par
défaut), et la reconnaissance du navigateur pour comparaison. La synthèse
vocale reste celle du navigateur. Les prises de parole de 25 secondes maximum
sont encodées côté client en WAV mono 16 kHz, transcrites via Django avec
la configuration Albert existante, et ne sont pas stockées par Match Europe.
Ne jamais saisir de données réelles.

## Tester

1. Sur la recette HTTPS, ouvrir `/adviser/albert-lab/`. Si nécessaire, choisir
   « Laboratoire vocal Albert » dans le sélecteur de comptes de démonstration.
2. Choisir GPT-OSS 120B ou le modèle configuré. Confirmer l'usage de données
   fictives, puis écrire ou parler. Avec Whisper, cliquer sur Microphone pour
   enregistrer une prise de parole puis cliquer à nouveau pour terminer.
   En mains libres, une pause déclenche automatiquement la transcription
   puis l'envoi du texte ; sinon, relire et corriger le texte avant envoi.
   Le bouton d'arrêt annule l'enregistrement ou l'envoi audio en cours.
   En mains libres, une pause de 1,7 s après la parole déclenche la
   transcription ; seuil de détection adapté au bruit. Le micro autorisé
   reste en veille (piste désactivée, aucune capture) entre les tours et
   est libéré à l'arrêt, à la perte de consentement ou quand l'onglet est masqué.
   Utiliser Chrome ou Safari sur HTTPS. Les autorisations et compatibilités
   dépendent du navigateur ; le texte reste disponible.
   Déplier « Choisir la voix et le débit » pour comparer les voix disponibles
   sur l'appareil à l'aide d'un extrait. Les voix locales améliorées sont
   préférées en mode automatique si elles sont exposées par le navigateur ;
   une voix en ligne est un choix explicite. Ce n'est pas une nouvelle API
   de synthèse neuronale.
3. Jouer un serveur près de Jarny (trois ans d'expérience, dernière expérience
   il y a deux ans, sans coupures, 2 000 € nets, voiture/train une heure).
   Vérifier naturel, précision des questions, ouverture transfrontalière et
   restauration collective. Donner les compétences plutôt que les supposer.
4. Si intéressé par une piste, demander une présentation du profil. Le brouillon
   employeur apparaît séparément. Donner l'accord fictif dans l'interface et
   écrire la réponse employeur (18 h-minuit, 30 h du mardi au samedi,
   2 500 € brut, stationnement à confirmer). L'assistant revient au candidat.
   Aucun message n'est réellement transmis, aucun CV n'est téléchargé.
5. Poser les questions sur les allocations, coûts de trajet et revenu disponible.
   Les montants, entreprises et trajets du catalogue sont des hypothèses
   d'évaluation, pas des offres/droits réels ni des recherches en ligne.
   Vérifier qu'Albert distingue faits, hypothèses et inconnus.
6. Recommencer avec l'autre modèle. Le référentiel d'entretien privilégie une
   information ou une piste concrète, une seule question si nécessaire, et
   évite le questionnaire. Le montant net illustratif de cette offre n'est
   fourni au modèle qu'après les conditions fictives correspondantes de
   l'employeur. Le repère 40 h est distinct de toute offre.
   Observer le temps de réponse HTTP affiché,
   le ton, les oublis, le nombre de relances, les erreurs et la durée vocale.

La limite par worker (cinq tours/minute et 90/heure, au plus deux appels
modèle par tour) protège la recette partagée. La transcription a une limite
indépendante de huit appels/minute et 120/heure. La fermeture de l'onglet efface les messages locaux et interrompt
l'écoute. Les outils de catalogue, trajet et revenu du jeu de test sont déterministes.
Albert extrait des citations des réponses du candidat ; Match Europe ne retient
que des citations présentes dans l’historique, choisit le prochain critère utile,
calcule les estimations et produit le brouillon anonyme sur accord explicite.
Le modèle formule toute la réponse à partir du sujet de question choisi ;
une validation du sujet et du nombre de questions déclenche un repli bref
si la formulation s'écarte de cet objectif.
Déplier « Ce que Match Europe a retenu et vérifié » pour observer les éléments
retenus et l’outil choisi. Une question directe de trajet interrompt la collecte.
Aucun rendez-vous, matching ou service de messagerie réel n’est connecté au laboratoire ;
aucune candidature réelle. Le mode données publiques permet les consultations
ci-dessous, distinctes du catalogue fictif.

Tests ciblés : `make test TESTS=tests.introductions.test_adviser_lab`.

Contrat d'API audio : [documentation Albert](https://albert.api.etalab.gouv.fr/reference),
`/v1/audio/transcriptions`, modèle `openai/whisper-large-v3`, WAV, JSON.

## Communes reconnues par la voix

La [référence géographique](../eures_beta/geography/data/README.md) contient
105 225 LAU de 32 pays issus de la table Eurostat 2026 partiellement validée.
Recherche exacte/variantes et classement phonétique sur l'index local ;
les lieux déjà dans le catalogue fictif ne sont que des indices de classement.
Une proposition approximative (« Johnny » → Jarny) exige une réponse
affirmative explicite avant d'être mémorisée comme commune. La transcription
Whisper reçoit uniquement un petit vocabulaire du pilote et des métiers,
pas l'ensemble des communes. Corriger/refuser une proposition reste possible.


## Outils en lecture seule sur données publiques

Activer « Utiliser les vraies offres et données de transport publiques lorsqu’elles
sont disponibles » (activé par défaut). Le candidat reste fictif. Les appels
externes n’utilisent que des critères génériques autorisés et des centres de
communes ; aucune adresse, identité, donnée familiale ou transcription ne sort
vers ces fournisseurs. Désactiver l’option pour rejouer le catalogue fictif.

- Offres réelles : [SmartRecruiters Posting API](https://developers.smartrecruiters.com/docs/endpoints),
  catalogues publics d’Accor et de Relais & Châteaux, recherche bornée service en
  salle / zones pilotes Jarny-Metz et Luxembourg. Les liens pointent sur les
  annonces publiées ; ni salaire ni horaires ni accessibilité ne sont déduits.
  Ce n’est pas une recherche exhaustive France Travail/EURES/ADEM/Forem.
- Itinéraire routier : [IGN Géoplateforme](https://cartes.gouv.fr/aide/fr/guides-utilisateur/utiliser-les-services-de-la-geoplateforme/calcul-itineraire/),
  centres de communes françaises confirmées de l’API Géo ; durée sans trafic
  réel et distance approximative, pas un trajet de porte à porte.
- TER : [GTFS officiel SNCF Voyageurs](https://transport.data.gouv.fr/datasets/horaires-sncf)
  (ODbL), consultation en mémoire des trajets directs Conflans–Jarny/Metz et
  retour sur une date annoncée. Ni bus, ni correspondances, ni temps réel.
  Le fichier source est mis en cache une heure, pas enregistré en base.

Moteur web généraliste, droits familiaux et calcul du net réel : non connectés.
Les sources indisponibles n’autorisent jamais un repli sur de fausses offres ou
horaires. Les échanges d’employeur et les estimations de la simulation restent
fictifs ; aucune transmission réelle. Dans la recette, poser « Comment aller à
Metz ? » puis demander une recherche d’offres et ouvrir les sources vérifiées.

### Voix neuronale locale (Mac de test)

Le sélecteur français « Pocket TTS Estelle (test local sur Mac uniquement) »
utilise un service de synthèse facultatif sur `127.0.0.1:55124`, sans accès réseau
externe. Il doit être démarré localement, lié à la boucle locale et limité à
l'origine HTTPS de cette seule recette. Il reçoit uniquement le texte fictif
à lire (max. 1 000 caractères) et renvoie un WAV. Le refus du navigateur ou
l'absence du service est signalé, sans bascule silencieuse. Les autres testeurs
conservent la synthèse navigateur. Ce n'est pas un déploiement du modèle de voix
sur Clever Cloud ; prévoir un service dédié et dimensionné avant la production.

### Recherche web généraliste locale (test, sans API métier)

Activer « Recherche web généraliste locale » avec le service de recherche
facultatif de ce Mac (`127.0.0.1:55125`, origine de recette autorisée uniquement).
Le serveur Django choisit une requête publique générique signée, sans transmettre
la conversation au moteur SearXNG local ; le navigateur relaie les résultats et
le serveur contrôle l'échange avant la réponse d'Albert. Les pages sont des
sources publiques non fiables en tant qu'instructions. Un extrait non lu est
une piste à vérifier, pas une offre, un horaire ou un droit confirmé. Pour les
emplois les cinq sites prioritaires sont France Travail, ADEM, Forem, EURES et
La Bonne Boîte (prospection, pas offre). Pour un autre besoin, la recherche
peut découvrir les sources publiques adaptées, par exemple un réseau de bus
local ou un barème officiel. Les recherches réelles peuvent être incomplètes ;
le laboratoire n'exécute aucune candidature. Un calcul simple EUR peut additionner
uniquement des montants explicitement documentés, avec hypothèses affichées ;
il ne certifie ni un net fiscal précis ni une éligibilité à une prestation.
Ce pont loopback est un test Mac et non un service public de recherche.
