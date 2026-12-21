"""
Populate the database with demo data (for local use only).
Usage: uv run python seed.py

The demo accounts have publicly known passwords, so the script refuses to run
when HTTPS_ONLY=true (production).
"""
import os
import sys

from dotenv import load_dotenv

load_dotenv()

from database import SessionLocal, run_migrations
import models
import auth as auth_utils


def seed() -> None:
    if os.getenv("HTTPS_ONLY", "false").lower() == "true":
        sys.exit("seed.py creates demo accounts with known passwords. Do not run it in production.")

    run_migrations()  # create or update the tables first
    db = SessionLocal()

    if db.query(models.User).count() > 0:
        print("Database already seeded. Skipping.")
        db.close()
        return

    # Users
    admin = models.User(
        name="Admin",
        email="admin@home.local",
        hashed_password=auth_utils.hash_password("admin1234"),
        role=models.UserRole.superuser,
    )
    anna = models.User(
        name="Anna Kowalska",
        email="anna@home.local",
        hashed_password=auth_utils.hash_password("user1234"),
        role=models.UserRole.user,
    )
    piotr = models.User(
        name="Piotr Nowak",
        email="piotr@home.local",
        hashed_password=auth_utils.hash_password("user1234"),
        role=models.UserRole.user,
    )
    db.add_all([admin, anna, piotr])

    # Items: name and description are in Polish, name_en and description_en in
    # English. If the English text is missing, the page shows the Polish one.
    items = [
        models.Item(
            name="Wiertarka Bosch GSB 13 RE",
            name_en="Bosch GSB 13 RE Drill",
            description="Wiertarka udarowa w świetnym stanie. Komplet wierteł w zestawie.",
            description_en="Impact drill in excellent condition. Full drill bit set included.",
            category="tools",
            available=True,
        ),
        models.Item(
            name="Drabina aluminiowa 3 m",
            name_en="Aluminium Ladder 3 m",
            description="Lekka drabina aluminiowa, wytrzymuje do 150 kg. Idealna do prac na wysokości.",
            description_en="Light aluminium ladder that holds up to 150 kg. Good for work at height.",
            category="tools",
            available=True,
        ),
        models.Item(
            name="Szlifierka kątowa 125 mm",
            name_en="Angle Grinder 125 mm",
            description="Szlifierka kątowa z tarczami tnącymi i szlifierskimi w zestawie.",
            description_en="Angle grinder with cutting and grinding discs included.",
            category="tools",
            available=True,
        ),
        models.Item(
            name="Namiot kempingowy 4-osobowy",
            name_en="4-Person Camping Tent",
            description="Namiot Coleman 4 osoby. Odporny na deszcz, łatwy montaż. Idealny na weekendowe wyjazdy.",
            description_en="Coleman 4-person tent. Waterproof, quick to pitch. Great for weekend trips.",
            category="other",
            available=True,
        ),
        models.Item(
            name="Harry Potter: komplet (7 tomów)",
            name_en="Harry Potter: Complete Set (7 volumes)",
            description="Pełna seria Harry Potter po polsku. Twarda oprawa, stan bardzo dobry.",
            description_en="Full Harry Potter series. Hardcover, very good condition.",
            category="books",
            available=True,
        ),
        models.Item(
            name="Odkurzacz Dyson V11",
            name_en="Dyson V11 Vacuum",
            description="Bezprzewodowy odkurzacz Dyson V11. Doskonały do dużych powierzchni. Czas pracy ~60 min.",
            description_en="Cordless Dyson V11. Excellent for large areas. Runtime ~60 min.",
            category="other",
            available=True,
        ),
    ]
    db.add_all(items)
    db.commit()

    print("Database seeded successfully.")
    print()
    print("Demo accounts (local use only, the passwords are public):")
    print("  Admin:   admin@home.local  / admin1234")
    print("  User 1:  anna@home.local   / user1234")
    print("  User 2:  piotr@home.local  / user1234")
    db.close()


if __name__ == "__main__":
    seed()
