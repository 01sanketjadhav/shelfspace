import pytest
from fastapi.testclient import TestClient

from library_service import LibraryService
from main import app
from seed import seed_books
from store import BookRepository, CopyRepository, LoanRepository
import main


@pytest.fixture(autouse=True)
def reset_state():
    """Pratyek test aadhi fresh in-memory database ani seed books set karne."""
    main.service = LibraryService(BookRepository(), CopyRepository(), LoanRepository())
    seed_books(main.service)
    yield


client = TestClient(app)


def test_list_books_pagination():
    res = client.get("/books?page=1&page_size=5")
    assert res.status_code == 200
    data = res.json()
    assert isinstance(data, list)
    assert len(data) == 5


def test_search_relevance_ranking():
    res = client.get("/books/search?q=python")
    assert res.status_code == 200
    results = res.json()
    assert len(results) >= 3
    assert results[0]["title"].lower() == "python"


def test_checkout_and_return_lifecycle():
    books = client.get("/books?page=1&page_size=25").json()
    available_isbn = next(
        b["isbn"] for b in books if b.get("available_copies", 1) > 0
    )

    # 1. Book checkout karne
    checkout_res = client.post(
        "/checkout",
        json={"isbn": available_isbn, "borrower_name": "Aarav"},
    )
    assert checkout_res.status_code == 201
    loan = checkout_res.json()
    loan_id = loan.get("loan_id") or loan.get("id")

    # 2. Loan details fetch karne
    get_res = client.get(f"/loans/{loan_id}")
    assert get_res.status_code == 200
    assert get_res.json()["borrower_name"] == "Aarav"

    # 3. Book return karne
    ret_res = client.post(f"/return/{loan_id}")
    assert ret_res.status_code == 200
    ret_data = ret_res.json()
    assert ret_data["copy"]["is_available"] is True

    # 4. Parat return karaycha prayatna (409 Conflict aala pahije)
    dup_res = client.post(f"/return/{loan_id}")
    assert dup_res.status_code == 409


def test_checkout_no_copies_returns_409():
    res = client.post(
        "/checkout",
        json={"isbn": "978-0596007126", "borrower_name": "Riya"},
    )
    assert res.status_code == 409


def test_loan_not_found_returns_404():
    res = client.get("/loans/9999")
    assert res.status_code == 404