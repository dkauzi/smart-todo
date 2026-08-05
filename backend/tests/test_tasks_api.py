def test_create_and_list_task(client):
    response = client.post("/api/tasks", json={"title": "Buy milk"})
    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "Buy milk"
    assert body["done"] is False
    assert body["id"] is not None

    response = client.get("/api/tasks")
    assert response.status_code == 200
    assert [t["title"] for t in response.json()] == ["Buy milk"]


def test_mark_task_done(client):
    task = client.post("/api/tasks", json={"title": "Ship feature"}).json()

    response = client.patch(f"/api/tasks/{task['id']}", json={"done": True})
    assert response.status_code == 200
    assert response.json()["done"] is True
    # Unrelated fields must be untouched by a partial update.
    assert response.json()["title"] == "Ship feature"


def test_edit_task_title(client):
    task = client.post("/api/tasks", json={"title": "Draft"}).json()

    response = client.patch(f"/api/tasks/{task['id']}", json={"title": "Final draft"})
    assert response.status_code == 200
    assert response.json()["title"] == "Final draft"


def test_delete_task(client):
    task = client.post("/api/tasks", json={"title": "Temporary"}).json()

    response = client.delete(f"/api/tasks/{task['id']}")
    assert response.status_code == 204

    response = client.get(f"/api/tasks/{task['id']}")
    assert response.status_code == 404


def test_get_missing_task_returns_404(client):
    response = client.get("/api/tasks/999")
    assert response.status_code == 404


def test_create_task_with_due_date_and_priority(client):
    response = client.post(
        "/api/tasks",
        json={"title": "Submit taxes", "due_date": "2026-08-10T12:00:00", "priority": "high"},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["priority"] == "high"
    assert body["due_date"].startswith("2026-08-10T12:00:00")
