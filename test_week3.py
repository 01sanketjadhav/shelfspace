from concurrent.futures import ThreadPoolExecutor
import threading
from unittest.mock import patch

from fastapi.testclient import TestClient
import pytest

from cache import LRUCache
from library_service import LibraryService, NoCopyAvailableError
from main import create_app
from sqlite_store import (
    SqliteBookRepository,
    SqliteCopyRepository,
    SqliteDatabase,
    SqliteLoanRepository,
)


def test_lru_cache_eviction_and_stats():
    cache = LRUCache(max_size=2)
    cache.put("python", ["Book A"])
    cache.put("clean", ["Book B"])

    # Hit "python" so "clean" becomes least-recently-used
    assert cache.get("python") == ["Book A"]
    assert cache.hits == 1
    assert cache.misses == 0

    # Adding a 3rd key should evict "clean"
    cache.put("design", ["Book C"])
    assert cache.get("clean") is None
    assert cache.get("python") == ["Book A"]
    assert cache.get("design") == ["Book C"]


def test_search_cache_avoids_repeated_db_queries_and_invalidates(tmp_path):
    db_file = tmp_path / "cache_test.db"
    app = create_app(use_sqlite=True, db_path=str(db_file))
    client = TestClient(app)

    service = app.state.service
    with patch.object(
        service.book_repo, "list", wraps=service.book_repo.list
    ) as spy_list:
        # 1st search -> cache miss -> hits SQLite DB
        r1 = client.get("/books/search", params={"q": "python"})
        assert r1.status_code == 200
        assert spy_list.call_count == 1

        # 2nd identical search -> cache hit -> 0 additional DB calls
        r2 = client.get("/books/search", params={"q": "python"})
        assert r2.status_code == 200
        assert r2.json() == r1.json()
        assert spy_list.call_count == 1

        # Check /stats stretch goal endpoint
        stats = client.get("/stats").json()
        assert stats["storage_backend"] == "sqlite"
        assert stats["search_cache"]["hits"] == 1
        assert stats["search_cache"]["misses"] == 1

        # Checkout invalidates the search cache
        checkout_resp = client.post(
            "/checkout", json={"isbn": "101", "borrower_name": "Sanket"}
        )
        assert checkout_resp.status_code == 201

        # Next search must query DB again
        r3 = client.get("/books/search", params={"q": "python"})
        assert r3.status_code == 200
        assert spy_list.call_count == 2

    app.state.db.close()


def test_sqlite_persistence_and_sold_out_end_to_end(tmp_path):
    db_file = tmp_path / "persistence.db"

    # Session 1: Create DB, add 1 copy of a book, check it out, then close DB
    db1 = SqliteDatabase(str(db_file))
    svc1 = LibraryService(
        SqliteBookRepository(db1),
        SqliteCopyRepository(db1),
        SqliteLoanRepository(db1, SqliteCopyRepository(db1)),
    )
    svc1.add_book("Designing Data-Intensive Applications", "Martin Kleppmann", "999", copies=1)
    loan = svc1.checkout("999", "Alice")
    assert loan.loan_id == 1
    db1.close()

    # Session 2: Re-open the SAME SQLite file -> state must persist, 2nd checkout must fail
    db2 = SqliteDatabase(str(db_file))
    copy_repo2 = SqliteCopyRepository(db2)
    svc2 = LibraryService(
        SqliteBookRepository(db2),
        copy_repo2,
        SqliteLoanRepository(db2, copy_repo2),
    )

    with pytest.raises(NoCopyAvailableError):
        svc2.checkout("999", "Bob")

    # Returning the persisted loan makes the copy available again
    returned_loan = svc2.return_copy(loan.loan_id)
    assert returned_loan.returned is True

    next_loan = svc2.checkout("999", "Bob")
    assert next_loan.borrower_name == "Bob"
    db2.close()


def test_concurrent_checkout_last_copy_race_condition(tmp_path):
    db_file = tmp_path / "race.db"
    app = create_app(use_sqlite=True, db_path=str(db_file))

    # ISBN "105" ("Learning Python") has exactly 1 available copy in seed_books
    barrier = threading.Barrier(2)

    def attempt_checkout(borrower: str) -> int:
        with TestClient(app) as local_client:
            barrier.wait()  # Force both threads to fire at the exact same instant
            resp = local_client.post(
                "/checkout", json={"isbn": "105", "borrower_name": borrower}
            )
            return resp.status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [
            executor.submit(attempt_checkout, "Borrower_1"),
            executor.submit(attempt_checkout, "Borrower_2"),
        ]
        statuses = sorted(f.result() for f in futures)

    # Exactly ONE thread must succeed (201) and ONE must fail (409)
    assert statuses == [201, 409]

    # Verify in SQLite that only 1 loan exists for copy_id of ISBN 105
    loans = [l for l in app.state.service.loan_repo.list() if l.copy.book.isbn == "105"]
    assert len(loans) == 1

    app.state.db.close()