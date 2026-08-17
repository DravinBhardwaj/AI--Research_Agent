from browser_use import Agent

from browser.llm_adapter import BrowserUseLLMAdapter
from llm.gemini_client import GeminiClient
from prompts.browser_prompt import browser_prompt
from services.logger import logger


class ResearchBrowser:

    def __init__(self, hf: GeminiClient):
        self.hf = hf
        self.llm = BrowserUseLLMAdapter(
            llm=hf.chat_model,
            provider="huggingface",
            model=hf.model_name,
        )

    async def research(
        self,
        company: str,
        website: str,
    ) -> str:
        prompt = browser_prompt(company, website)
        logger.info(f"Researching {company}")

        try:
            agent = Agent(
                task=prompt,
                llm=self.llm,
            )

            result = await agent.run()
            logger.info(f"{company} research completed.")
            return str(result)

        except Exception as e:
            logger.error(f"Browser research failed for {company}: {e}")
            raise