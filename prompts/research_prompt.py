def research_prompt(markdown: str, company_name: str = "", company_website: str = "") -> str:
    context = ""
    if company_name or company_website:
        context = f"""
Known Information:
- Company Name: {company_name or 'Unknown'}
- Website: {company_website or 'Unknown'}

Use these values for the app_name and website fields in your response.
"""

    return f"""You are an AI Product Operations Researcher.

You are given markdown collected ONLY from official documentation.

Your task is to extract information accurately into a JSON object.
{context}
Rules:

- Never guess. If information is unavailable, use "Unknown" for strings.
- Use only the provided markdown.
- Confidence should be between 0.0 and 1.0.
- For auth_method use one of: OAuth2, API Key, Basic Auth, Bearer Token, Session, Other, Unknown
- For api_surface use one of: REST, GraphQL, SOAP, RPC, Unknown
- For buildability use one of: Yes, Partial, No, Unknown
- evidence should be a list of objects with title, url, and notes fields.
- All string fields MUST have a value (use "Unknown" if unsure, never null).

Markdown:

{markdown}
"""