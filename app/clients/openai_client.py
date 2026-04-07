import json
from typing import TypeVar

from openai import OpenAI
from pydantic import BaseModel

from app.core.config import get_settings


ModelT = TypeVar("ModelT", bound=BaseModel)


class OpenAIClient:
    def __init__(self) -> None:
        self.settings = get_settings()
        self._client = OpenAI(api_key=self.settings.openai_api_key) if self.settings.openai_api_key else None

    def generate_structured(self, prompt: str, schema: type[ModelT]) -> ModelT | None:
        if not self._client:
            return None
        response = self._client.responses.create(
            model=self.settings.openai_model,
            input=prompt,
            text={
                "format": {
                    "type": "json_schema",
                    "name": schema.__name__,
                    "schema": schema.model_json_schema(),
                    "strict": True,
                }
            },
        )
        text = response.output_text
        return schema.model_validate(json.loads(text))
