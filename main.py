import asyncio
import os

from agents.analysis_agent import AnalysisAgent

from graph.workflow import CompanyResearchWorkflow
from services.csv_loader import CSVLoader
from services.json_storage import JSONStorage
from services.logger import logger


async def main():
    loader = CSVLoader("data/companies.csv")
    companies = loader.load()
    limit = int(os.getenv("MAX_COMPANIES", "0"))
    if limit > 0:
        companies = companies[:limit]

    workflow = CompanyResearchWorkflow()
    success_count = 0
    skipped_count = 0
    failed_companies: list[str] = []

    # ── Per-company research loop ──
    for i, company in enumerate(companies, 1):
        company_name = company.get("app") or company.get("App") or "Unknown"
        logger.info("Processing %d/%d: %s", i, len(companies), company_name)

        try:
            result = await workflow.run(company)
            if result.get("skipped"):
                skipped_count += 1
                logger.info("Skipped %s (already done)", company_name)
            else:
                success_count += 1
        except Exception as exc:
            failed_companies.append(str(company_name))
            logger.exception("Workflow failed for %s: %s", company_name, exc)

    print(
        f"\nResearch Completed | "
        f"success={success_count} "
        f"skipped={skipped_count} "
        f"failed={len(failed_companies)}"
    )
    if failed_companies:
        print("Failed companies:", ", ".join(failed_companies))

    # ── Pattern Analysis Agent ──
    logger.info("Running Pattern Analysis Agent...")
    analysis_agent = AnalysisAgent()
    report = analysis_agent.generate_report()

    analysis_storage = JSONStorage("data/analysis.json")
    analysis_storage.save(report)
    logger.info("Analysis report saved to data/analysis.json")

    print("Pipeline complete. Open index.html to view the dashboard.")


if __name__ == "__main__":
    asyncio.run(main())