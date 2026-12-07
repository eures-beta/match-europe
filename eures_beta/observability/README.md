# Observabilité

Mesures communes des requêtes HTTP, du SQL et des étapes métier ; aucune donnée de contenu n’est conservée.

En production, le journal `request_completed` ajoute `account_id` et
`account_is_staff` uniquement aux réponses HTTP 500 dont le compte authentifié
est disponible. Ces champs permettent de regrouper les incidents par compte
dans les journaux privés. Ils ne contiennent ni adresse e-mail ni nom. Une 500
anonyme, générée par le proxy, ou dont l’authentification est indisponible ne
peut pas être attribuée à un compte.

## Contenu

- [__init__.py](__init__.py) — Déclare le paquet Python.
- [middleware.py](middleware.py) — Mesure les requêtes et installe les compteurs SQL.
- [runtime.py](runtime.py) — Partage le contexte de mesure, les étapes fixes et le diagnostic Gunicorn.
- [tests/observability/](../../tests/observability/) — Vérifie les mesures, la concurrence et la confidentialité.
- [README.md](README.md) — Explique le rôle et le contenu de ce dossier.

[Remonter au dossier parent](../).
