
from sqlalchemy import (
    Column,
    Integer,
    String,
    Date,
    DateTime,
    ForeignKey,
    UniqueConstraint
)

from sqlalchemy.orm import relationship
from datetime import date, datetime

from backend.app.database import Base


class Token(Base):

    __tablename__ = "tokens"

    __table_args__ = (
        UniqueConstraint(
            "token_date",
            "token_number",
            name="unique_daily_token"
        ),
    )

    id = Column(Integer, primary_key=True, index=True)

    patient_id = Column(
        Integer,
        ForeignKey("patients.id"),
        nullable=False
    )

    token_number = Column(Integer, nullable=False)

    token_date = Column(Date, default=date.today, nullable=False)

    status = Column(
        String(20),
        default="WAITING",
        nullable=False
    )

    created_at = Column(DateTime, default=datetime.now)

    started_at = Column(DateTime, nullable=True)

    completed_at = Column(DateTime, nullable=True)

    patient = relationship("Patient", back_populates="tokens")
