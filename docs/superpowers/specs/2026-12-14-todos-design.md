# App Todos — design court

## Intent et pourquoi

L'app scaffold Mistral `my-app` est vide (aucune table, aucune fonctionnalité). Valentin veut une
application concrète déployée sur la plateforme Mistral Apps via `mistral deploy`. Une liste de
todos est la plus petite app réelle : une table, un CRUD, une page.

## Objectifs

- Table `todos` : `id` (UUID), `title` (texte ≤ 200 caractères), `done` (booléen), horodatages.
- API REST sous `/api/todos` : lister, créer, cocher/décocher (PATCH), supprimer (DELETE).
- Page web unique à la racine `/` : champ d'ajout, liste, case à cocher, bouton supprimer.
- Persistance Postgres via le package `db` du repo (SQLModel + Alembic).
- Client typé régénéré depuis l'OpenAPI (`gen-types.sh`).

## Non-buts

- Pas d'authentification côté app (la gateway Mistral protège l'accès).
- Pas de multi-listes, pas de partage, pas d'édition du titre, pas de drag-and-drop.

## Contraintes

- Suivre les conventions du scaffold : modèles dans `packages/py/db/src/db/models/`, accessors dans
  `db/accessors/`, routes = arborescence de répertoires sous `api/routers/api/`, python via
  `tools/uv.sh`, JS via bun, cibles nx via `bunx nx run`.
- Textes de l'UI en français, en dur (pas de système i18n).
- Tests : pytest côté API (les suites qui touchent Postgres suivent la convention `*_pg.py` auto-
  skippée sans `RUN_PG_CONTRACT`), bun test côté web.

## Approches envisagées

1. **Full-stack avec Postgres** (retenue) — le repo est fait pour ça : `db` fournit engine,
   migrations, et la page consomme l'API via le client généré. C'est la seule voie qui valide
   tout le pipeline avant le déploiement.
2. **Frontend-only avec localStorage** — écartée : aucun bénéfice (le scaffold a déjà Postgres),
   et rien ne testerait la chaîne de déploiement (migrations, health readiness de la base).

## Décisions laissées au réalisateur

- Style Tailwind exact, ordre des éléments de la page.
- Détails du test pg (base jetable) tant qu'il suit le motif de `test_migrations_pg.py`.
