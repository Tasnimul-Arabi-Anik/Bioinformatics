"""Legacy router dependency. Only unit tests mount the prototype routers."""
from dataclasses import dataclass
from fastapi import HTTPException


@dataclass(frozen=True)
class CurrentUser:
    id: str
    display_name: str


def get_current_user() -> CurrentUser:
    raise HTTPException(status_code=401, detail="Prototype routes disabled")
