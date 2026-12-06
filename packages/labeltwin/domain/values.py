"""One representation for label element values, shared by rules (required side) and label states
(actual side), so closure can compare them directly (system_design.md §3.3).

Resolved shapes:
  fact   -> the fact value itself (str/int/bool), or None when UNKNOWN/CONFLICT
  phrase -> {"phrase_key": K, "language": "de"}
  symbol -> {"symbol_key": K}
  text   -> {"text": "..."}  (free text found on an old label, e.g. a marketing line)
"""

from collections.abc import Mapping
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from labeltwin.domain.keys import FACT_KEY_PATTERN, UPPER_KEY


class ValueRef(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    fact: Annotated[str, Field(pattern=FACT_KEY_PATTERN)] | None = None
    phrase: Annotated[str, Field(pattern=UPPER_KEY)] | None = None
    symbol: Annotated[str, Field(pattern=UPPER_KEY)] | None = None
    text: Annotated[str, Field(min_length=1, max_length=200)] | None = None

    @model_validator(mode="after")
    def _exactly_one(self) -> "ValueRef":
        if sum(v is not None for v in (self.fact, self.phrase, self.symbol, self.text)) != 1:
            raise ValueError("a value needs exactly one of fact / phrase / symbol / text")
        return self

    def resolve(self, facts: Mapping[str, Any], language: str) -> Any:
        if self.fact is not None:
            return facts.get(self.fact)
        if self.phrase is not None:
            return {"phrase_key": self.phrase, "language": language}
        if self.symbol is not None:
            return {"symbol_key": self.symbol}
        return {"text": self.text}
