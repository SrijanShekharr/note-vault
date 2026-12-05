
from datetime import datetime, timedelta, timezone

from app.models import Note


# ---------------- HELPER FUNCTION ----------------

def create_note(client, headers, title="Test Note", pinned=False):
    response = client.post(
        "/notes",
        json={
            "title": title,
            "content": "Testing soft delete functionality",
            "is_pinned": pinned
        },
        headers=headers
    )

    assert response.status_code == 201
    return response.json()["id"]


# ---------------- TEST 1 ----------------

def test_soft_delete_note(client, auth_headers, db_session):
    note_id = create_note(client, auth_headers)

    response = client.delete(
        f"/notes/{note_id}", headers=auth_headers
    )

    assert response.status_code == 204

    note = db_session.get(Note, note_id)

    assert note is not None
    assert note.deleted_at is not None

    response = client.get(
        f"/notes/{note_id}", headers=auth_headers
    )

    assert response.status_code == 404


# ---------------- TEST 2 ----------------

def test_list_excludes_deleted_notes(client, auth_headers):
    deleted_id = create_note(client, auth_headers, "Deleted Note")
    active_id = create_note(client, auth_headers, "Active Note")

    assert client.delete(
        f"/notes/{deleted_id}", headers=auth_headers
    ).status_code == 204

    response = client.get("/notes", headers=auth_headers)

    assert response.status_code == 200

    ids = [note["id"] for note in response.json()]

    assert deleted_id not in ids
    assert active_id in ids


# ---------------- TEST 3 ----------------

def test_get_deleted_note(client, auth_headers):
    note_id = create_note(client, auth_headers)

    assert client.delete(
        f"/notes/{note_id}", headers=auth_headers
    ).status_code == 204

    response = client.get(
        f"/notes/{note_id}", headers=auth_headers
    )

    assert response.status_code == 404


# ---------------- TEST 4 ----------------

def test_update_deleted_note(client, auth_headers):
    note_id = create_note(client, auth_headers)

    assert client.delete(
        f"/notes/{note_id}", headers=auth_headers
    ).status_code == 204

    response = client.patch(
        f"/notes/{note_id}",
        json={"title": "Updated Title"},
        headers=auth_headers
    )

    assert response.status_code == 404


# ---------------- TEST 5 ----------------

def test_repeated_soft_delete(client, auth_headers):
    note_id = create_note(client, auth_headers)

    first = client.delete(
        f"/notes/{note_id}", headers=auth_headers
    )

    second = client.delete(
        f"/notes/{note_id}", headers=auth_headers
    )

    assert first.status_code == 204
    assert second.status_code == 404


# ---------------- TEST 6 ----------------

def test_list_trash(client, auth_headers):
    deleted_id = create_note(client, auth_headers, "Deleted")
    active_id = create_note(client, auth_headers, "Active")

    assert client.delete(
        f"/notes/{deleted_id}", headers=auth_headers
    ).status_code == 204

    response = client.get("/notes/trash", headers=auth_headers)

    assert response.status_code == 200

    notes = response.json()
    ids = [note["id"] for note in notes]

    assert deleted_id in ids
    assert active_id not in ids
    assert all(note["deleted_at"] is not None for note in notes)


# ---------------- TEST 7 ----------------

def test_trash_ordering(client, auth_headers, db_session):
    first_id = create_note(client, auth_headers, "First")
    second_id = create_note(client, auth_headers, "Second")

    assert client.delete(
        f"/notes/{first_id}", headers=auth_headers
    ).status_code == 204

    assert client.delete(
        f"/notes/{second_id}", headers=auth_headers
    ).status_code == 204

    # Set distinct timestamps to avoid same-second ordering issues
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    first = db_session.get(Note, first_id)
    second = db_session.get(Note, second_id)

    first.deleted_at = now - timedelta(minutes=1)
    second.deleted_at = now

    db_session.commit()

    response = client.get("/notes/trash", headers=auth_headers)

    assert response.status_code == 200

    ids = [note["id"] for note in response.json()]

    assert ids == [second_id, first_id]


# ---------------- TEST 8 ----------------

def test_restore_note(client, auth_headers, db_session):
    note_id = create_note(client, auth_headers)

    assert client.delete(
        f"/notes/{note_id}", headers=auth_headers
    ).status_code == 204

    response = client.post(
        f"/notes/{note_id}/restore", headers=auth_headers
    )

    assert response.status_code == 200
    assert response.json()["id"] == note_id

    note = db_session.get(Note, note_id)

    assert note is not None
    assert note.deleted_at is None

    response = client.get("/notes", headers=auth_headers)

    assert response.status_code == 200
    assert note_id in [note["id"] for note in response.json()]

    response = client.get("/notes/trash", headers=auth_headers)

    assert response.status_code == 200
    assert response.json() == []


# ---------------- TEST 9 ----------------

def test_restore_active_note(client, auth_headers):
    note_id = create_note(client, auth_headers)

    response = client.post(
        f"/notes/{note_id}/restore", headers=auth_headers
    )

    assert response.status_code == 409


# ---------------- TEST 10 ----------------

def test_permanent_delete(client, auth_headers, db_session):
    note_id = create_note(client, auth_headers)

    assert client.delete(
        f"/notes/{note_id}", headers=auth_headers
    ).status_code == 204

    response = client.delete(
        f"/notes/{note_id}/permanent", headers=auth_headers
    )

    assert response.status_code == 204
    assert db_session.get(Note, note_id) is None

    response = client.post(
        f"/notes/{note_id}/restore", headers=auth_headers
    )

    assert response.status_code == 404


# ---------------- TEST 11 ----------------

def test_permanent_delete_active_note(client, auth_headers):
    note_id = create_note(client, auth_headers)

    response = client.delete(
        f"/notes/{note_id}/permanent", headers=auth_headers
    )

    assert response.status_code == 409

    response = client.get(
        f"/notes/{note_id}", headers=auth_headers
    )

    assert response.status_code == 200


# ---------------- TEST 12 ----------------

def test_empty_trash(client, auth_headers, db_session):
    first_id = create_note(client, auth_headers, "Trash 1")
    second_id = create_note(client, auth_headers, "Trash 2")
    active_id = create_note(client, auth_headers, "Active")

    assert client.delete(
        f"/notes/{first_id}", headers=auth_headers
    ).status_code == 204

    assert client.delete(
        f"/notes/{second_id}", headers=auth_headers
    ).status_code == 204

    response = client.delete(
        "/notes/trash", headers=auth_headers
    )

    assert response.status_code == 204

    assert db_session.get(Note, first_id) is None
    assert db_session.get(Note, second_id) is None

    active_note = db_session.get(Note, active_id)

    assert active_note is not None
    assert active_note.deleted_at is None

    response = client.get("/notes/trash", headers=auth_headers)

    assert response.status_code == 200
    assert response.json() == []

    response = client.get("/notes", headers=auth_headers)

    assert response.status_code == 200
    assert [note["id"] for note in response.json()] == [active_id]


# ---------------- TEST 13 ----------------

def test_cross_user_ownership(
    client, auth_headers, second_user_headers
):
    note_id = create_note(client, auth_headers)

    # Another user cannot retrieve the note
    response = client.get(
        f"/notes/{note_id}", headers=second_user_headers
    )

    assert response.status_code == 404

    # Another user cannot update the note
    response = client.patch(
        f"/notes/{note_id}",
        json={"title": "Unauthorized Update"},
        headers=second_user_headers
    )

    assert response.status_code == 404

    # Another user cannot delete the note
    response = client.delete(
        f"/notes/{note_id}", headers=second_user_headers
    )

    assert response.status_code == 404

    # Owner deletes the note
    assert client.delete(
        f"/notes/{note_id}", headers=auth_headers
    ).status_code == 204

    # Another user cannot restore the note
    response = client.post(
        f"/notes/{note_id}/restore",
        headers=second_user_headers
    )

    assert response.status_code == 404

    # Another user cannot permanently delete the note
    response = client.delete(
        f"/notes/{note_id}/permanent",
        headers=second_user_headers
    )

    assert response.status_code == 404


# ---------------- TEST 14 ----------------

def test_cross_user_trash_isolation(
    client, auth_headers, second_user_headers, db_session
):
    first_id = create_note(client, auth_headers, "User One Note")

    second_id = create_note(
        client, second_user_headers, "User Two Note"
    )

    assert client.delete(
        f"/notes/{first_id}", headers=auth_headers
    ).status_code == 204

    assert client.delete(
        f"/notes/{second_id}", headers=second_user_headers
    ).status_code == 204

    response = client.get("/notes/trash", headers=auth_headers)

    assert response.status_code == 200
    assert [note["id"] for note in response.json()] == [first_id]

    response = client.delete(
        "/notes/trash", headers=auth_headers
    )

    assert response.status_code == 204

    assert db_session.get(Note, first_id) is None

    second_note = db_session.get(Note, second_id)

    assert second_note is not None
    assert second_note.deleted_at is not None

    response = client.get(
        "/notes/trash", headers=second_user_headers
    )

    assert response.status_code == 200
    assert [note["id"] for note in response.json()] == [second_id]


# ---------------- TEST 15 ----------------

def test_active_note_ordering(client, auth_headers, db_session):
    first_id = create_note(client, auth_headers, "Old Note")

    second_id = create_note(client, auth_headers, "Recent Note")

    pinned_id = create_note(
        client, auth_headers, "Pinned Note", pinned=True
    )

    now = datetime.now(timezone.utc).replace(tzinfo=None)

    first = db_session.get(Note, first_id)
    second = db_session.get(Note, second_id)
    pinned = db_session.get(Note, pinned_id)

    first.updated_at = now - timedelta(minutes=2)
    second.updated_at = now
    pinned.updated_at = now - timedelta(minutes=5)

    db_session.commit()

    response = client.get("/notes", headers=auth_headers)

    assert response.status_code == 200

    ids = [note["id"] for note in response.json()]

    assert ids == [pinned_id, second_id, first_id]
