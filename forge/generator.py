"""Code generation — writes project files using Claude."""

import logging

import anthropic

from .config import ForgeConfig
from .planner import ProjectPlan

log = logging.getLogger(__name__)

GENERATION_PROMPT = """\
You are an expert software developer. You are generating code for a project one file at a time.

Project: {name}
Description: {description}
Language: {language}
Dependencies: {dependencies}

Full file list for context:
{file_list}

Files already written:
{written_files}

Now write the contents of: {current_file}
Purpose: {purpose}

Rules:
- Output ONLY the file contents. No markdown, no code fences, no explanation.
- Write clean, production-quality code with appropriate comments.
- Import from other project files using the correct relative paths.
- Follow the language's standard conventions and best practices.
- If this is a README.md, write proper markdown with install instructions, usage examples, and a description.
- If this is a dependency file (requirements.txt, package.json, etc.), list only the packages needed.
"""


def generate_files(plan: ProjectPlan, config: ForgeConfig) -> dict[str, str]:
    """Generate all project files based on the plan.

    Returns a dict mapping file paths to their contents.
    """
    client = anthropic.Anthropic(api_key=config.api_key)
    generated: dict[str, str] = {}

    file_list = "\n".join(
        f"  {f['path']} — {f['purpose']}" for f in plan.files
    )

    for i, file_info in enumerate(plan.files):
        path = file_info["path"]
        purpose = file_info["purpose"]

        written_summary = ""
        if generated:
            # Provide brief summaries of already-written files for context
            summaries = []
            for written_path, content in generated.items():
                # Show first 20 lines as context
                preview = "\n".join(content.splitlines()[:20])
                if len(content.splitlines()) > 20:
                    preview += f"\n... ({len(content.splitlines()) - 20} more lines)"
                summaries.append(f"--- {written_path} ---\n{preview}")
            written_summary = "\n\n".join(summaries)
        else:
            written_summary = "(none yet — this is the first file)"

        prompt = GENERATION_PROMPT.format(
            name=plan.name,
            description=plan.description,
            language=plan.language,
            dependencies=", ".join(plan.dependencies),
            file_list=file_list,
            written_files=written_summary,
            current_file=path,
            purpose=purpose,
        )

        log.info(f"  [{i + 1}/{len(plan.files)}] Generating {path}...")
        response = client.messages.create(
            model=config.model,
            max_tokens=8192,
            messages=[
                {"role": "user", "content": prompt},
            ],
        )

        content = response.content[0].text

        # Strip markdown code fences if the model added them despite instructions
        if content.startswith("```"):
            lines = content.split("\n")
            # Remove first line (```lang) and last line (```)
            if lines[-1].strip() == "```":
                lines = lines[1:-1]
            else:
                lines = lines[1:]
            content = "\n".join(lines)

        generated[path] = content

    log.info(f"Generated {len(generated)} files")
    return generated
