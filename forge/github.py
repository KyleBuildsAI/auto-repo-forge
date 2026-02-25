"""GitHub operations — repo creation, git commit, and push."""

import logging
import os
import subprocess
from pathlib import Path

from .config import ForgeConfig
from .planner import ProjectPlan

log = logging.getLogger(__name__)


def run_cmd(cmd: list[str], cwd: str | None = None) -> subprocess.CompletedProcess:
    """Run a shell command and return the result."""
    log.debug(f"Running: {' '.join(cmd)}")
    result = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd)
    if result.returncode != 0:
        log.error(f"Command failed: {' '.join(cmd)}\n{result.stderr}")
    return result


def create_repo(
    plan: ProjectPlan,
    files: dict[str, str],
    config: ForgeConfig,
) -> str | None:
    """Create a GitHub repo, write files, commit, and push.

    Returns the repo URL on success, None on failure.
    """
    gh = config.resolve_gh()
    owner = config.resolve_owner()
    repo_name = plan.name
    full_name = f"{owner}/{repo_name}"
    workspace = config.workspace
    project_dir = workspace / repo_name

    # Create workspace directory
    workspace.mkdir(parents=True, exist_ok=True)

    if project_dir.exists():
        log.warning(f"Directory {project_dir} already exists, using it")
    else:
        project_dir.mkdir(parents=True)

    # Create repo on GitHub
    log.info(f"Creating GitHub repo: {full_name} ({config.visibility})")
    result = run_cmd([
        gh, "repo", "create", full_name,
        f"--{config.visibility}",
        "--description", plan.description,
    ])

    if result.returncode != 0:
        # Repo might already exist
        if "already exists" in result.stderr:
            log.warning(f"Repo {full_name} already exists, continuing...")
        else:
            log.error(f"Failed to create repo: {result.stderr}")
            return None

    repo_url = f"https://github.com/{full_name}"

    # Init git repo locally
    run_cmd(["git", "init"], cwd=str(project_dir))
    run_cmd(["git", "branch", "-M", "main"], cwd=str(project_dir))
    run_cmd(
        ["git", "remote", "add", "origin", f"{repo_url}.git"],
        cwd=str(project_dir),
    )

    # Write all files
    log.info(f"Writing {len(files)} files to {project_dir}")
    for path, content in files.items():
        file_path = project_dir / path
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(content)
        log.debug(f"  Wrote {path} ({len(content)} bytes)")

    # Write .gitignore
    if plan.gitignore:
        gitignore_path = project_dir / ".gitignore"
        if not gitignore_path.exists():
            gitignore_path.write_text(plan.gitignore)

    # Stage, commit, and push
    run_cmd(["git", "add", "-A"], cwd=str(project_dir))

    commit_msg = f"Initial commit: {plan.description}"
    run_cmd(
        ["git", "commit", "-m", commit_msg],
        cwd=str(project_dir),
    )

    log.info(f"Pushing to {repo_url}...")
    result = run_cmd(
        ["git", "push", "-u", "origin", "main"],
        cwd=str(project_dir),
    )

    if result.returncode != 0:
        log.error(f"Push failed: {result.stderr}")
        return None

    log.info(f"Successfully published: {repo_url}")
    return repo_url
