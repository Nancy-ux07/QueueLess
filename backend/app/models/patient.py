
from sqlalchemy import Column, Integer, String
from sqlalchemy.orm import relationship

from backend.app.database import Base


class Patient(Base):

    __tablename__ = "patients"

    id = Column(Integer, primary_key=True, index=True)
    patient_name = Column(String(80), nullable=False)
    phone_number = Column(String(10), nullable=False)

    tokens = relationship(
        "Token",
        back_populates="patient"
    )

    user = relationship(
        "User",
        back_populates="patient",
        uselist=False
    )
