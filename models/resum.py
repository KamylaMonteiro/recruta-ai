from pydantic import BaseModel
from typing import Optional


class Resum(BaseModel):
    id: str
    job_id: str
    content: str
    opnion: Optional[str] = "Opinião não gerada"
    file: str