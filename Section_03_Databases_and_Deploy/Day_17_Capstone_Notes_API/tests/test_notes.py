import pytest

from conftest import register_and_login


@pytest.fixture
def note(client, auth):
    body = {"title": "Groceries", "content": "milk, eggs", "tag_names": ["home", "todo"]}
    return client.post("/v1/notes/", json=body, headers=auth).json()


def test_create_note_with_tags(note):
    assert note["title"] == "Groceries"
    assert sorted(t["name"] for t in note["tags"]) == ["home", "todo"]


def test_notes_require_auth(client):
    assert client.get("/v1/notes/").status_code == 401


def test_list_and_get(client, auth, note):
    assert [n["id"] for n in client.get("/v1/notes/", headers=auth).json()] == [note["id"]]
    assert client.get(f"/v1/notes/{note['id']}", headers=auth).json()["content"] == "milk, eggs"


def test_patch_replaces_tags(client, auth, note):
    r = client.patch(f"/v1/notes/{note['id']}", json={"tag_names": ["work"]}, headers=auth)
    assert [t["name"] for t in r.json()["tags"]] == ["work"]
    assert r.json()["title"] == "Groceries"  # untouched fields stay


def test_delete(client, auth, note):
    assert client.delete(f"/v1/notes/{note['id']}", headers=auth).status_code == 204
    assert client.get(f"/v1/notes/{note['id']}", headers=auth).status_code == 404


def test_users_cannot_see_each_others_notes(client, note):
    other = register_and_login(client, email="other@example.com")
    assert client.get(f"/v1/notes/{note['id']}", headers=other).status_code == 404
    assert client.get("/v1/notes/", headers=other).json() == []


def test_tags_and_notes_by_tag(client, auth, note):
    tags = client.get("/v1/tags/", headers=auth).json()
    home = next(t for t in tags if t["name"] == "home")
    notes = client.get(f"/v1/tags/{home['id']}/notes", headers=auth).json()
    assert [n["id"] for n in notes] == [note["id"]]


def test_pagination(client, auth):
    for i in range(3):
        client.post("/v1/notes/", json={"title": f"n{i}", "content": "."}, headers=auth)
    page = client.get("/v1/notes/", params={"skip": 1, "limit": 1}, headers=auth).json()
    assert len(page) == 1
