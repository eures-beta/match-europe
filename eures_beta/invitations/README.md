# Invitations

Application Django dédiée aux invitations d'employeurs, de candidats et de
conseillers. `users` conserve les comptes, l'authentification et la synchronisation
commune des droits ; cette application possède les données et services d’invitation.
L’interface HTTP est dans [www/invitations/](../www/invitations/).

- `models.py`, `defaults.py` : invitation, destinataire, dates et expiration ;
- `services.py` : création, signature des liens, validation sans quota horaire ;
- [Interface web](../www/invitations/) : préparation manuelle/CSV, aperçu, envoi, suivi avec dates d’envoi initial et de dernière relance, et acceptation protégée ;
- `permissions.py`, `signals.py`, `eligibility.py` : rôle conseiller actif,
  droits historiques et reconnaissance des candidats invités ;
- `templates/invitations/`, `static/invitations/` : pages, e-mails et styles ;
- `admin.py` : consultation des métadonnées, sans modification ni jeton exposé ;
- `management/commands/invitation_email.py` : simulation privée, sans envoi ;
- [Tests du domaine](../../tests/invitations/) : parcours, rôles, liens, traductions et migrations sur données non vides.

Les invitations et relances HTML conservent leur contenu métier et étendent
[le gabarit e-mail partagé](../templates/emails/). Le cadre, les boutons et les
logos restent communs aux autres messages de Match Europe.

## Déplacement du modèle existant

`invitations.0001` reprend l'état du modèle existant ; `users.0009` retire cet
état de `users`. Les deux utilisent `SeparateDatabaseAndState` : aucune création
ou suppression de table, aucune copie de lignes. Le transfert historique conserve d’abord `users_invitation`. La migration
`invitations.0003` aligne ensuite la table et sa contrainte sur le modèle actuel,
en conservant les lignes et relations.
Une installation neuve crée la table par les migrations historiques avant ce
transfert. Les anciennes migrations restent inchangées.

`invitations.0002` termine la chaîne après `users.0009`, sans opération SQL.
Ainsi, une migration ciblant l'application invitations termine aussi le transfert
avant la création automatique des permissions par Django.

Le ContentType passe de `users.invitation` à `invitations.invitation` en gardant
son identifiant : permissions, attributions et journal d'administration restent
rattachés. Un conflit de ContentTypes bloque la migration au lieu de fusionner
des droits. Le retour arrière effectue le transfert inverse.

Les URL publiques, le sel de signature et la clé de session restent identiques :
les invitations déjà envoyées restent utilisables. Le seul import conservé dans
`users.models` sert à résoudre le callable référencé par `users.0004`.

Appliquer l'ensemble avec `make migrate`, puis `make check` et `make test`.
Voir [le parcours et les limites](../../docs/INVITATIONS.md).

L’invitation candidat présente le conseiller et sa structure renseignés dans son
compte, sans prénom du destinataire. Sans identité, le message parle au nom de
l’équipe ; sans structure, aucune institution n’est attribuée au conseiller.
Objet et contenu sont traduits en FR/EN/DE ; la relance reste distincte.

Les styles partagés de `static/invitations/invitations.css` réservent les champs
pleine largeur aux saisies et listes ; les cases à cocher et boutons radio
conservent leur largeur native, notamment dans les compétences du conseiller.
