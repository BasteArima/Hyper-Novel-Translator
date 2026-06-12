"""Database layer: declarative bases, engines, sessions, and models.

Two separate databases:

* **App DB** (``app.db`` in app-data) — global settings, provider configs, recent
  projects. Schema is managed by Alembic (see ``hnt.db.migrations``).
* **Project DB** (a user's ``.hnt`` file) — the book: chapters, segments,
  translations, versions. Created from the models with a ``PRAGMA user_version``
  schema marker.
"""
