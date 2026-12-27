import time
from fastapi.testclient import TestClient
from main import create_app


def test_health_endpoint_reports_healthy_with_sqlite(tmp_path):
    db_file = tmp_path / "health_test.db"
    app = create_app(use_sqlite=True, db_path=str(db_file))
    client = TestClient(app)

    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "healthy"
    assert body["database"] == "reachable"
    assert body["storage_backend"] == "sqlite"
    assert "cache_size" in body


def test_bulk_import_500_plus_books_deduplicates_fast(tmp_path):
    db_file = tmp_path / "import_test.db"
    app = create_app(use_sqlite=True, db_path=str(db_file))
    client = TestClient(app)

    payload = [
        {"title": f"Book {i}", "author": f"Author {i}", "isbn": f"978-0-00-{i:04d}"}
        for i in range(500)
    ]
    payload.extend(payload[:50])

    start = time.perf_counter()
    res = client.post("/books/import", json=payload)
    elapsed = time.perf_counter() - start

    assert res.status_code == 201
    data = res.json()
    assert data["total_received"] == 550
    assert data["added"] == 500
    assert data["skipped_duplicates"] == 50
    assert elapsed < 5.0

    res2 = client.post("/books/import", json=payload)
    assert res2.status_code == 201
    assert res2.json()["added"] == 0
    assert res2.json()["skipped_duplicates"] == 550
