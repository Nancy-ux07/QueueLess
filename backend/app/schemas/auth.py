
from pydantic import BaseModel, Field, ConfigDict
from typing import Literal


class UserCreate(BaseModel):

    model_config = ConfigDict(
        str_strip_whitespace=True
    )

    username: str = Field(
        min_length=3,
        max_length=80
    )

    password: str = Field(
        min_length=8,
        max_length=128
    )

    role: Literal[
        "PATIENT",
        "RECEPTIONIST",
        "DOCTOR"
    ]


class LoginRequest(BaseModel):

    username: str = Field(
        min_length=3,
        max_length=80
    )

    password: str = Field(
        min_length=8,
        max_length=128
    )


class TokenResponse(BaseModel):

    access_token: str
    token_type: str = "bearer"


class UserResponse(BaseModel):

    model_config = ConfigDict(
        from_attributes=True
    )

    id: int
    username: str
    role: str
    is_active: bool
