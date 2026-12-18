# Match Europe — consignes du dépôt

Lire d’abord les [consignes communes EURES Beta](docs/AGENTS_COMMON.md), puis les règles propres à ce dépôt ci-dessous.

## Avant chaque tâche

- Travailler sur une branche de travail dédiée, dans le périmètre demandé ; ne pas modifier
  `main`, une branche d'une autre session ou un environnement sans autorisation.
- Pour une nouvelle branche de travail, utiliser `<login-github>/<sujet-en-kebab-case>`.
  Le préfixe est le login GitHub exact du responsable de la PR, y compris si un
  agent prépare la branche. Exemple : `dejafait/staff-weekend-defaults`.
  Garder les branches existantes et les préfixes des robots (`automation/`, `dependabot/`).
- Sur une reprise, lire les consignes de la branche et leurs évolutions sur
  `main`. Une ancienne branche ou session ne reçoit pas magiquement les nouveautés.
- Lire [la vue d'ensemble](docs/VUE_ENSEMBLE.md), [les décisions actuelles](docs/DECISIONS.md)
  et [la reprise](HANDOFF.md). Identifier le rôle concerné : candidat, employeur,
  conseiller, administration ou transverse.
- Lire les guides, [retours](docs/AGENT_FEEDBACK.md) et [skills](.agents/skills/)
  utiles ; voir le [guide des agents](docs/AGENT_WORKFLOW.md).
- Distinguer faits, décisions, propositions et preuves historiques ; ces fichiers
  n'autorisent aucune fusion ni accès aux conversations privées.
- Pour une revue ou une livraison qui touche au runtime Python, charger la skill [update-python-version](.agents/skills/update-python-version/SKILL.md) avant de demander une recette, même si la PR a été créée par un bot.

## Règles essentielles

- Stack : Django, PostgreSQL, templates Django et Bootstrap ; privilégier Django
  natif. Pas de nouveau framework, ORM, service ou changement architectural non demandé.
- Les fonctionnalités métier fonctionnent en local, recette et production avec
  les mêmes contrôles. Ne pas les conditionner au mode démo, à une IP locale,
  à une adresse fictive ou à la désactivation des e-mails.
- Une interdiction de fusionner/déployer vise l'action de l'agent, jamais le
  fonctionnement du code. Les services restent configurables ; un service absent
  donne un état explicite ou le repli prévu, pas une simulation silencieuse.
- Vérifier côté serveur authentification, rôle actif, propriété, consentement,
  CSRF et validité des données. Pas de droits déduits de l'interface ou d'une IP.
- Droits métier identiques pour les conseillers actifs, sans permission individuelle.
  Planning : compte actif `is_staff`, tout rôle, sans droit admin ajouté.
- L'admin Django est en consultation, même pour les superutilisateurs : pas
  d'ajout, modification, suppression ou action groupée ; utiliser `users/admin_base.py`.
  Toute PR créant un modèle l'enregistre en admin et fournit des instances fictives
  utiles aux recettes dès cette PR ; voir la skill Django.
- Connexion : seulement un compte existant actif, jamais de création implicite.
  Dépôt conseiller : compte employeur précréé actif ; sinon invitation. Candidat : lien
  puis confirmation POST avant création du compte/profil. Aucun autre rôle converti.
- Les rôles candidat/employeur/conseiller sont distincts ; email unique sans casse,
  rôle obligatoire et immuable. Voir [le modèle utilisateur](docs/USER_MODEL.md).
- Aucun secret, donnée personnelle réelle, dump, session, document privé ou accès
  serveur dans Git, fixtures ou logs. Les destinations et procédures de production
  restent dans les dépôts privés ; les tests simulent les services externes.
- Ne collecter que l'utile ; pas de contact candidat/employeur exposé prématurément.
  Pas de destruction de données réelles sans autorisation explicite.
- Le matching est explicable et conserve la décision humaine, les inconnus et les
  consentements distincts. Pas de nouveaux poids, pénalités ou rejets opaques non validés.
- Chaque fonctionnalité visible respecte FR/EN/DE, sécurité, accessibilité WCAG AA,
  tests pertinents et identité EURES/ELA. Les cinq exigences sont obligatoires.
- Hors planning autonome, vues et routes dans `eures_beta/www/` ; modèles, migrations
  et services dans les applications métier, sans dépendance vers la couche web.
  Garder les validations partagées dans le domaine ; éviter les duplications.
- Aucun dossier `scripts/` racine. Les outils vont dans leur domaine ou un paquet
  transverse explicite ; les tests Python/JS et leurs fixtures dans `tests/` par domaine.
- Routes anglaises nommées et indépendantes des templates/langues ; utiliser
  `reverse` ou `{% url %}`. Les alias historiques ne sont plus émis et restent
  isolés dans `www/public/legacy_urls.py`, leurs helpers et tests de compatibilité.
  Préserver méthode HTTP, corps, CSRF et droits dans une redirection.

## Choisir une skill selon la tâche

- [Changement Django](.agents/skills/django-change/) pour services, données et migrations.
- [Interface](.agents/skills/interface-change/) pour écrans, traductions et e-mails.
- [Ouverture de PR](.agents/skills/pull-request-opening/) pour préparer et publier une PR.
- [Maintenance de pile](.agents/skills/stack-maintenance/) pour contrôler ou modifier ses dépendances.
- [Documentation](.agents/skills/documentation-change/) pour les guides et consignes.

## Commandes et validation

- Python vient de `.python-version` ; suivre [sa maintenance](docs/PYTHON_RUNTIME.md),
  sans recopier une version dans Make, CI ou Docker.
- Toute opération récurrente ou complexe passe par une cible Make lisible et
  documentée ; README et descriptions de PR montrent cette cible, pas sa longue recette.
  Les diagnostics ponctuels simples et Git/GitHub peuvent rester directs.
- Lancer les commandes Make directement, avec le répertoire de travail de l'outil,
  sans wrapper ou redirection inutile. Ne jamais masquer une action dans Make
  pour contourner une approbation ; conserver les contrôles de permissions du client.
- Avant publication : `make check`, tests adaptés, Black, djLint HTML,
  Prettier JS/CSS, syntaxe JS et gettext. Voir [les tests](docs/TESTS.md).
  `make docs-check` contrôle les budgets documentaires, y compris les nouveaux AGENTS/skills.

## Collaboration, documentation et publication

- Le README public doit d’abord expliquer le produit, son public et ses usages.
  Garder le README racine visible sur GitHub en réservant un autre nom aux
  notes de `.github/`. Orienter les détails techniques vers le [guide de développement](docs/DEVELOPPEMENT.md).
  Pour chaque modification du README, comparer l’introduction à la version de
  base, conserver son propos et vérifier le rendu Markdown et les liens avant publication.
- Une création/relecture de PR n'autorise ni fusion ni déploiement. Pas de merge
  commit, ni squash sans demande. Avant fusion autorisée : destination à jour,
  rebase, résolution revue et contrôles réussis ; réécriture par lease explicite.
