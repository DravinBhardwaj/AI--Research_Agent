def validation_prompt(markdown: str, extracted_json: str) -> str:
    return f"""
You are a QA Reviewer.

Compare the extracted JSON with the original markdown.

Tasks:

1. Verify whether the extracted information matches the markdown.
2. Correct any incorrect values.
3. Increase or decrease confidence if needed.
4. If evidence is missing, mention it.
5. Never invent information.

Markdown:

{markdown}

----------------------------------------

Extracted JSON:

{extracted_json}
"""