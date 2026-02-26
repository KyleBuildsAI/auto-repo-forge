"""Project planning — turns an idea into a structured project plan."""

import json
import logging
from dataclasses import dataclass

import anthropic

from .config import ForgeConfig

log = logging.getLogger(__name__)

PLANNING_PROMPT = """\
You are a senior software architect. Given a project idea, produce a detailed project plan as JSON.

The plan must include:
1. A short, kebab-case repo name (lowercase, hyphens, no spaces)
2. A one-line description (max 100 chars)
3. The primary language (python, typescript, rust, go, etc.)
4. A list of files to create, each with:
   - path (relative to repo root)
   - purpose (one-line description of what the file does)
5. A list of dependencies (package names)
6. A suggested .gitignore content
7. A README outline (sections and brief content for each)

Respond ONLY with valid JSON in this exact structure:
{
  "name": "repo-name",
  "description": "Short description",
  "language": "python",
  "files": [
    {"path": "main.py", "purpose": "Entry point"},
    {"path": "lib/core.py", "purpose": "Core logic"}
  ],
  "dependencies": ["fastapi", "uvicorn"],
  "gitignore": "__pycache__/\\n*.pyc\\n.env\\n",
  "readme_sections": [
    {"heading": "Overview", "content": "Brief description..."},
    {"heading": "Quick Start", "content": "Installation steps..."}
  ]
}

Keep the project focused and practical. Aim for 3-12 source files.
Do not include test files unless the idea specifically requires testing.
Always include a README.md and a dependency file (requirements.txt, package.json, etc.).
Keep the gitignore field short — just newline-separated patterns, no comments.
Keep readme_sections content brief — one sentence each. The actual README will be generated separately.
Respond with ONLY the JSON object. No other text.
"""


@dataclass
class ProjectPlan:
    name: str
    description: str
    language: str
    files: list[dict]
    dependencies: list[str]
    gitignore: str
    readme_sections: list[dict]

    @classmethod
    def from_dict(cls, data: dict) -> "ProjectPlan":
        return cls(
            name=data["name"],
            description=data["description"],
            language=data["language"],
            files=data["files"],
            dependencies=data.get("dependencies", []),
            gitignore=data.get("gitignore", ""),
            readme_sections=data.get("readme_sections", []),
        )


def create_plan(idea: str, config: ForgeConfig, spec: dict | None = None) -> ProjectPlan:
    """Use Claude to plan a project from an idea or spec."""
    client = anthropic.Anthropic(api_key=config.api_key)

    if spec:
        user_msg = (
            f"Create a project plan based on this specification:\n\n"
            f"Name: {spec.get('name', 'unnamed')}\n"
            f"Description: {spec.get('description', '')}\n"
            f"Language: {spec.get('language', 'python')}\n"
            f"Features:\n" + "\n".join(f"- {f}" for f in spec.get("features", []))
        )
    else:
        user_msg = f"Create a project plan for this idea:\n\n{idea}"

    log.info("Sending idea to Claude for planning...")
    response = client.messages.create(
        model=config.model,
        max_tokens=8192,
        messages=[
            {"role": "user", "content": user_msg},
        ],
        system=PLANNING_PROMPT,
    )

    text = response.content[0].text
    # Extract JSON from response (handle markdown code blocks)
    if "```json" in text:
        text = text.split("```json")[1].split("```")[0]
    elif "```" in text:
        text = text.split("```")[1].split("```")[0]

    # Try to repair truncated JSON if needed
    text = text.strip()
    try:
        plan_data = json.loads(text)
    except json.JSONDecodeError:
        # Attempt to fix common truncation issues
        # Close any open strings and brackets
        repair = text
        if repair.count('"') % 2 != 0:
            repair += '"'
        open_braces = repair.count("{") - repair.count("}")
        open_brackets = repair.count("[") - repair.count("]")
        repair += "]" * open_brackets + "}" * open_braces
        plan_data = json.loads(repair)
        log.warning("Repaired truncated JSON from planning response")

    plan = ProjectPlan.from_dict(plan_data)
    log.info(f"Plan created: {plan.name} ({len(plan.files)} files, {plan.language})")
    return plan
