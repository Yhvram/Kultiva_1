from pydantic import BaseModel, ConfigDict, EmailStr, Field


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=160, pattern=r"\S.*\S")
    password: str = Field(min_length=12, max_length=128)
    contact_phone: str | None = Field(None, pattern=r"^\+[1-9][0-9]{7,14}$")
    role: str = Field(default="farmer", pattern="^farmer$")


class UserResponse(BaseModel):
    id: int
    email: EmailStr | None
    phone: str | None = None
    full_name: str
    role: str
    is_active: bool
    model_config = ConfigDict(from_attributes=True)


class FarmCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(min_length=2, max_length=160)
    location: str = Field(default="", max_length=255)


class FarmResponse(BaseModel):
    parcel: dict | None = None
    monitor_id: int | None = None
    crop: str | None = None
    id: int
    name: str
    location: str
    model_config = ConfigDict(from_attributes=True)


class MembershipCreate(BaseModel):
    user_id: int
    farm_id: int
