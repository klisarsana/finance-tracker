from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator

TrxType = Literal["income", "expense"]


class Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class UserOut(Out):
    id: int
    email: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class CategoryIn(BaseModel):
    name: str = Field(min_length=1, max_length=50)
    type: TrxType


class CategoryUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=50)


class CategoryOut(Out):
    id: int
    name: str
    type: TrxType


class DocumentIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    text: str = Field(min_length=20, max_length=200_000)


class DocumentOut(Out):
    id: str
    title: str
    status: str


class QueryIn(BaseModel):
    question: str = Field(min_length=3, max_length=1000)


class QueryOut(BaseModel):
    answer: str
    sources: list[str]


class TransactionIn(BaseModel):
    category_id: int
    amount: int = Field(gt=0, le=10**15)
    transaction_date: date
    note: str | None = Field(default=None, max_length=255)


class TransactionUpdate(BaseModel):
    category_id: int
    amount: int | None = Field(default=None, gt=0, le=10**15)
    transaction_date: date | None = None
    note: str | None = Field(default=None, max_length=255)

    @model_validator(mode="after")
    def reject_null(self):
        for name in ("category_id", "amount", "transaction_date"):
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError(f"{name} tidak boleh null")
        return self


class TransactionOut(Out):
    id: int
    category_id: int
    type: TrxType
    amount: int
    transaction_date: date
    note: str | None

class AskIn(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    
class AskOut(BaseModel):
    answer: str
    used: list[dict]