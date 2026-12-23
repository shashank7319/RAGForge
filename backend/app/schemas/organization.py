"""
Organization and Membership Schemas
"""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.enums import Role


class OrganizationBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)


class OrganizationCreate(OrganizationBase):
    slug: str | None = Field(None, min_length=2, max_length=100)


class OrganizationUpdate(BaseModel):
    name: str | None = Field(None, min_length=2, max_length=100)


class OrganizationResponse(OrganizationBase):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    slug: str
    role: Role | None = None
    created_at: datetime


class MemberAddRequest(BaseModel):
    email: EmailStr
    role: Role = Role.MEMBER


class MemberUpdateRequest(BaseModel):
    role: Role


class MemberResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    organization_id: uuid.UUID
    email: str
    full_name: str | None = None
    role: Role
    created_at: datetime
