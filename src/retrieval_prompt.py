"""Preserve document slots and literal data in LightRAG prompt templates.

LightRAG 1.5.4 replaces its default prompt when a custom prompt is supplied.
The replacement must include the document field used by the query mode.
"""


def escape_prompt_text(text: str) -> str:
    """Escape literal graph or conversation text before adding it to a template."""
    return text.replace("{", "{{").replace("}", "}}")


def prepare_retrieval_prompt(
    system_prompt: str | None, *, mode: str = "mix"
) -> str | None:
    """Prepare a custom template for one LightRAG formatting operation.

    Empty prompts retain the LightRAG default. Existing Python brace escapes
    and supported fields retain their template meaning. Unknown fields and
    unmatched braces become literal text. Dynamic graph and conversation data
    must first pass through ``escape_prompt_text``, including data that happens
    to contain a supported field name.

    Normalize both document field spellings to the selected mode and append a
    document section if none exists. Call this once at the generation boundary.
    """
    if not system_prompt:
        return system_prompt

    context_field = "content_data" if mode == "naive" else "context_data"
    fields = {
        "{context_data}": "{" + context_field + "}",
        "{content_data}": "{" + context_field + "}",
        "{response_type}": "{response_type}",
        "{user_prompt}": "{user_prompt}",
    }
    # Pair raw braces first so nested JSON can be preserved as one literal.
    # Unmatched braces remain literal without hiding subsequent valid slots.
    pairs: dict[int, int] = {}
    openings: list[int] = []
    for index, char in enumerate(system_prompt):
        if char == "{":
            openings.append(index)
        elif char == "}" and openings:
            pairs[openings.pop()] = index

    has_context = False
    parts: list[str] = []
    index = 0
    while index < len(system_prompt):
        pair = system_prompt[index:index + 2]
        if pair in ("{{", "}}"):
            parts.append(pair)
            index += 2
            continue
        char = system_prompt[index]
        if char == "{" and index in pairs:
            end = pairs[index] + 1
            token = system_prompt[index:end]
            if token in fields:
                parts.append(fields[token])
                has_context |= token in ("{context_data}", "{content_data}")
            else:
                parts.append(escape_prompt_text(token))
            index = end
        else:
            parts.append(escape_prompt_text(char))
            index += 1

    template = "".join(parts)
    if not has_context:
        template += "\n\n检索到的医学资料\n{" + context_field + "}"
    return template
