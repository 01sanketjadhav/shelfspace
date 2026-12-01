from dataclasses import dataclass
from datetime import date


@dataclass

class Book:
    title: str
    author: str
    isbn: str

@dataclass
class Copy:
    copy_id: int
    book: Book
    is_available: bool = True

@dataclass
class Loan:
    loan_id: int
    copy: Copy
    borrower_name: str
    due_date: date
    returned: bool = False