import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, EmailStr, Field, field_validator


class BusinessSignup(BaseModel):
    business_name: str = Field(min_length=2, max_length=120)
    slug: str = Field(min_length=3, max_length=60)
    timezone: str = "Asia/Kolkata"
    owner_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)

    @field_validator("slug")
    @classmethod
    def slug_format(cls, v: str) -> str:
        v = v.lower()
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", v):
            raise ValueError("Use lowercase letters, numbers and single hyphens")
        return v

    @field_validator("timezone")
    @classmethod
    def valid_timezone(cls, v: str) -> str:
        try:
            ZoneInfo(v)
        except (ZoneInfoNotFoundError, ValueError):
            raise ValueError("Unknown timezone")
        return v


class CustomerSignup(BaseModel):
    business_slug: str
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    business_slug: str


class UserOut(BaseModel):
    id: int
    email: str
    full_name: str
    role: str
    business_id: int
    business_slug: str
    business_name: str
    timezone: str
