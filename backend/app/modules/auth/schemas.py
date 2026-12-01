import uuid
from datetime import datetime
from typing import Annotated

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
)

Email = Annotated[EmailStr, AfterValidator(str.lower)]
FullName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
NewPassword = Annotated[str, Field(min_length=10, max_length=128)]


class RegisterIn(BaseModel):
    full_name: FullName
    email: Email
    password: NewPassword


class LoginIn(BaseModel):
    email: Email
    password: Annotated[str, Field(min_length=1, max_length=128)]


class GoogleLoginIn(BaseModel):
    # The ID token Google Identity Services hands the browser.
    credential: Annotated[str, Field(min_length=1, max_length=4096)]


class ProfileUpdateIn(BaseModel):
    full_name: FullName | None = None
    email: Email | None = None


class ChangePasswordIn(BaseModel):
    current_password: Annotated[str, Field(min_length=1, max_length=128)]
    new_password: NewPassword


class DeleteAccountIn(BaseModel):
    confirm_email: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=254)
    ]
    # Re-authentication: the account password, or for accounts that sign in with Google
    # (and so have no usable password) a fresh Google ID token for the same email.
    password: Annotated[str, Field(min_length=1, max_length=128)] | None = None
    google_credential: Annotated[str, Field(min_length=1, max_length=4096)] | None = None


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    full_name: str
    email: str
    created_at: datetime
