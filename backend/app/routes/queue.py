
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from backend.app.database import get_db
from backend.app.dependencies import require_roles
from backend.app.models.queue_control import QueueControl
from backend.app.models.user import User
from backend.app.services.connection_manager import manager


router = APIRouter(
    prefix="/queue",
    tags=["Queue Control"]
)


# ---------------- HELPER FUNCTION ----------------

def get_queue_control(db: Session):

    control = db.query(QueueControl).filter(
        QueueControl.id == 1
    ).with_for_update().first()

    if not control:
        raise HTTPException(
            status_code=404,
            detail="Queue control record not found"
        )

    return control


# ---------------- 1. GET - QUEUE STATUS ----------------

@router.get("/status")
def get_queue_status(
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles("RECEPTIONIST", "DOCTOR")
    )
):

    try:
        control = db.query(QueueControl).filter(
            QueueControl.id == 1
        ).first()

        if not control:
            raise HTTPException(
                status_code=404,
                detail="Queue control record not found"
            )

        return {
            "is_paused": control.is_paused,
            "status": (
                "PAUSED" if control.is_paused else "RUNNING"
            )
        }

    except HTTPException:
        raise

    except SQLAlchemyError:
        raise HTTPException(
            status_code=500,
            detail="Unable to fetch queue status."
        )


# ---------------- 2. POST - PAUSE QUEUE ----------------

@router.post("/pause")
async def pause_queue(
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles("DOCTOR")
    )
):

    try:
        control = get_queue_control(db)

        control.is_paused = True
        control.updated_at = datetime.now()

        db.commit()
        db.refresh(control)

        response_data = {
            "message": "Queue paused successfully",
            "status": "PAUSED"
        }

    except HTTPException:
        db.rollback()
        raise

    except SQLAlchemyError:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Unable to pause queue. Please try again."
        )

    await manager.broadcast({
        "event": "QUEUE_PAUSED",
        "status": "PAUSED"
    })

    return response_data


# ---------------- 3. POST - RESUME QUEUE ----------------

@router.post("/resume")
async def resume_queue(
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles("DOCTOR")
    )
):

    try:
        control = get_queue_control(db)

        control.is_paused = False
        control.updated_at = datetime.now()

        db.commit()
        db.refresh(control)

        response_data = {
            "message": "Queue resumed successfully",
            "status": "RUNNING"
        }

    except HTTPException:
        db.rollback()
        raise

    except SQLAlchemyError:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Unable to resume queue. Please try again."
        )

    await manager.broadcast({
        "event": "QUEUE_RESUMED",
        "status": "RUNNING"
    })

    return response_data
