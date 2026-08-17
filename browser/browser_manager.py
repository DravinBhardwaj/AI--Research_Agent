
from __future__ import annotations

from browser_use import Agent
from langchain_core.language_models.chat_models import BaseChatModel

from browser.llm_adapter import BrowserUseLLMAdapter
from services.logger import logger


class BrowserManager:
    """
    Wrapper around Browser Use.

    Responsibilities:
    -----------------
    - Launch browser
    - Execute browser tasks
    - Return extracted content
    - Handle browser errors
    """

    def __init__(
        self,
        llm: BaseChatModel,
    ) -> None:

        self.llm = BrowserUseLLMAdapter(
            llm=llm,
            provider="langchain",
            model=llm.__class__.__name__,
        )

    async def run_task(
        self,
        task: str,
    ) -> str:
        """
        Execute a Browser Use task.

        Args:
            task:
                Natural language browser task.

        Returns:
            Browser output as string.
        """

        try:

            logger.info("Launching Browser Use...")

            agent = Agent(
                task=task,
                llm=self.llm,
            )

            result = await agent.run()

            logger.info("Browser task completed.")

            return str(result)

        except Exception as e:

            logger.error(f"Browser Error: {e}")

            raise

    async def open_documentation(
        self,
        company: str,
        website: str,
    ) -> str:
        """
        Research the official documentation
        of a company.
        """

        task = f"""
        You are researching APIs.

        Company:
        {company}

        Website:
        {website}

        Go ONLY to official documentation.

        Find:

        1. Authentication
        2. API Documentation
        3. Pricing
        4. MCP
        5. Developer Docs

        Return everything you find.
        """

        return await self.run_task(task)

    async def health_check(self) -> bool:
        """
        Verify Browser Use is working.
        """

        try:

            await self.run_task(
                """
                Open https://example.com

                Return page title only.
                """
            )

            return True

        except Exception:

            return False