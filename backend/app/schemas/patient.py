
from pydantic import BaseModel, Field, ConfigDict, field_validator


class PatientCreate(BaseModel):

    model_config = ConfigDict(
        str_strip_whitespace=True
    )

    patient_name: str = Field(
        min_length=2,
        max_length=80
    )

    phone_number: str = Field(
        min_length=10,
        max_length=10,
        pattern=r"^[6-9]\d{9}$"
    )

    @field_validator("patient_name")
    @classmethod
    def validate_patient_name(cls, value):

        if not value:
            raise ValueError("Patient name cannot be empty")

        if not any(char.isalpha() for char in value):
            raise ValueError("Patient name must contain letters")

        if not all(
            char.isalpha() or char.isspace() or char in ".-'"
            for char in value
        ):
            raise ValueError("Patient name contains invalid characters")

        return value


class PatientResponse(BaseModel):

    model_config = ConfigDict(
        from_attributes=True
    )

    id: int
    patient_name: str
    phone_number: str


class PatientListResponse(BaseModel):

    total_patients: int
    patients: list[PatientResponse]
