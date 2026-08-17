from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):

    HF_TOKEN: str
    HF_MODEL: str = "meta-llama/Llama-3.1-8B-Instruct"

    COMPOSIO_API_KEY: str | None = None

    LANGCHAIN_API_KEY: str | None = None

    LANGCHAIN_TRACING_V2: bool = False

    LANGCHAIN_PROJECT: str = "CompanyResearchAgent"

    MAX_RETRIES: int = 3

    CONFIDENCE_THRESHOLD: float = 0.90

    OUTPUT_FOLDER: str = "data"

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore"
    )


settings = Settings()