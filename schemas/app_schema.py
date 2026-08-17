from enum import Enum
from typing import List , Optional
from pydantic import BaseModel, Field

from enum import Enum


class AuthMethod(str, Enum):

    OAUTH2 = "OAuth2"

    API_KEY = "API Key"

    BASIC = "Basic Auth"

    BEARER = "Bearer Token"

    SESSION = "Session"

    OTHER = "Other"

    UNKNOWN = "Unknown"


class APIType(str, Enum):

    REST = "REST"

    GRAPHQL = "GraphQL"

    SOAP = "SOAP"

    RPC = "RPC"

    UNKNOWN = "Unknown"


class Buildability(str, Enum):

    YES = "Yes"

    PARTIAL = "Partial"

    NO = "No"

    UNKNOWN = "Unknown"

#Evidence Model->Every answer must have proof.
class Evidence(BaseModel):

    title: str

    url: str

    notes: Optional[str] = None    


# Main Schema------------
class AppResearch(BaseModel):

    app_name: str

    website: str

    category: str

    one_line_description: str

    auth_method: AuthMethod

    self_serve: bool

    self_serve_reason: str

    api_surface: APIType

    api_summary: str

    mcp_available: bool

    mcp_url: Optional[str] = None

    buildability: Buildability

    blocker: Optional[str] = None

    evidence: List[Evidence]

    confidence: float = Field(
        ge=0,
        le=1
    )
    processing_time: float = 0.0

# Retry Schema -> Not every attempt succeeds.
class RetryMetadata(BaseModel):

    retry_count: int = 0

    last_error: Optional[str] = None

    last_agent: Optional[str] = None

# Verification Schema
class VerificationResult(BaseModel):

    verified: bool

    confidence_before: float

    confidence_after: float

    reviewer: str

    notes: Optional[str] = None    