"""Inputs and responses for online research and model discovery."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, field_validator

from wetvia.answer import Task
from wetvia.api.schemas.chat import ChatMode


class ModelList(BaseModel):
    configured: str
    models: list[str]


class OnlineRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    internet: Literal[True]
    peildatum: date

    @field_validator("internet", mode="before")
    @classmethod
    def require_explicit_consent(cls, value: object) -> Literal[True]:
        # Literal[True] alone also accepts 1 and 1.0.
        if value is not True:
            raise ValueError("Expliciete toestemming voor online onderzoek is vereist.")
        return True


class SearchPapers(OnlineRequest):
    zoekterm: str = Field(min_length=2, max_length=80, pattern=r"^[\w -]+$")
    alleen_voorstellen: bool = True


class DossierRequest(OnlineRequest):
    identifier: str = Field(pattern=r"^kst-[0-9]{5}-[1-9][0-9]{0,3}$")


class AnalysePaper(DossierRequest):
    vraag: str = Field(min_length=1, max_length=2000)
    taak: Task
    mode: ChatMode
    cloud_toestemming: StrictBool = False


class PaperLink(BaseModel):
    identifier: str
    titel: str
    soort: str
    datum: date
    url: str
