
from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, text
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError, IntegrityError

from backend.app.database import get_db
from backend.app.dependencies import get_current_user, require_roles
from backend.app.models.patient import Patient
from backend.app.models.user import User
from backend.app.models.token import Token
from backend.app.models.queue_control import QueueControl
from backend.app.services.connection_manager import manager


router = APIRouter(
    prefix="/tokens",
    tags=["Tokens"]
)


# ---------------- HELPER FUNCTIONS ----------------

def get_average_duration(db: Session):

    average_duration = db.query(
        func.avg(
            func.timestampdiff(
                text("SECOND"),
                Token.started_at,
                Token.completed_at
            )
        )
    ).filter(
        Token.status == "COMPLETED",
        Token.started_at.isnot(None),
        Token.completed_at.isnot(None)
    ).scalar()

    if average_duration is None:
        return 10.0

    return float(average_duration) / 60


def get_queue_control(db: Session):

    control = db.query(QueueControl).filter(
        QueueControl.id == 1
    ).with_for_update().first()

    if not control:
        raise HTTPException(
            status_code=500,
            detail="Queue control record not found"
        )

    return control


def verify_token_access(current_user: User, token: Token):

    if current_user.role == "PATIENT":

        if current_user.patient_id != token.patient_id:
            raise HTTPException(
                status_code=404,
                detail="Token not found for this account"
            )

    elif current_user.role not in {"DOCTOR", "RECEPTIONIST"}:

        raise HTTPException(
            status_code=403,
            detail="You do not have permission to access this token"
        )


# ---------------- 1. CALL NEXT PATIENT ----------------

@router.post("/call-next")
async def call_next_patient(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("DOCTOR"))
):

    try:

        control = get_queue_control(db)

        if control.is_paused:
            raise HTTPException(
                status_code=403,
                detail="Queue is currently paused. Cannot call next patient."
            )

        today = date.today()

        next_token = db.query(Token).filter(
            Token.token_date == today,
            Token.status == "WAITING"
        ).order_by(
            Token.token_number.asc()
        ).with_for_update().first()

        if not next_token:
            raise HTTPException(
                status_code=404,
                detail="No waiting patients in queue"
            )

        patient = db.query(Patient).filter(
            Patient.id == next_token.patient_id
        ).first()

        if not patient:
            raise HTTPException(
                status_code=500,
                detail="Patient record not found for this token"
            )

        next_token.status = "IN_PROGRESS"
        next_token.started_at = datetime.now()

        db.commit()
        db.refresh(next_token)

        response_data = {
            "message": "Patient called successfully",
            "token_id": next_token.id,
            "token_number": next_token.token_number,
            "patient_name": patient.patient_name,
            "status": next_token.status,
            "started_at": str(next_token.started_at)
        }

    except HTTPException:
        db.rollback()
        raise

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to call next patient. Please try again."
        )

    await manager.broadcast({
        "event": "PATIENT_CALLED",
        "token_id": response_data["token_id"],
        "token_number": response_data["token_number"],
        "status": response_data["status"]
    })

    return response_data


# ---------------- 2. GENERATE TOKEN ----------------

@router.post(
    "/{patient_id}",
    status_code=status.HTTP_201_CREATED
)
async def generate_token(
    patient_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("RECEPTIONIST"))
):

    try:

        control = get_queue_control(db)

        patient = db.query(Patient).filter(
            Patient.id == patient_id
        ).first()

        if not patient:
            raise HTTPException(
                status_code=404,
                detail="Patient not found"
            )

        today = date.today()

        latest_token = db.query(Token).filter(
            Token.token_date == today
        ).order_by(
            Token.token_number.desc()
        ).with_for_update().first()

        next_token_number = (
            latest_token.token_number + 1
            if latest_token else 1
        )

        new_token = Token(
            patient_id=patient_id,
            token_number=next_token_number,
            token_date=today,
            status="WAITING"
        )

        db.add(new_token)
        db.commit()
        db.refresh(new_token)

        response_data = {
            "message": "Token generated successfully",
            "token_id": new_token.id,
            "patient_name": patient.patient_name,
            "token_number": new_token.token_number,
            "status": new_token.status,
            "date": str(new_token.token_date)
        }

    except HTTPException:
        db.rollback()
        raise

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Token conflict. Please retry."
        )

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to generate token. Please try again."
        )

    await manager.broadcast({
        "event": "TOKEN_GENERATED",
        "token_id": response_data["token_id"],
        "token_number": response_data["token_number"],
        "status": response_data["status"]
    })

    return response_data


# ---------------- 3. TODAY'S WAITING QUEUE ----------------

@router.get("/today")
def get_todays_queue(
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles("RECEPTIONIST", "DOCTOR")
    )
):

    today = date.today()

    try:

        queue = (
            db.query(Token, Patient)
            .join(Patient, Token.patient_id == Patient.id)
            .filter(
                Token.token_date == today,
                Token.status == "WAITING"
            )
            .order_by(Token.token_number.asc())
            .all()
        )

        return {
            "date": str(today),
            "total_waiting": len(queue),
            "queue": [
                {
                    "token_id": token.id,
                    "token_number": token.token_number,
                    "patient_id": patient.id,
                    "patient_name": patient.patient_name,
                    "status": token.status,
                    "created_at": str(token.created_at)
                }
                for token, patient in queue
            ]
        }

    except SQLAlchemyError:
        raise HTTPException(
            status_code=500,
            detail="Unable to fetch today's queue."
        )


# ---------------- 4. COMPLETE CONSULTATION ----------------

@router.post("/{token_id}/complete")
async def complete_consultation(
    token_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("DOCTOR"))
):

    try:

        token = db.query(Token).filter(
            Token.id == token_id
        ).with_for_update().first()

        if not token:
            raise HTTPException(
                status_code=404,
                detail="Token not found"
            )

        if token.status != "IN_PROGRESS":
            raise HTTPException(
                status_code=400,
                detail="Only an in-progress token can be completed"
            )

        if not token.started_at:
            raise HTTPException(
                status_code=409,
                detail="Token start time is missing"
            )

        token.status = "COMPLETED"
        token.completed_at = datetime.now()

        duration = max(
            0.0,
            (token.completed_at - token.started_at).total_seconds() / 60
        )

        db.commit()
        db.refresh(token)

        response_data = {
            "message": "Consultation completed successfully",
            "token_id": token.id,
            "token_number": token.token_number,
            "status": token.status,
            "started_at": str(token.started_at),
            "completed_at": str(token.completed_at),
            "consultation_duration_minutes": round(duration, 2)
        }

    except HTTPException:
        db.rollback()
        raise

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to complete consultation."
        )

    await manager.broadcast({
        "event": "CONSULTATION_COMPLETED",
        "token_id": response_data["token_id"],
        "token_number": response_data["token_number"],
        "status": response_data["status"]
    })

    return response_data


# ---------------- 5. CANCEL TOKEN ----------------

@router.post("/{token_id}/cancel")
async def cancel_token(
    token_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("RECEPTIONIST"))
):

    try:

        token = db.query(Token).filter(
            Token.id == token_id
        ).with_for_update().first()

        if not token:
            raise HTTPException(
                status_code=404,
                detail="Token not found"
            )

        if token.status != "WAITING":
            raise HTTPException(
                status_code=400,
                detail="Only waiting tokens can be cancelled"
            )

        token.status = "CANCELLED"

        db.commit()
        db.refresh(token)

        response_data = {
            "message": "Token cancelled successfully",
            "token_id": token.id,
            "token_number": token.token_number,
            "status": token.status
        }

    except HTTPException:
        db.rollback()
        raise

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to cancel token."
        )

    await manager.broadcast({
        "event": "TOKEN_CANCELLED",
        "token_id": response_data["token_id"],
        "token_number": response_data["token_number"],
        "status": response_data["status"]
    })

    return response_data


# ---------------- 6. CONSULTATION HISTORY ----------------

@router.get("/history")
def get_consultation_history(
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles("RECEPTIONIST", "DOCTOR")
    )
):

    try:

        history = (
            db.query(Token, Patient)
            .join(Patient, Token.patient_id == Patient.id)
            .filter(Token.status == "COMPLETED")
            .order_by(Token.completed_at.desc())
            .all()
        )

        result = []

        for token, patient in history:

            duration = None

            if token.started_at and token.completed_at:
                duration = round(
                    (
                        token.completed_at - token.started_at
                    ).total_seconds() / 60,
                    2
                )

            result.append({
                "token_id": token.id,
                "token_number": token.token_number,
                "patient_id": patient.id,
                "started_at": (
                    str(token.started_at)
                    if token.started_at else None
                ),
                "completed_at": (
                    str(token.completed_at)
                    if token.completed_at else None
                ),
                "duration_minutes": duration
            })

        return {
            "total_completed": len(result),
            "history": result
        }

    except SQLAlchemyError:
        raise HTTPException(
            status_code=500,
            detail="Unable to fetch consultation history."
        )


# ---------------- 7. AVERAGE CONSULTATION DURATION ----------------

@router.get("/average-duration")
def get_average_duration_endpoint(
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles("RECEPTIONIST", "DOCTOR")
    )
):

    try:

        average_minutes = get_average_duration(db)

        return {
            "average_duration_minutes": round(
                average_minutes, 2
            )
        }

    except SQLAlchemyError:
        raise HTTPException(
            status_code=500,
            detail="Unable to calculate average consultation duration."
        )


# ---------------- 8. ESTIMATE WAIT TIME ----------------

@router.get("/{token_id}/wait-time")
def estimate_wait_time(
    token_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    today = date.today()

    try:

        current_token = db.query(Token).filter(
            Token.id == token_id,
            Token.token_date == today
        ).first()

        if not current_token:
            raise HTTPException(
                status_code=404,
                detail="Token not found for today"
            )

        verify_token_access(current_user, current_token)

        if current_token.status != "WAITING":
            raise HTTPException(
                status_code=400,
                detail="Wait time is available only for waiting tokens"
            )

        patients_ahead = db.query(Token).filter(
            Token.token_date == today,
            Token.status == "WAITING",
            Token.token_number < current_token.token_number
        ).count()

        serving_token = db.query(Token).filter(
            Token.token_date == today,
            Token.status == "IN_PROGRESS"
        ).order_by(
            Token.token_number.asc()
        ).first()

        average_minutes = get_average_duration(db)

        estimated_minutes = (
            patients_ahead + (1 if serving_token else 0)
        ) * average_minutes

        return {
            "token_id": current_token.id,
            "token_number": current_token.token_number,
            "patients_ahead": patients_ahead,
            "currently_serving": (
                serving_token.token_number
                if serving_token else None
            ),
            "average_consultation_minutes": round(
                average_minutes, 2
            ),
            "estimated_wait_minutes": round(
                estimated_minutes, 2
            )
        }

    except HTTPException:
        raise

    except SQLAlchemyError:
        raise HTTPException(
            status_code=500,
            detail="Unable to estimate waiting time."
        )


# ---------------- 9. PATIENT QUEUE STATUS ----------------

@router.get("/{token_id}/status")
def get_patient_queue_status(
    token_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    today = date.today()

    try:

        current_token = db.query(Token).filter(
            Token.id == token_id,
            Token.token_date == today
        ).first()

        if not current_token:
            raise HTTPException(
                status_code=404,
                detail="Token not found for today"
            )

        verify_token_access(current_user, current_token)

        control = db.query(QueueControl).filter(
            QueueControl.id == 1
        ).first()

        queue_status = (
            "PAUSED" if control and control.is_paused
            else "RUNNING"
        )

        serving_token = db.query(Token).filter(
            Token.token_date == today,
            Token.status == "IN_PROGRESS"
        ).order_by(
            Token.token_number.asc()
        ).first()

        patients_ahead = 0

        if current_token.status == "WAITING":
            patients_ahead = db.query(Token).filter(
                Token.token_date == today,
                Token.status == "WAITING",
                Token.token_number < current_token.token_number
            ).count()

        average_minutes = get_average_duration(db)

        estimated_wait = 0

        if current_token.status == "WAITING":
            estimated_wait = (
                patients_ahead + (1 if serving_token else 0)
            ) * average_minutes

        return {
            "token_id": current_token.id,
            "token_number": current_token.token_number,
            "token_status": current_token.status,
            "current_serving_token": (
                serving_token.token_number
                if serving_token else None
            ),
            "patients_ahead": patients_ahead,
            "average_consultation_minutes": round(
                average_minutes, 2
            ),
            "estimated_wait_minutes": round(
                estimated_wait, 2
            ),
            "queue_status": queue_status
        }

    except HTTPException:
        raise

    except SQLAlchemyError:
        raise HTTPException(
            status_code=500,
            detail="Unable to fetch patient queue status."
        )
