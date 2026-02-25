"""CLI entry point for Auto Repo Forge."""

import logging
import sys
from pathlib import Path

import click
from rich.console import Console
from rich.logging import RichHandler

from .agent import forge
from .config import ForgeConfig

console = Console()


def setup_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(message)s",
        handlers=[RichHandler(console=console, show_time=False, show_path=False)],
    )


@click.command()
@click.argument("idea", required=False)
@click.option("--spec", type=click.Path(exists=True), help="YAML spec file path")
@click.option("--owner", help="GitHub username (default: from gh auth)")
@click.option("--visibility", type=click.Choice(["public", "private"]), default="public")
@click.option("--model", default="claude-sonnet-4-20250514", help="Claude model to use")
@click.option("--workspace", type=click.Path(), default="./workspace", help="Local workspace dir")
@click.option("--dry-run", is_flag=True, help="Plan only, don't generate or publish")
@click.option("-v", "--verbose", is_flag=True, help="Verbose logging")
def main(
    idea: str | None,
    spec: str | None,
    owner: str | None,
    visibility: str,
    model: str,
    workspace: str,
    dry_run: bool,
    verbose: bool,
) -> None:
    """Forge a GitHub project from an idea or spec.

    \b
    Examples:
      python -m forge "A CLI tool that monitors disk usage"
      python -m forge --spec project-spec.yaml
      python -m forge --dry-run "A browser extension for summarizing pages"
    """
    setup_logging(verbose)

    if not idea and not spec:
        console.print("[red]Error: Provide an idea as an argument or use --spec[/red]")
        sys.exit(1)

    console.print()
    console.print("[bold]Auto Repo Forge[/bold] — Turning ideas into shipped code")
    console.print()

    try:
        config = ForgeConfig.from_env()
    except ValueError as e:
        console.print(f"[red]Config error: {e}[/red]")
        sys.exit(1)

    config.model = model
    config.visibility = visibility
    config.workspace = Path(workspace)
    config.dry_run = dry_run

    if owner:
        config.owner = owner

    result = forge(idea or "", config, spec_path=spec)

    if result:
        sys.exit(0)
    elif dry_run:
        sys.exit(0)
    else:
        sys.exit(1)


if __name__ == "__main__":
    main()
