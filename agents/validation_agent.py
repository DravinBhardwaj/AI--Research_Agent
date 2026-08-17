from llm.gemini_client import GeminiClient
from prompts.validation_prompt import validation_prompt
from schemas.app_schema import AppResearch
from services.logger import logger


class ValidationAgent:
    def __init__(self, llm: GeminiClient):
        self.llm = llm

    def validate(
        self,
        markdown: str,
        research: AppResearch,
    ) -> AppResearch:
        """
        Validate extracted research using the
        original Browser Use markdown.
        """

        logger.info("Validating extracted information...")

        prompt = validation_prompt(
            markdown=markdown,
            extracted_json=research.model_dump_json(indent=2),
        )

        validated = self.llm.invoke_with_retry(
            prompt=prompt,
            schema=AppResearch,
        )

        logger.info("Validation completed.")

        return validated