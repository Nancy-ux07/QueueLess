
from sqlalchemy import Column, Integer, Boolean, DateTime
from datetime import datetime

from backend.app.database import Base


class QueueControl(Base):

    __tablename__ = "queue_control"

    id = Column(Integer, primary_key=True, default=1)

    is_paused = Column(
        Boolean,
        default=False,
        nullable=False
    )

    updated_at = Column(
        DateTime,
        default=datetime.now,
        onupdate=datetime.now
    )
