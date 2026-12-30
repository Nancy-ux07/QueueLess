
import os

# Set test environment before importing the application
os.environ["APP_ENV"] = "test"

import pytest

from backend.app.database import Base, engine
from backend.app.models.user import User


@pytest.fixture(autouse=True)
def clean_test_database():
    from backend.app.database import SessionLocal
    from backend.app.models.patient import Patient
    from backend.app.models.token import Token
    from backend.app.models.queue_control import QueueControl

    Base.metadata.create_all(bind=engine)

    db = SessionLocal()

    try:
        db.query(Token).delete(synchronize_session=False)
        db.query(User).delete(synchronize_session=False)
        db.query(Patient).delete(synchronize_session=False)
        db.query(QueueControl).delete(synchronize_session=False)

        db.add(
            QueueControl(
                id=1,
                is_paused=False
            )
        )

        db.commit()

        yield

    finally:
        db.close()
