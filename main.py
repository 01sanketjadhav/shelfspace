import logging
import os
import threading
import time

from fastapi import FastAPI, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from cache import LRUCache
from library_service import (
    LibraryService,
    LoanAlreadyReturnedError,
    LoanNotFoundError,
    NoCopyAvailableError,
)
from seed import seed_books
from sqlite_store import (
    SqliteBookRepository,
    SqliteCopyRepository,
    SqliteDatabase,
    SqliteLoanRepository,
)
from store import BookRepository, CopyRepository, LoanRepository

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger("shelfspace")


def create_app(use_sqlite: bool | None = None, db_path: str | None = None) -> FastAPI:
    if use_sqlite is None:
        use_sqlite = os.getenv("USE_SQLITE", "true").lower() in ("1", "true", "yes")
    if db_path is None:
        db_path = os.getenv("SHELFSPACE_DB_PATH", "shelfspace.db")

    application = FastAPI(title="ShelfSpace: Library Lending API")
    search_cache = LRUCache(max_size=32)
    memory_lock = threading.Lock()
    db = None

    if use_sqlite:
        db = SqliteDatabase(db_path=db_path)
        book_repo = SqliteBookRepository(db)
        copy_repo = SqliteCopyRepository(db)
        loan_repo = SqliteLoanRepository(db, copy_repo)
    else:
        book_repo = BookRepository()
        copy_repo = CopyRepository()
        loan_repo = LoanRepository()

    service = LibraryService(book_repo, copy_repo, loan_repo)

    if not book_repo.list():
        seed_books(service)

    application.state.service = service
    application.state.search_cache = search_cache
    application.state.db = db

    class CheckoutRequest(BaseModel):
        isbn: str
        borrower_name: str

    class BookImportItem(BaseModel):
        title: str
        author: str
        isbn: str
        copies: int = 1

    @application.middleware("http")
    async def structured_request_logger(request: Request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        logger.info(
            "method=%s path=%s status=%s duration_ms=%.2f",
            request.method,
            request.url.path,
            response.status_code,
            duration_ms,
        )
        return response

    @application.exception_handler(NoCopyAvailableError)
    async def no_copy_available_handler(request: Request, exc: NoCopyAvailableError):
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @application.exception_handler(LoanAlreadyReturnedError)
    async def loan_already_returned_handler(request: Request, exc: LoanAlreadyReturnedError):
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @application.exception_handler(LoanNotFoundError)
    async def loan_not_found_handler(request: Request, exc: LoanNotFoundError):
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @application.get("/books")
    def get_books(
        page: int = Query(1, ge=1),
        page_size: int = Query(10, ge=1, le=50),
    ):
        return service.list_books(page=page, page_size=page_size)

    @application.get("/books/search")
    def search_books(q: str = Query(..., min_length=1)):
        cache_key = q.strip().lower()
        cached = search_cache.get(cache_key)
        if cached is not None:
            return cached
        results = service.search_books(q)
        search_cache.put(cache_key, results)
        return results

    @application.post("/books/import", status_code=201)
    def import_books(books: list[BookImportItem]):
        tx_context = db.immediate_transaction() if db is not None else memory_lock
        added = 0
        skipped_duplicates = 0

        with tx_context:
            seen_isbns = {existing.isbn for existing in book_repo.list()}
            for item in books:
                if item.isbn in seen_isbns:
                    skipped_duplicates += 1
                    continue
                seen_isbns.add(item.isbn)
                service.add_book(
                    title=item.title,
                    author=item.author,
                    isbn=item.isbn,
                    copies=item.copies,
                )
                added += 1

        if added > 0:
            search_cache.invalidate()

        return {
            "total_received": len(books),
            "added": added,
            "skipped_duplicates": skipped_duplicates,
        }

    @application.post("/checkout", status_code=201)
    def checkout_book(payload: CheckoutRequest):
        tx_context = db.immediate_transaction() if db is not None else memory_lock
        with tx_context:
            loan = service.checkout(isbn=payload.isbn, borrower_name=payload.borrower_name)
        search_cache.invalidate()
        return loan

    @application.post("/return/{loan_id}")
    def return_book(loan_id: int):
        tx_context = db.immediate_transaction() if db is not None else memory_lock
        with tx_context:
            loan = service.return_copy(loan_id)
        search_cache.invalidate()
        return loan

    @application.get("/loans/{loan_id}")
    def get_loan(loan_id: int):
        return service.get_loan(loan_id)

    @application.get("/stats")
    def get_stats():
        return {
            "storage_backend": "sqlite" if use_sqlite else "in_memory",
            "search_cache": search_cache.stats(),
        }

    @application.get("/health")
    def health_check():
        db_ok = True
        if db is not None:
            try:
                with db._lock:
                    db._conn.execute("SELECT 1").fetchone()
            except Exception:
                db_ok = False

        status_code = 200 if db_ok else 503
        return JSONResponse(
            status_code=status_code,
            content={
                "status": "healthy" if db_ok else "unhealthy",
                "database": "reachable" if db_ok else "unreachable",
                "storage_backend": "sqlite" if use_sqlite else "in_memory",
                "cache_size": search_cache.stats()["current_size"],
            },
        )

    return application


app = create_app()
