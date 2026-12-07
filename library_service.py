from datetime import date, timedelta

from models import Book, Copy, Loan


class NoCopyAvailableError(Exception):
    pass


class LoanNotFoundError(Exception):
    pass


class LoanAlreadyReturnedError(Exception):
    pass


class LibraryService:
    LOAN_DAYS = 14

    def __init__(self, book_repo, copy_repo, loan_repo):
        self.book_repo = book_repo
        self.copy_repo = copy_repo
        self.loan_repo = loan_repo

    def add_book(self, title, author, isbn, copies=1):
        book = self.book_repo.get(isbn)
        if book is None:
            book = Book(title, author, isbn)
            self.book_repo.add(book)
        for _ in range(copies):
            copy_id = len(self.copy_repo.list()) + 1
            self.copy_repo.add(Copy(copy_id, book))
        return book

    def checkout(self, isbn, borrower_name, today=None):
        today = today or date.today()
        for copy in self.copy_repo.list():
            if copy.book.isbn == isbn and copy.is_available:
                copy.is_available = False
                loan = Loan(
                    loan_id=len(self.loan_repo.list()) + 1,
                    copy=copy,
                    borrower_name=borrower_name,
                    due_date=today + timedelta(days=self.LOAN_DAYS),
                )
                self.loan_repo.add(loan)
                return loan
        raise NoCopyAvailableError(f"No copy available for ISBN {isbn}")

    def return_copy(self, loan_id):
        loan = self.loan_repo.get(loan_id)
        if loan is None:
            raise LoanNotFoundError(f"Loan {loan_id} not found")
        if loan.returned:
            raise LoanAlreadyReturnedError(f"Loan {loan_id} already returned")
        loan.returned = True
        loan.copy.is_available = True
        return loan

    # Stretch goal
    def list_overdue(self, today):
        return [l for l in self.loan_repo.list()
                if not l.returned and l.due_date < today]

from datetime import date, timedelta

from models import Book, Copy, Loan


class NoCopyAvailableError(Exception):
    pass


class LoanNotFoundError(Exception):
    pass


class LoanAlreadyReturnedError(Exception):
    pass


class LibraryService:
    LOAN_DAYS = 14

    def __init__(self, book_repo, copy_repo, loan_repo):
        self.book_repo = book_repo
        self.copy_repo = copy_repo
        self.loan_repo = loan_repo

    def add_book(self, title, author, isbn, copies=1):
        book = self.book_repo.get(isbn)
        if book is None:
            book = Book(title, author, isbn)
            self.book_repo.add(book)
        for _ in range(copies):
            copy_id = len(self.copy_repo.list()) + 1
            self.copy_repo.add(Copy(copy_id, book))
        return book

    def checkout(self, isbn, borrower_name, today=None):
        today = today or date.today()
        for copy in self.copy_repo.list():
            if copy.book.isbn == isbn and copy.is_available:
                copy.is_available = False
                loan = Loan(
                    loan_id=len(self.loan_repo.list()) + 1,
                    copy=copy,
                    borrower_name=borrower_name,
                    due_date=today + timedelta(days=self.LOAN_DAYS),
                )
                self.loan_repo.add(loan)
                return loan
        raise NoCopyAvailableError(f"No copy available for ISBN {isbn}")

    def return_copy(self, loan_id):
        loan = self.loan_repo.get(loan_id)
        if loan is None:
            raise LoanNotFoundError(f"Loan {loan_id} not found")
        if loan.returned:
            raise LoanAlreadyReturnedError(f"Loan {loan_id} already returned")
        loan.returned = True
        loan.copy.is_available = True
        return loan

    def list_overdue(self, today):
        return [l for l in self.loan_repo.list()
                if not l.returned and l.due_date < today]

    # --- WEEK 2 NAVIN METHODS ---

    def list_books(self, page=1, page_size=10):
        books = self.book_repo.list()
        start = (page - 1) * page_size
        end = start + page_size
        return books[start:end]

    def get_loan(self, loan_id):
        loan = self.loan_repo.get(loan_id)
        if loan is None:
            raise LoanNotFoundError(f"Loan {loan_id} not found")
        return loan

    def search_books(self, query):
        q = query.strip().lower()
        if not q:
            return []

        scored = []
        for book in self.book_repo.list():
            score = 0
            title_lower = book.title.lower()
            author_lower = book.author.lower()

            if title_lower == q:
                score += 10
            elif q in title_lower:
                score += 5

            if q in author_lower:
                score += 3

            if score > 0:
                scored.append((score, book))

        scored.sort(key=lambda item: item[0], reverse=True)
        return [book for _, book in scored[:10]]