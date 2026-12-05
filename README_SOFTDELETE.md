# Soft Delete for Notes

## Overview

Implemented soft-delete functionality in NoteVault using FastAPI, SQLAlchemy, Alembic and MySQL. Notes can now be moved to the trash, restored or permanently deleted.

## Design Decisions

- Added a nullable, indexed `deleted_at` column to the Note model.
- A NULL value represents an active note, while a UTC timestamp represents a deleted note.
- Soft deletion preserves the original database record.
- Business logic is implemented in `note_service.py`, keeping the API routes thin.
- Shared lookup helpers enforce note ownership and distinguish active notes from deleted notes.
- Existing JWT authentication and active-note ordering are preserved.

## API Endpoints

| Method | Endpoint | Behaviour |
|---|---|---|
| DELETE | `/notes/{id}` | Soft-delete a note |
| GET | `/notes` | List active notes |
| GET | `/notes/{id}` | Retrieve an active note |
| PATCH | `/notes/{id}` | Update an active note |
| GET | `/notes/trash` | List deleted notes, newest first |
| POST | `/notes/{id}/restore` | Restore a deleted note |
| DELETE | `/notes/{id}/permanent` | Permanently delete a trashed note |
| DELETE | `/notes/trash` | Empty the current user's trash |

## Leak Prevention

Normal note queries exclude deleted notes. Ownership checks prevent users from accessing or modifying another user's notes. Static trash routes are declared before dynamic note-ID routes.

The `User.notes` and `Tag.notes` relationships are potential leak points because they do not automatically apply service-layer filters. They remain unchanged to preserve existing associations and cascade behaviour. The current note endpoints use filtered service-layer queries instead. Future endpoints exposing these relationships must explicitly exclude deleted notes.

## Database Migration

Apply the migration:

`uv run alembic upgrade head`

Roll back the migration:

`uv run alembic downgrade -1`

Both commands were tested successfully. Downgrading removes the deletion timestamp column.

## Automated Testing

Tests use a separate MySQL database named `notevault_test`. Create this database and grant the configured database user access before running tests. Test tables are created and removed automatically without modifying development data.

Run:

`uv run pytest tests/ -v`

**Test result: 15 passed in 3.03 seconds.**

Tests cover soft deletion, restoration, permanent deletion, empty trash, ordering and cross-user ownership restrictions.