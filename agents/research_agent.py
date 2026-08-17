from llm.gemini_client import GeminiClient
from prompts.research_prompt import research_prompt
from schemas.app_schema import AppResearch
from services.logger import logger


class ResearchAgent:
    def __init__(self, llm: GeminiClient):
        self.llm = llm

    def extract(
        self,
        markdown: str,
        company_name: str = "",
        company_website: str = "",
    ) -> AppResearch:
        """
        Convert Browser Use markdown
        into a structured AppResearch object.

        company_name and company_website are pre-filled from the CSV
        to help LLMs fill required fields correctly.
        """

        logger.info("Extracting structured information...")

        prompt = research_prompt(markdown, company_name, company_website)

        result = self.llm.invoke_with_retry(
            prompt=prompt,
            schema=AppResearch,
        )

        # Post-process: fill in known fields if LLM left them blank
        if not result.app_name and company_name:
            result = result.model_copy(update={"app_name": company_name})
        if not result.website and company_website:
            result = result.model_copy(update={"website": company_website})

        logger.info("Extraction completed for %s.", result.app_name or company_name)

        return result