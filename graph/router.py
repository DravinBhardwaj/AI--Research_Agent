from config.settings import settings
from schemas.app_schema import AppResearch


def should_retry(result: AppResearch) -> bool:
    """
    Decide whether the research should be retried.
    """

    if result.confidence < settings.CONFIDENCE_THRESHOLD:
        return True

    if result.auth_method.value == "Unknown":
        return True

    if result.api_surface.value == "Unknown":
        return True

    if len(result.evidence) == 0:
        return True

    return False