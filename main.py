import os
import threading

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

    return application


app = create_app()
