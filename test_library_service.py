from datetime import date

import pytest

from library_service import (LibraryService, NoCopyAvailableError,
                             LoanNotFoundError, LoanAlreadyReturnedError)
from store import BookRepository, CopyRepository, LoanRepository


@pytest.fixture
def service():
    svc = LibraryService(BookRepository(), CopyRepository(), LoanRepository())
    svc.add_book("Clean Code", "Robert Martin", "111", copies=1)
    return svc


def test_successful_checkout(service):
    loan = service.checkout("111", "Sanket", today=date(2026, 12, 1))
    assert loan.due_date == date(2026, 12, 15)
    assert loan.copy.is_available is False
    assert loan.returned is False


def test_checkout_no_copies_available(service):
    service.checkout("111", "Sanket")
    with pytest.raises(NoCopyAvailableError):
        service.checkout("111", "Amit")


def test_successful_return(service):
    loan = service.checkout("111", "Sanket")
    service.return_copy(loan.loan_id)
    assert loan.returned is True
    assert loan.copy.is_available is True


def test_return_already_returned_loan(service):
    loan = service.checkout("111", "Sanket")
    service.return_copy(loan.loan_id)
    with pytest.raises(LoanAlreadyReturnedError):
        service.return_copy(loan.loan_id)


def test_return_bad_loan_id(service):
    with pytest.raises(LoanNotFoundError):
        service.return_copy(999)


def test_list_overdue(service):
    service.checkout("111", "Sanket", today=date(2026, 12, 1))
    assert len(service.list_overdue(date(2026, 12, 20))) == 1
    assert len(service.list_overdue(date(2026, 12, 10))) == 0