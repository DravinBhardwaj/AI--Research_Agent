import json
from typing import Type, Union

from langchain_core.messages import AIMessage, BaseMessage
from langchain_huggingface import ChatHuggingFace, HuggingFaceEndpoint
from pydantic import BaseModel, ValidationError

from config.settings import settings
from services.logger import logger


class HFClient:
    """
    Wrapper around HuggingFace Chat Model.

    Features:
    - Normal invocation
    - Structured output
    - Automatic retry
    - Health check
    """

    def __init__(self):
        self.model_name = settings.HF_MODEL

        self.endpoint = HuggingFaceEndpoint(
            repo_id=self.model_name,
            task="text-generation",
            temperature=0.3,
            max_new_tokens=2048,
            huggingfacehub_api_token=settings.HF_TOKEN,
        )

        self.model = ChatHuggingFace(llm=self.endpoint)
        self._structured_cache: dict[type[BaseModel], object] = {}

        logger.info(f"Loaded HuggingFace Model: {self.model_name}")

    # --------------------------------------------------------
    # Normal Invoke
    # --------------------------------------------------------

    def invoke(
        self,
        prompt: Union[str, list[BaseMessage]],
    ) -> AIMessage:
        """
        Invoke the model normally.

        Returns:
            AIMessage
        """

        return self.model.invoke(prompt)

    # --------------------------------------------------------
    # Structured Output
    # --------------------------------------------------------

    def invoke_structured(
        self,
        prompt: Union[str, list[BaseMessage]],
        schema: Type[BaseModel],
    ) -> BaseModel:
        """
        Invoke model and return validated Pydantic object.
        """

        if schema in self._structured_cache:
            structured_llm = self._structured_cache[schema]
            return structured_llm.invoke(prompt)

        try:
            self._structured_cache[schema] = self.model.with_structured_output(schema)
            structured_llm = self._structured_cache[schema]
            return structured_llm.invoke(prompt)
        except NotImplementedError:
            logger.warning(
                "Structured output not supported by this model. Falling back to JSON parsing mode."
            )
            return self._invoke_structured_fallback(prompt, schema)

    def _invoke_structured_fallback(
        self,
        prompt: Union[str, list[BaseMessage]],
        schema: Type[BaseModel],
    ) -> BaseModel:
        schema_json = json.dumps(schema.model_json_schema(), ensure_ascii=False)
        instruction = (
            "\n\nReturn ONLY valid JSON that matches this JSON schema exactly. "
            "Do not include markdown fences or explanation.\n"
            f"SCHEMA:\n{schema_json}"
        )

        if isinstance(prompt, str):
            full_prompt = prompt + instruction
        else:
            full_prompt = prompt

        response = self.invoke(full_prompt)
        content = response.content if hasattr(response, "content") else str(response)
        validation_errors: list[Exception] = []

        for json_text in self._extract_json_object_candidates(content):
            try:
                payload = json.loads(json_text)
                return schema.model_validate(payload)
            except Exception as exc:
                validation_errors.append(exc)

        if validation_errors:
            raise validation_errors[-1]

        raise ValueError("No valid JSON object candidate found in model response.")

    @staticmethod
    def _extract_first_json_object(text: str) -> str:
        candidates = HFClient._extract_json_object_candidates(text)
        if not candidates:
            raise ValueError("No JSON object found in model response.")
        return candidates[0]

    @staticmethod
    def _extract_json_object_candidates(text: str) -> list[str]:
        candidates: list[str] = []
        start = -1
        depth = 0
        in_string = False
        escaped = False

        for idx, ch in enumerate(text):
            if in_string:
                if escaped:
                    escaped = False
                elif ch == "\\":
                    escaped = True
                elif ch == '"':
                    in_string = False
                continue

            if ch == '"':
                in_string = True
                continue

            if ch == "{":
                if depth == 0:
                    start = idx
                depth += 1
            elif ch == "}":
                if depth > 0:
                    depth -= 1
                    if depth == 0 and start != -1:
                        candidates.append(text[start : idx + 1])
                        start = -1

        return candidates

    # --------------------------------------------------------
    # Retry Wrapper
    # --------------------------------------------------------

    def invoke_with_retry(
        self,
        prompt: Union[str, list[BaseMessage]],
        schema: Type[BaseModel],
        max_retries: int | None = None,
    ) -> BaseModel:

        retries = max_retries or settings.MAX_RETRIES

        last_exception = None

        for attempt in range(1, retries + 1):

            try:

                logger.info(f"LLM Attempt {attempt}/{retries}")

                response = self.invoke_structured(
                    prompt,
                    schema,
                )

                logger.info("Structured response validated successfully.")

                return response

            except ValidationError as e:

                logger.warning(
                    f"Validation failed on attempt {attempt}: {e}"
                )

                last_exception = e

            except Exception as e:

                logger.error(
                    f"LLM Error on attempt {attempt}: {e}"
                )

                last_exception = e

        logger.error("Maximum retry limit exceeded.")

        raise last_exception

    # --------------------------------------------------------
    # Health Check
    # --------------------------------------------------------

    def health_check(self) -> bool:
        """
        Checks whether the model is reachable.
        """

        try:

            response = self.invoke(
                "Reply with only the word OK."
            )

            logger.info("LLM Health Check Passed.")

            return True

        except Exception as e:

            logger.error(f"Health Check Failed: {e}")

            return False

    @property
    def chat_model(self):
        return self.model