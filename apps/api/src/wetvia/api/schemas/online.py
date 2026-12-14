"""Per-request consent for online research. No free text in registration queries."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, field_validator, model_validator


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


class VoorstellenRequest(OnlineRequest):
    vanaf: date
    alleen_initiatief: StrictBool = False
    offset: int = Field(default=0, ge=0, le=10000, strict=True)
    aantal: int = Field(default=25, ge=1, le=50, strict=True)

    @model_validator(mode="after")
    def valid_window(self) -> "VoorstellenRequest":
        if (
            not date(1900, 1, 1) <= self.vanaf <= self.peildatum < date.max
            or (self.peildatum - self.vanaf).days > 365
        ):
            raise ValueError("Kies een geldige periode van maximaal 366 dagen.")
        return self
