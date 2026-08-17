from browser_use import Agent

from prompts.browser_prompt import browser_prompt
from services.logger import logger


class ResearchBrowser:

    def __init__(self, llm):

        self.llm = llm

    async def research(
        self,
        company: str,
        website: str,
    ) -> str:

        prompt = browser_prompt(
            company,
            website,
        )

        logger.info(f"Researching {company}")

        agent = Agent(
            task=prompt,
            llm=self.llm,
        )

        result = await agent.run()

        logger.info(f"{company} research completed.")

        return str(result)