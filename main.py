from fastapi import FastAPI, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from library_service import (
    LibraryService,
    LoanAlreadyReturnedError,
    LoanNotFoundError,
    NoCopyAvailableError,
)
from seed import seed_books
from store import BookRepository, CopyRepository, LoanRepository

app = FastAPI(title="ShelfSpace: Library Lending API")

# In-memory store ani service initialize karun 22 books seed karne
service = LibraryService(BookRepository(), CopyRepository(), LoanRepository())
seed_books(service)


# POST /checkout request body sathi schema
class CheckoutRequest(BaseModel):
    isbn: str
    borrower_name: str


# --- Domain Exceptions -> HTTP Status Mapping ---
@app.exception_handler(NoCopyAvailableError)
async def no_copy_available_handler(request: Request, exc: NoCopyAvailableError):
    return JSONResponse(status_code=409, content={"detail": str(exc)})


@app.exception_handler(LoanAlreadyReturnedError)
async def loan_already_returned_handler(request: Request, exc: LoanAlreadyReturnedError):
    return JSONResponse(status_code=409, content={"detail": str(exc)})


@app.exception_handler(LoanNotFoundError)
async def loan_not_found_handler(request: Request, exc: LoanNotFoundError):
    return JSONResponse(status_code=404, content={"detail": str(exc)})


# --- REST API Endpoints ---
@app.get("/books")
def get_books(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=50),
):
    return service.list_books(page=page, page_size=page_size)


@app.get("/books/search")
def search_books(q: str = Query(..., min_length=1)):
    return service.search_books(q)


@app.post("/checkout", status_code=201)
def checkout_book(payload: CheckoutRequest):
    return service.checkout(isbn=payload.isbn, borrower_name=payload.borrower_name)


@app.post("/return/{loan_id}")
def return_book(loan_id: int):
    return service.return_copy(loan_id)


@app.get("/loans/{loan_id}")
def get_loan(loan_id: int):
    return service.get_loan(loan_id)