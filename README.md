# ShelfSpace: Library Lending API

A layered library lending service and REST API with an in-memory store, built in Python and FastAPI.

## Module layout
- `models.py`: Book, Copy, and Loan dataclasses
- `store.py`: In-memory repositories (`BookRepository`, `CopyRepository`, `LoanRepository`)
- `library_service.py`: Core business logic (checkout, return_copy, list_overdue, pagination, and relevance search)
- `schemas.py`: Pydantic request and response models
- `seed.py`: Initial catalog seed data
- `main.py`: FastAPI application and REST endpoints
- `test_library_service.py`: Unit tests for the service layer
- `test_api.py`: Integration tests for API endpoints using FastAPI `TestClient`

## API Endpoints
- `GET /books`: List books with pagination (`page`, `page_size`)
- `GET /books/search`: Search books by title or author with relevance ranking (`q`)
- `POST /checkout`: Checkout an available copy of a book (`201 Created` / `409 Conflict`)
- `POST /return/{loan_id}`: Return an active loan (`200 OK` / `409 Conflict` if already returned)
- `GET /loans/{loan_id}`: Fetch loan details by ID (`200 OK` / `404 Not Found`)

## Setup & Run Server
```bash
pip install -r requirements.txt
uvicorn main:app --reload