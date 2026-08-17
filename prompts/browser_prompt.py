def browser_prompt(
    company: str,
    website: str,
) -> str:
    return f"""
You are an API research assistant.

Research ONLY the official documentation for this company.

Company:
{company}

Official Website:
{website}

Tasks:

1. Open the official website.
2. Find the Developer/API documentation.
3. Find the Authentication page.
4. Find API Reference.
5. Find Pricing / Developer Access.
6. Find MCP support if available.

IMPORTANT:

- Use only official documentation.
- Do not use blogs.
- Do not use StackOverflow.
- Do not guess.
- If something cannot be found, write "Not Found".

Return your findings in markdown.

Use this format:

# Company

## Authentication

...

Evidence:
...

## API

...

Evidence:
...

## Pricing

...

Evidence:
...

## MCP

...

Evidence:
...
"""