"""Inputs and responses for online research and model discovery."""

from datetime import date

from pydantic import BaseModel, Field, StrictBool

from wetvia.answer import Task
from wetvia.api.schemas.chat import ChatMode
from wetvia.api.schemas.online import OnlineRequest


class ModelList(BaseModel):
    configured: str
    models: list[str]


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
