from contextlib import contextmanager
from datetime import date
import sqlite3
import threading

from models import Book, Copy, Loan


class _TrackedCopy(Copy):
    """Copy subclass that persists is_available mutations straight to SQLite."""

    def __init__(self, copy_id: int, book: Book, is_available: bool, db: "SqliteDatabase"):
        object.__setattr__(self, "_db", db)
        super().__init__(copy_id=copy_id, book=book, is_available=is_available)

    def __setattr__(self, name, value):
        super().__setattr__(name, value)
        if name == "is_available" and hasattr(self, "_db"):
            self._db.update_copy_availability(self.copy_id, bool(value))


class _TrackedLoan(Loan):
    """Loan subclass that persists returned mutations straight to SQLite."""

    def __init__(
        self,
        loan_id: int,
        copy: Copy,
        borrower_name: str,
        due_date: date,
        returned: bool,
        db: "SqliteDatabase",
    ):
        object.__setattr__(self, "_db", db)
        super().__init__(
            loan_id=loan_id,
            copy=copy,
            borrower_name=borrower_name,
            due_date=due_date,
            returned=returned,
        )

    def __setattr__(self, name, value):
        super().__setattr__(name, value)
        if name == "returned" and hasattr(self, "_db"):
            self._db.update_loan_returned(self.loan_id, bool(value))


class SqliteDatabase:
    def __init__(self, db_path: str = "shelfspace.db"):
        self.db_path = db_path
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(
            self.db_path,
            check_same_thread=False,
            isolation_level=None,
        )
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self):
        with self._lock:
            self._conn.execute("PRAGMA foreign_keys = ON;")
            self._conn.execute("PRAGMA busy_timeout = 5000;")
            self._conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS books (
                    isbn TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    author TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS copies (
                    copy_id INTEGER PRIMARY KEY,
                    isbn TEXT NOT NULL,
                    is_available INTEGER NOT NULL DEFAULT 1,
                    FOREIGN KEY (isbn) REFERENCES books(isbn)
                );

                CREATE TABLE IF NOT EXISTS loans (
                    loan_id INTEGER PRIMARY KEY,
                    copy_id INTEGER NOT NULL,
                    borrower_name TEXT NOT NULL,
                    due_date TEXT NOT NULL,
                    returned INTEGER NOT NULL DEFAULT 0,
                    FOREIGN KEY (copy_id) REFERENCES copies(copy_id)
                );

                CREATE UNIQUE INDEX IF NOT EXISTS idx_active_copy_loan
                ON loans(copy_id) WHERE returned = 0;
                """
            )

    @contextmanager
    def immediate_transaction(self):
        with self._lock:
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                yield self._conn
                self._conn.execute("COMMIT")
            except Exception:
                if self._conn.in_transaction:
                    self._conn.execute("ROLLBACK")
                raise

    def update_copy_availability(self, copy_id: int, is_available: bool):
        with self._lock:
            self._conn.execute(
                "UPDATE copies SET is_available = ? WHERE copy_id = ?",
                (1 if is_available else 0, copy_id),
            )
            if not self._conn.in_transaction:
                self._conn.commit()

    def update_loan_returned(self, loan_id: int, returned: bool):
        with self._lock:
            self._conn.execute(
                "UPDATE loans SET returned = ? WHERE loan_id = ?",
                (1 if returned else 0, loan_id),
            )
            if not self._conn.in_transaction:
                self._conn.commit()

    def close(self):
        with self._lock:
            self._conn.close()


class SqliteBookRepository:
    def __init__(self, db: SqliteDatabase):
        self.db = db

    def add(self, book: Book):
        with self.db._lock:
            self.db._conn.execute(
                "INSERT OR REPLACE INTO books (isbn, title, author) VALUES (?, ?, ?)",
                (book.isbn, book.title, book.author),
            )

    def get(self, isbn: str):
        with self.db._lock:
            row = self.db._conn.execute(
                "SELECT isbn, title, author FROM books WHERE isbn = ?",
                (isbn,),
            ).fetchone()
            if row is None:
                return None
            return Book(title=row["title"], author=row["author"], isbn=row["isbn"])

    def list(self):
        with self.db._lock:
            rows = self.db._conn.execute(
                "SELECT isbn, title, author FROM books ORDER BY rowid ASC"
            ).fetchall()
            return [
                Book(title=r["title"], author=r["author"], isbn=r["isbn"])
                for r in rows
            ]


class SqliteCopyRepository:
    def __init__(self, db: SqliteDatabase):
        self.db = db

    def add(self, copy: Copy):
        with self.db._lock:
            self.db._conn.execute(
                "INSERT OR REPLACE INTO copies (copy_id, isbn, is_available) VALUES (?, ?, ?)",
                (copy.copy_id, copy.book.isbn, 1 if copy.is_available else 0),
            )

    def get(self, copy_id: int):
        with self.db._lock:
            row = self.db._conn.execute(
                """
                SELECT c.copy_id, c.is_available, b.isbn, b.title, b.author
                FROM copies c
                JOIN books b ON c.isbn = b.isbn
                WHERE c.copy_id = ?
                """,
                (copy_id,),
            ).fetchone()
            if row is None:
                return None
            book = Book(title=row["title"], author=row["author"], isbn=row["isbn"])
            return _TrackedCopy(
                copy_id=row["copy_id"],
                book=book,
                is_available=bool(row["is_available"]),
                db=self.db,
            )

    def list(self):
        with self.db._lock:
            rows = self.db._conn.execute(
                """
                SELECT c.copy_id, c.is_available, b.isbn, b.title, b.author
                FROM copies c
                JOIN books b ON c.isbn = b.isbn
                ORDER BY c.copy_id ASC
                """
            ).fetchall()
            return [
                _TrackedCopy(
                    copy_id=r["copy_id"],
                    book=Book(title=r["title"], author=r["author"], isbn=r["isbn"]),
                    is_available=bool(r["is_available"]),
                    db=self.db,
                )
                for r in rows
            ]


class SqliteLoanRepository:
    def __init__(self, db: SqliteDatabase, copy_repo: SqliteCopyRepository):
        self.db = db
        self.copy_repo = copy_repo

    def add(self, loan: Loan):
        with self.db._lock:
            self.db._conn.execute(
                """
                INSERT INTO loans (loan_id, copy_id, borrower_name, due_date, returned)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    loan.loan_id,
                    loan.copy.copy_id,
                    loan.borrower_name,
                    loan.due_date.isoformat(),
                    1 if loan.returned else 0,
                ),
            )

    def get(self, loan_id: int):
        with self.db._lock:
            row = self.db._conn.execute(
                "SELECT loan_id, copy_id, borrower_name, due_date, returned FROM loans WHERE loan_id = ?",
                (loan_id,),
            ).fetchone()
            if row is None:
                return None
            copy = self.copy_repo.get(row["copy_id"])
            return _TrackedLoan(
                loan_id=row["loan_id"],
                copy=copy,
                borrower_name=row["borrower_name"],
                due_date=date.fromisoformat(row["due_date"]),
                returned=bool(row["returned"]),
                db=self.db,
            )

    def list(self):
        with self.db._lock:
            rows = self.db._conn.execute(
                "SELECT loan_id, copy_id, borrower_name, due_date, returned FROM loans ORDER BY loan_id ASC"
            ).fetchall()
            loans = []
            for r in rows:
                copy = self.copy_repo.get(r["copy_id"])
                loans.append(
                    _TrackedLoan(
                        loan_id=r["loan_id"],
                        copy=copy,
                        borrower_name=r["borrower_name"],
                        due_date=date.fromisoformat(r["due_date"]),
                        returned=bool(r["returned"]),
                        db=self.db,
                    )
                )
            return loans
