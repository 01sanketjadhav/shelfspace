# ShelfSpace: Library Lending Service

A layered library lending service with an in-memory store, built in Python.

## Module layout
- `models.py`: Book, Copy and Loan dataclasses
- `store.py`: in-memory repositories (BookRepository, CopyRepository, LoanRepository)
- `library_service.py`: business logic (checkout, return_copy, list_overdue)
- `test_library_service.py`: pytest unit tests

## Run the tests
pip install pytest
pytest -v