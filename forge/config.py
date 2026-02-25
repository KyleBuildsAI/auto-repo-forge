"""Configuration management for Auto Repo Forge."""

import os
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class ForgeConfig:
    api_key: str = ""
    model: str = "claude-sonnet-4-20250514"
    owner: str = ""
    visibility: str = "public"
    workspace: Path = Path("./workspace")
    dry_run: bool = False
    max_files: int = 20
    gh_path: str = "gh"

    @classmethod
    def from_env(cls) -> "ForgeConfig":
        config = cls(
            api_key=os.environ.get("ANTHROPIC_API_KEY", ""),
            model=os.environ.get("FORGE_MODEL", cls.model),
            owner=os.environ.get("GITHUB_OWNER", ""),
            workspace=Path(os.environ.get("FORGE_WORKSPACE", "./workspace")),
        )
        if not config.api_key:
            raise ValueError(
                "ANTHROPIC_API_KEY is required. Set it in your environment or .env file."
            )
        return config

    def resolve_gh(self) -> str:
        """Find the gh binary, handling TrueNAS noexec workaround."""
        for path in ["/dev/shm/gh", os.path.expanduser("~/bin/gh"), "gh"]:
            if os.path.isfile(path) and os.access(path, os.X_OK):
                return path
        return self.gh_path

    def resolve_owner(self) -> str:
        """Get GitHub owner from config or gh auth."""
        if self.owner:
            return self.owner
        import subprocess

        result = subprocess.run(
            [self.resolve_gh(), "api", "user", "-q", ".login"],
            capture_output=True, text=True,
        )
        if result.returncode == 0 and result.stdout.strip():
            self.owner = result.stdout.strip()
            return self.owner
        raise ValueError(
            "Could not determine GitHub owner. Set GITHUB_OWNER or authenticate gh."
        )
