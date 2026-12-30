
from getpass import getpass

from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from backend.app.database import SessionLocal
from backend.app.models.user import User
from backend.app.models.patient import Patient
from backend.app.services.security import hash_password
from backend.app.models.token import Token

ALLOWED_ROLES = {
    "PATIENT",
    "RECEPTIONIST",
    "DOCTOR"
}


def create_user():

    db = SessionLocal()

    try:
        print("\nQueueLess - Create User\n")

        username = input("Enter username: ").strip()

        if len(username) < 3 or len(username) > 80:
            print("Username must be between 3 and 80 characters.")
            return

        existing_user = db.query(User).filter(
            User.username == username
        ).first()

        if existing_user:
            print("Username already exists.")
            return

        print("\nAvailable roles:")
        print("1. PATIENT")
        print("2. RECEPTIONIST")
        print("3. DOCTOR")

        role_map = {
            "1": "PATIENT",
            "2": "RECEPTIONIST",
            "3": "DOCTOR"
        }

        role_choice = input("Select role (1/2/3): ").strip()
        role = role_map.get(role_choice)

        if role not in ALLOWED_ROLES:
            print("Invalid role selection.")
            return

        patient_id = None

        if role == "PATIENT":

            try:
                patient_id = int(
                    input("Enter existing Patient ID: ")
                )
            except ValueError:
                print("Invalid Patient ID.")
                return

            patient = db.query(Patient).filter(
                Patient.id == patient_id
            ).first()

            if not patient:
                print("Patient record not found.")
                return

            existing_link = db.query(User).filter(
                User.patient_id == patient_id
            ).first()

            if existing_link:
                print("This patient already has a user account.")
                return

        password = getpass("Enter password: ")
        confirm_password = getpass("Confirm password: ")

        if len(password) < 8 or len(password) > 128:
            print("Password must be between 8 and 128 characters.")
            return

        if password != confirm_password:
            print("Passwords do not match.")
            return

        new_user = User(
            username=username,
            password_hash=hash_password(password),
            role=role,
            patient_id=patient_id,
            is_active=True
        )

        db.add(new_user)
        db.commit()

        print("\nUser created successfully!")
        print("Username:", new_user.username)
        print("Role:", new_user.role)

        if patient_id is not None:
            print("Linked Patient ID:", patient_id)

    except IntegrityError:
        db.rollback()
        print("Username or patient account link already exists.")

    except SQLAlchemyError:
        db.rollback()
        print("Database error. User could not be created.")

    finally:
        db.close()


if __name__ == "__main__":
    create_user()
