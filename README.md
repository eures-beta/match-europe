# Match Europe

Match Europe est un service commun à [France Travail](https://www.francetravail.fr/)
(France), au [Forem](https://www.leforem.be/) (Wallonie, Belgique) et à
l’[ADEM](https://adem.public.lu/) (Luxembourg), dans le réseau EURES.

Il facilite le recrutement et la mobilité professionnelle entre pays européens :
rapprocher candidats et employeurs, préparer leur mise en relation avec les
conseillers et leur permettre d’échanger dans une messagerie de confiance.
Le service est en cours de développement.

## À qui s’adresse le service ?

- **Candidats** : décrire leur projet et leurs compétences, examiner les offres
  proposées et choisir les informations qu’ils souhaitent transmettre.
- **Employeurs** : saisir ou importer une offre, puis suivre les échanges liés à
  leur recrutement.
- **Conseillers EURES** : examiner les rapprochements entre profils et offres,
  puis accompagner la mise en relation et les échanges.

Pour l’équipe projet, la [vue d’ensemble des parcours](docs/VUE_ENSEMBLE.md)
décrit les étapes et les responsabilités de chaque rôle.

## Développement et contribution

- [Guide de développement](docs/DEVELOPPEMENT.md) : installation, démarrage
  local sur [localhost:8000](http://127.0.0.1:8000/) et travail en parallèle.
- [Tests](docs/TESTS.md), [revue des pull requests](docs/PR_DESCRIPTION.md)
  et [maintenance Python](docs/PYTHON_RUNTIME.md).
- [Automatisation GitHub](.github/AUTOMATION.md) : contrôles et recettes jetables.
- `make help` présente les commandes du [Makefile](Makefile), organisées dans
  [mk/](mk/). La version de Python est indiquée dans [`.python-version`](.python-version).
