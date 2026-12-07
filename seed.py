from library_service import LibraryService


def seed_books(service: LibraryService) -> None:
    books_data = [
        # Python group (Exact vs Partial match ranking sathi)
        ("Python", "Guido van Rossum", "101", 3),
        ("Fluent Python", "Luciano Ramalho", "102", 2),
        ("Effective Python", "Brett Slatkin", "103", 0),  # 0 copies -> 409 error test sathi
        ("Python Crash Course", "Eric Matthes", "104", 4),
        ("Learning Python", "Mark Lutz", "105", 1),
        ("Python Cookbook", "David Beazley", "106", 2),

        # Clean / Martin group (Title + Author overlap scoring sathi)
        ("Clean Code", "Robert C. Martin", "107", 3),
        ("Clean Architecture", "Robert C. Martin", "108", 2),
        ("The Clean Coder", "Robert C. Martin", "109", 2),
        ("Martin's Guide to Clean Systems", "Robert C. Martin", "110", 1),

        # System / Design group
        ("Designing Data-Intensive Applications", "Martin Kleppmann", "111", 3),
        ("System Design Interview", "Alex Xu", "112", 4),
        ("Understanding Distributed Systems", "Roberto Vitillo", "113", 2),
        ("Operating Systems: Three Easy Pieces", "Remzi Arpaci-Dusseau", "114", 2),
        ("Design Patterns", "Erich Gamma", "115", 3),
        ("Domain-Driven Design", "Eric Evans", "116", 2),

        # Martin Fowler + General CS books (Total 22 books)
        ("Refactoring", "Martin Fowler", "117", 2),
        ("Patterns of Enterprise Application Architecture", "Martin Fowler", "118", 1),
        ("The Pragmatic Programmer", "Andrew Hunt", "119", 3),
        ("Code Complete", "Steve McConnell", "120", 2),
        ("Introduction to Algorithms", "Thomas H. Cormen", "121", 2),
        ("Grokking Algorithms", "Aditya Bhargava", "122", 3),
    ]

    for title, author, isbn, copies in books_data:
        service.add_book(title=title, author=author, isbn=isbn, copies=copies)