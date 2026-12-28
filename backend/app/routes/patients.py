
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy import func
from sqlalchemy.exc import SQLAlchemyError

from backend.app.dependencies import require_roles
from backend.app.models.user import User

from ..schemas.patient import (
    PatientCreate,
    PatientResponse,
    PatientListResponse
)
from ..models.patient import Patient
from ..database import get_db


router = APIRouter(
    prefix="/patients",
    tags=["Patients"]
)


# 1. POST - Register Patient
@router.post(
    "/",
    response_model=PatientResponse,
    status_code=status.HTTP_201_CREATED
)
def register_patient(
    patient: PatientCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles("RECEPTIONIST")
    )
):

    new_patient = Patient(
        patient_name=patient.patient_name,
        phone_number=patient.phone_number
    )

    try:
        db.add(new_patient)
        db.commit()
        db.refresh(new_patient)

        return new_patient

    except SQLAlchemyError:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to register patient. Please try again."
        )


# 2. GET - Fetch Patients with Pagination
@router.get(
    "/",
    response_model=PatientListResponse
)
def get_all_patients(
    db: Session = Depends(get_db),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(
        require_roles("RECEPTIONIST", "DOCTOR")
    )
):

    try:
        total_patients = db.query(
            func.count(Patient.id)
        ).scalar()

        patients = (
            db.query(Patient)
            .order_by(Patient.id.asc())
            .offset(skip)
            .limit(limit)
            .all()
        )

        return {
            "total_patients": total_patients,
            "patients": patients
        }

    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to fetch patients. Please try again."
        )
