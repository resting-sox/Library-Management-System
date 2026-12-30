import random
from core.books import compute_author_prefix, extract_last_name
from core.database import get_db_connection


TRIVIA_BANK = [
    {
        "category": "Library Trivia",
        "prompt": "Who invented the Dewey Decimal Classification system in 1876?",
        "answer": "Melvil Dewey",
        "choices": ["Melvil Dewey", "Andrew Carnegie", "Johannes Gutenberg", "Jorge Luis Borges"],
        "explanation": "Melvil Dewey first published the system in 1876 while working at Amherst College.",
    },
    {
        "category": "Library Trivia",
        "prompt": "In the Dewey Decimal System, which class covers Literature (800–899)?",
        "answer": "800s",
        "choices": ["200s", "500s", "800s", "900s"],
        "explanation": "The 800s cover Literature, while 500s cover Science and 900s cover History & Geography.",
    },
    {
        "category": "Book Terms",
        "prompt": "What does the acronym ISBN stand for on the back of a book?",
        "answer": "International Standard Book Number",
        "choices": [
            "International Standard Book Number",
            "Indexed Shelf & Binding Number",
            "Internal Serial Bibliography Name",
            "International System of Book Notation",
        ],
        "explanation": "Every distinct book edition receives its own 10- or 13-digit ISBN.",
    },
    {
        "category": "Book Terms",
        "prompt": "What is the printed or decorative label pasted inside a book's front cover to show ownership?",
        "answer": "Bookplate (Ex Libris)",
        "choices": ["Bookplate (Ex Libris)", "Colophon", "Endpaper", "Flyleaf"],
        "explanation": "A bookplate—often inscribed 'Ex Libris'—identifies the library or owner of a volume.",
    },
    {
        "category": "Library Trivia",
        "prompt": "Which ancient Mediterranean city was famous for its Great Library founded under the Ptolemaic dynasty?",
        "answer": "Alexandria",
        "choices": ["Alexandria", "Athens", "Carthage", "Syracuse"],
        "explanation": "The Library of Alexandria was one of the largest and most significant libraries of the ancient world.",
    },
    {
        "category": "Book Terms",
        "prompt": "What do librarians and collectors call handwritten notes left by readers in a book's margins?",
        "answer": "Marginalia",
        "choices": ["Marginalia", "Errata", "Addenda", "Incunabula"],
        "explanation": "Marginalia refers to marks, doodles, or commentary scribbled in the margins of a book.",
    },
    {
        "category": "Book Terms",
        "prompt": "What is the term for a person who loves the smell of old books?",
        "answer": "Bibliosmia",
        "choices": ["Bibliosmia", "Bibliomania", "Logophilia", "Calligraphy"],
        "explanation": "Bibliosmia describes the distinct enjoyment of the aroma of aged paper and ink.",
    },
    {
        "category": "Library Trivia",
        "prompt": "Which institution holds the largest library collection in the world by total cataloged items?",
        "answer": "Library of Congress",
        "choices": [
            "Library of Congress",
            "Bodleian Library",
            "Vatican Apostolic Library",
            "New York Public Library",
        ],
        "explanation": "The U.S. Library of Congress holds over 170 million items across books, maps, and recordings.",
    },
    {
        "category": "Book Terms",
        "prompt": "What are books printed in Europe before the year 1501 called?",
        "answer": "Incunabula",
        "choices": ["Incunabula", "Folios", "Chapbooks", "Codices"],
        "explanation": "Derived from the Latin for 'cradle,' incunabula are books from the earliest era of printing.",
    },
    {
        "category": "Library Trivia",
        "prompt": "In the Dewey Decimal System, which class covers Natural Sciences and Mathematics?",
        "answer": "500s",
        "choices": ["100s", "300s", "500s", "700s"],
        "explanation": "The 500s cover Science & Math, 100s cover Philosophy, 300s Social Sciences, and 700s Arts.",
    },
    {
        "category": "Book Terms",
        "prompt": "What is the spine-side fold of a printed book where the pages are bound together called?",
        "answer": "The Gutter",
        "choices": ["The Gutter", "The Fore-edge", "The Deckle", "The Bleed"],
        "explanation": "The gutter is the inner margin between facing pages where they meet at the binding.",
    },
    {
        "category": "Book ID Decoder",
        "prompt": "In Dewey's 7-digit Book ID system (A = 01 ... Z = 26), what does the prefix '0102' represent?",
        "answer": "An author last name starting with 'AB'",
        "choices": [
            "An author last name starting with 'AB'",
            "Shelf 01, Row 02",
            "Published in January 2002",
            "Book #102 in the Fiction aisle",
        ],
        "explanation": "A = 01 and B = 02, so '0102' encodes an author filing last name beginning with AB.",
    },
]


def _make_prefix_distractors(correctPrefix):
    distractors = set()
    firstNum = int(correctPrefix[:2])
    secondNum = int(correctPrefix[2:])

    # Nearby plausible shifts + swapped digits
    candidates = [
        f"{secondNum:02d}{firstNum:02d}" if secondNum > 0 else "",
        f"{max(1, min(26, firstNum + 1)):02d}{secondNum:02d}",
        f"{max(1, min(26, firstNum - 1)):02d}{secondNum:02d}",
        f"{firstNum:02d}{max(1, min(26, secondNum + 2)):02d}",
        f"{firstNum:02d}{max(1, min(26, secondNum - 1)):02d}",
    ]
    for code in candidates:
        if code and len(code) == 4 and code != correctPrefix:
            distractors.add(code)

    while len(distractors) < 3:
        a = random.randint(1, 26)
        b = random.randint(1, 26)
        code = f"{a:02d}{b:02d}"
        if code != correctPrefix:
            distractors.add(code)

    picked = random.sample(list(distractors), 3)
    return picked


def _build_catalog_questions():
    conn = get_db_connection()
    try:
        rows = conn.execute(
            """
            SELECT bookId, title, author, genre, publishYear
            FROM books
            ORDER BY bookId ASC
            """
        ).fetchall()
    finally:
        conn.close()

    if not rows:
        return []

    # Deduplicate multiple copies of the same title/author
    uniqueBooks = []
    seenKeys = set()
    for row in rows:
        key = (row["title"].strip().lower(), row["author"].strip().lower())
        if key not in seenKeys:
            seenKeys.add(key)
            uniqueBooks.append(dict(row))

    allAuthors = sorted({b["author"].strip() for b in uniqueBooks if b["author"].strip()})
    allGenres = sorted({b["genre"].strip() for b in uniqueBooks if b["genre"].strip()})

    questions = []
    shuffledBooks = list(uniqueBooks)
    random.shuffle(shuffledBooks)

    # 1. Author Match Questions
    if len(allAuthors) >= 4:
        for book in shuffledBooks[:4]:
            correctAuthor = book["author"].strip()
            wrongAuthors = random.sample(
                [a for a in allAuthors if a != correctAuthor], 3
            )
            choices = wrongAuthors + [correctAuthor]
            random.shuffle(choices)
            questions.append(
                {
                    "category": "From Your Catalog",
                    "prompt": f"Who is the author of '{book['title']}'?",
                    "answer": correctAuthor,
                    "choices": choices,
                    "explanation": f"'{book['title']}' is cataloged under {correctAuthor} (ID {book['bookId']}).",
                }
            )

    # 2. Genre Match Questions
    if len(allGenres) >= 4:
        for book in shuffledBooks[2:6]:
            correctGenre = book["genre"].strip()
            if not correctGenre:
                continue
            wrongGenres = random.sample(
                [g for g in allGenres if g != correctGenre], 3
            )
            choices = wrongGenres + [correctGenre]
            random.shuffle(choices)
            questions.append(
                {
                    "category": "From Your Catalog",
                    "prompt": f"Which genre is '{book['title']}' filed under in this library?",
                    "answer": correctGenre,
                    "choices": choices,
                    "explanation": f"In this library's catalog, '{book['title']}' is listed under {correctGenre}.",
                }
            )

    # 3. Publish Year Questions
    booksWithYear = [b for b in shuffledBooks if b.get("publishYear")]
    for book in booksWithYear[:3]:
        year = int(book["publishYear"])
        offsets = random.sample([-12, -7, -4, -2, 3, 5, 8, 11], 3)
        wrongYears = [str(max(1450, min(2026, year + off))) for off in offsets]
        # Ensure all 4 strings are unique
        yearSet = {str(year)}
        cleanWrongs = []
        for wy in wrongYears:
            if wy not in yearSet:
                yearSet.add(wy)
                cleanWrongs.append(wy)
        while len(cleanWrongs) < 3:
            alt = str(max(1450, min(2026, year + random.randint(-15, 15))))
            if alt not in yearSet:
                yearSet.add(alt)
                cleanWrongs.append(alt)

        choices = cleanWrongs + [str(year)]
        random.shuffle(choices)
        questions.append(
            {
                "category": "From Your Catalog",
                "prompt": f"In what year was '{book['title']}' by {book['author']} published?",
                "answer": str(year),
                "choices": choices,
                "explanation": f"'{book['title']}' was published in {year}.",
            }
        )

    # 4. Dewey 7-Digit Book ID Prefix Questions
    for book in shuffledBooks[:3]:
        lastName = extract_last_name(book["author"])
        prefix = compute_author_prefix(lastName)
        if not prefix:
            continue
        wrongPrefixes = _make_prefix_distractors(prefix)
        choices = wrongPrefixes + [prefix]
        random.shuffle(choices)
        letters = [ch for ch in lastName.upper() if ch.isalpha()]
        letterPair = "".join(letters[:2])
        questions.append(
            {
                "category": "Book ID Decoder",
                "prompt": (
                    f"Using Dewey's A=01..Z=26 rule, what 4-digit author prefix "
                    f"belongs to {book['author']} ('{book['title']}')?"
                ),
                "answer": prefix,
                "choices": choices,
                "explanation": f"Last name '{lastName}' starts with '{letterPair}', which encodes to {prefix}.",
            }
        )

    random.shuffle(questions)
    return questions


def generate_quiz_questions(numQuestions=8):
    catalogPool = _build_catalog_questions()
    triviaPool = []
    for item in TRIVIA_BANK:
        choicesCopy = list(item["choices"])
        random.shuffle(choicesCopy)
        triviaPool.append(
            {
                "category": item["category"],
                "prompt": item["prompt"],
                "answer": item["answer"],
                "choices": choicesCopy,
                "explanation": item["explanation"],
            }
        )
    random.shuffle(triviaPool)

    # Aim for roughly half catalog questions + half general library trivia
    targetCatalog = min(len(catalogPool), max(1, numQuestions // 2))
    selected = catalogPool[:targetCatalog]

    remainingSlots = numQuestions - len(selected)
    selected.extend(triviaPool[:remainingSlots])

    # If still short (e.g. requested 10 with small trivia pool), top up from remaining catalog pool
    if len(selected) < numQuestions:
        selected.extend(catalogPool[targetCatalog : targetCatalog + (numQuestions - len(selected))])

    random.shuffle(selected)
    return selected[:numQuestions]


def get_score_rank(score, total):
    if total <= 0:
        return "Curious Browser", "Give the quiz a try to earn your library rank!"

    pct = (score / total) * 100
    if pct == 100:
        return "Grand Archivist", "Flawless score! You basically know every shelf by heart."
    if pct >= 80:
        return "Certified Head Bookworm", "Impressive memory—you clearly belong among the stacks."
    if pct >= 60:
        return "Dedicated Shelf Browser", "Solid work! A few more visits to the catalog and you'll ace it."
    if pct >= 40:
        return "Weekend Reader", "Not bad at all—browse a few more titles and try another round."
    return "First-Time Visitor", "Every great reader starts somewhere! Play again to beat your score."