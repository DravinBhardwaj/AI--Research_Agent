from llm.gemini_client import GeminiClient
from prompts.buildability_prompt import buildability_prompt
from schemas.app_schema import AppResearch
from services.logger import logger


class BuildabilityAgent:
    """
    Dedicated agent that evaluates whether an integration can be built.

    Sits between the MCP Checker and Save nodes in the workflow.
    Re-assesses the buildability and blocker fields using a focused prompt
    rather than relying solely on the initial extraction.
    """

    def __init__(self, llm: GeminiClient):
        self.llm = llm

    def assess(self, research: AppResearch) -> AppResearch:
        """
        Evaluate buildability of the researched API/product.

        Returns an updated AppResearch with refined
        buildability and blocker fields.
        """

        logger.info("Assessing buildability for %s...", research.app_name)

        prompt = buildability_prompt(research.model_dump_json(indent=2))

        try:
            assessed = self.llm.invoke_with_retry(
                prompt=prompt,
                schema=AppResearch,
            )

            # Preserve all fields from original research,
            # only update buildability-related fields
            updated = research.model_copy(
                update={
                    "buildability": assessed.buildability,
                    "blocker": assessed.blocker,
                }
            )

            logger.info(
                "Buildability for %s: %s (blocker: %s)",
                research.app_name,
                updated.buildability.value,
                updated.blocker or "None",
            )

            return updated

        except Exception as e:
            logger.error(
                "Buildability assessment failed for %s: %s",
                research.app_name,
                e,
            )
            # Return original research unchanged if assessment fails
            return research
