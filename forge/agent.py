"""Core agent — orchestrates planning, generation, and publishing."""

import logging
from pathlib import Path

import yaml
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from .config import ForgeConfig
from .generator import generate_files
from .github import create_repo
from .planner import ProjectPlan, create_plan

log = logging.getLogger(__name__)
console = Console()


def load_spec(spec_path: str) -> dict:
    """Load a project spec from a YAML file."""
    path = Path(spec_path)
    if not path.exists():
        raise FileNotFoundError(f"Spec file not found: {spec_path}")
    with open(path) as f:
        return yaml.safe_load(f)


def display_plan(plan: ProjectPlan) -> None:
    """Display the project plan in a rich formatted table."""
    console.print()
    console.print(Panel(
        f"[bold]{plan.name}[/bold]\n{plan.description}",
        title="Project Plan",
        border_style="cyan",
    ))

    table = Table(title="Files to Generate")
    table.add_column("Path", style="green")
    table.add_column("Purpose", style="dim")
    for f in plan.files:
        table.add_row(f["path"], f["purpose"])
    console.print(table)

    if plan.dependencies:
        console.print(f"\n[bold]Dependencies:[/bold] {', '.join(plan.dependencies)}")
    console.print()


def forge(
    idea: str,
    config: ForgeConfig,
    spec_path: str | None = None,
) -> str | None:
    """Run the full forge pipeline: plan → generate → publish.

    Returns the GitHub repo URL on success, None on failure.
    """
    # Step 1: Plan
    console.print("[bold cyan]Step 1/3:[/bold cyan] Planning project...")
    spec = load_spec(spec_path) if spec_path else None
    plan = create_plan(idea, config, spec)
    display_plan(plan)

    if config.dry_run:
        console.print("[yellow]Dry run — stopping before code generation.[/yellow]")
        return None

    # Step 2: Generate
    console.print("[bold cyan]Step 2/3:[/bold cyan] Generating code...")
    files = generate_files(plan, config)

    file_count = len(files)
    total_lines = sum(len(c.splitlines()) for c in files.values())
    console.print(
        f"[green]Generated {file_count} files ({total_lines} lines)[/green]"
    )

    # Step 3: Publish
    console.print("[bold cyan]Step 3/3:[/bold cyan] Publishing to GitHub...")
    repo_url = create_repo(plan, files, config)

    if repo_url:
        console.print()
        console.print(Panel(
            f"[bold green]{repo_url}[/bold green]",
            title="Project Published",
            border_style="green",
        ))
    else:
        console.print("[red]Failed to publish project.[/red]")

    return repo_url
