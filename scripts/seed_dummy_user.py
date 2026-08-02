"""Seed a single dummy Indian user into the spendly.db users table.

Reusable: if the generated email already exists, the loop keeps picking
a new numeric suffix until it lands on a free email.

Usage:
    python scripts/seed_dummy_user.py
"""
import random
import sys
from datetime import datetime
from pathlib import Path

# Make the repo root importable so we can use the project's get_db() helper
# regardless of the directory the script is invoked from.
REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from werkzeug.security import generate_password_hash  # noqa: E402

from database.db import get_db  # noqa: E402


# Common Indian first names across regions — north, south, east, west.
FIRST_NAMES = [
    "Aarav", "Vihaan", "Aditya", "Rahul", "Rohan", "Karan", "Arjun", "Ishaan",
    "Aryan", "Kunal", "Priya", "Anjali", "Pooja", "Neha", "Sneha", "Kavya",
    "Riya", "Diya", "Saanvi", "Aditi", "Ananya", "Meera", "Tara", "Nisha",
    "Vikram", "Sandeep", "Manish", "Suresh", "Ramesh", "Dinesh", "Mukesh",
    "Pradeep", "Sandeep", "Anand", "Ravi", "Sanjay", "Ajay", "Vinay",
    "Rajesh", "Mahesh", "Ganesh", "Naresh", "Hitesh", "Jignesh", "Kalpesh",
    "Karthik", "Vignesh", "Harish", "Naveen", "Deepak", "Siddharth",
    "Rohit", "Mohit", "Aman", "Akash", "Vivek", "Nikhil", "Pranav",
    "Ankita", "Deepa", "Lakshmi", "Padma", "Radha", "Sita", "Geeta",
    "Kavitha", "Sunita", "Anitha", "Rekha", "Shanti", "Asha", "Usha",
]

# Common Indian last names spanning regions and communities.
LAST_NAMES = [
    "Sharma", "Verma", "Patel", "Gupta", "Iyer", "Iyengar", "Nair", "Pillai",
    "Reddy", "Rao", "Naidu", "Murthy", "Krishnan", "Kumar", "Singh", "Yadav",
    "Yadav", "Chauhan", "Thakur", "Mishra", "Pandey", "Joshi", "Tiwari",
    "Saxena", "Mehta", "Shah", "Desai", "Modi", "Trivedi", "Bhatt", "Dave",
    "Khatri", "Soni", "Agarwal", "Mittal", "Bansal", "Jain", "Khandelwal",
    "Chopra", "Kapoor", "Khanna", "Malhotra", "Arora", "Sethi", "Bhatia",
    "Srinivasan", "Raman", "Bhat", "Hegde", "Shenoy", "Kamath", "Kulkarni",
    "Deshpande", "Joshi", "Bhave", "Limaye", "Kale", "Patil", "Kadam",
    "Banerjee", "Chatterjee", "Mukherjee", "Dasgupta", "Sen", "Roy", "Bose",
    "Dutta", "Ganguly", "Chakraborty", "Bhattacharya", "Saha", "Biswas",
    "Khan", "Ahmad", "Hussain", "Sheikh", "Qureshi", "Siddiqui",
    "Mukherjee", "Rathore", "Pawar", "Pawar", "Bhonsale",
]


def make_email(first: str, last: str) -> str:
    """Build an email like 'rahul.sharma91@gmail.com' with a numeric suffix."""
    suffix = random.randint(10, 999)
    handle = f"{first.lower()}.{last.lower()}"
    return f"{handle}{suffix}@gmail.com"


def email_exists(conn, email: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM users WHERE email = ?", (email,)
    ).fetchone()
    return row is not None


def main() -> None:
    conn = get_db()
    try:
        # Pick a unique (first, last, email) combo. Up to 50 attempts covers
        # collisions on a table that already holds a handful of users.
        for _ in range(50):
            first = random.choice(FIRST_NAMES)
            last = random.choice(LAST_NAMES)
            email = make_email(first, last)
            if not email_exists(conn, email):
                break
        else:
            raise RuntimeError("Could not find a unique email after 50 attempts")

        name = f"{first} {last}"
        password_hash = generate_password_hash("password123")
        created_at = datetime.now().isoformat(timespec="seconds")

        cur = conn.execute(
            "INSERT INTO users (name, email, password_hash, created_at) "
            "VALUES (?, ?, ?, ?)",
            (name, email, password_hash, created_at),
        )
        conn.commit()
        user_id = cur.lastrowid

        print("User seeded successfully:")
        print(f"  id    : {user_id}")
        print(f"  name  : {name}")
        print(f"  email : {email}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
