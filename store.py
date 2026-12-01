class BookRepository:
    def __init__(self):
        self._books = {}

    def add(self, book):
        self._books[book.isbn] = book

    def get(self, isbn):
        return self._books.get(isbn)

    def list(self):
        return list(self._books.values())


class CopyRepository:
    def __init__(self):
        self._copies = {}

    def add(self, copy):
        self._copies[copy.copy_id] = copy

    def get(self, copy_id):
        return self._copies.get(copy_id)

    def list(self):
        return list(self._copies.values())


class LoanRepository:
    def __init__(self):
        self._loans = {}

    def add(self, loan):
        self._loans[loan.loan_id] = loan

    def get(self, loan_id):
        return self._loans.get(loan_id)

    def list(self):
        return list(self._loans.values())