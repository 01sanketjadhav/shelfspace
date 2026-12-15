# ShelfSpace: Library Lending Service

A layered Python & FastAPI backend service for library catalog browsing, relevance-ranked search, copy lending, SQLite persistence, LRU caching, and concurrency-safe checkouts.

## Architecture & Week-by-Week Milestones

- **Week 1 — Domain & Service Layer (`models.py`, `store.py`, `library_service.py`):**
  Clean domain entities (`Book`, `Copy`, `Loan`), in-memory repositories, and business logic (`add_book`, `checkout`, `return_copy`, `list_overdue`).
- **Week 2 — REST API Layer (`main.py`, `seed.py`, `test_api.py`):**
  FastAPI endpoints with pagination (`GET /books`), relevance-ranked search (`GET /books/search`), checkout/return lifecycles, and clean HTTP status mapping (`201`, `404`, `409`).
- **Week 3 — Persistence, Caching & Concurrency Safety (`sqlite_store.py`, `cache.py`, `test_week3.py`):**
  - **SQLite Persistence:** `SqliteBookRepository`, `SqliteCopyRepository`, and `SqliteLoanRepository` mirror the in-memory repository interfaces with automatic state tracking (`_TrackedCopy`, `_TrackedLoan`), requiring zero changes to `LibraryService`. Toggleable via `USE_SQLITE=true|false`.
  - **Hand-Written LRU Cache:** Custom `LRUCache` backed by `collections.OrderedDict` caches repeated `GET /books/search` queries, automatically invalidates on `POST /checkout` and `POST /return/{loan_id}`, and exposes hit/miss metrics at `GET /stats`.
  - **Concurrency Safeguard:** Checkout read-then-write operations are serialized using SQLite `BEGIN IMMEDIATE` transactions, thread locks, and a partial unique index (`idx_active_copy_loan`) to prevent double-checkout race conditions on the last available copy.

## Running Locally

```bash
# Activate virtual environment
.\venv\Scripts\Activate.ps1

# Run the API server (SQLite enabled by default)
uvicorn main:app --reload

# Run the full test suite (15 unit, integration & concurrency tests)
pytest -v