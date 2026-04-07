from pydantic import BaseModel, Field


class SimulatedInboundRequest(BaseModel):
    body: str = Field(min_length=1, max_length=500)
    phone_number: str | None = None
