from app.config import ADMIN_EMAIL, ADMIN_PASSWORD
from app.db import close_db, connect_db, utc_now
from app.security import hash_password


def main():
    email = ADMIN_EMAIL.strip().lower()
    password = ADMIN_PASSWORD
    if not email or not password:
        raise SystemExit("Set ADMIN_EMAIL and ADMIN_PASSWORD in backend/.env first.")

    db = connect_db()
    try:
        if db.users.find_one({"email": email}, {"_id": 1}):
            print(f"Admin already exists: {email}")
            return
        now = utc_now()
        db.users.insert_one(
            {
                "name": "System Admin",
                "email": email,
                "passwordHash": hash_password(password),
                "role": "admin",
                "active": True,
                "createdAt": now,
                "updatedAt": now,
            }
        )
        print(f"Seeded admin: {email}")
    finally:
        close_db()


if __name__ == "__main__":
    main()
