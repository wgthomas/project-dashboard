"""Project tracking and management."""

from dataclasses import dataclass, field
from pathlib import Path

import yaml


@dataclass
class Project:
    """A tracked project."""

    name: str
    status: str  # planned, in-progress, complete, on-hold
    description: str
    notes: str | None = None
    repo: str | None = None
    links: list[dict] = field(default_factory=list)  # [{name: "", url: ""}]


VALID_STATUSES = ["planned", "in-progress", "complete", "on-hold"]


def save_projects(projects: list[Project], config_path: str) -> bool:
    """Save projects to YAML config."""
    path = Path(config_path)

    try:
        path.parent.mkdir(parents=True, exist_ok=True)

        data = {
            "projects": [
                {
                    "name": p.name,
                    "status": p.status,
                    "description": p.description,
                    "notes": p.notes,
                    "repo": p.repo,
                    "links": p.links,
                }
                for p in projects
            ]
        }

        with open(path, "w") as f:
            yaml.dump(data, f, default_flow_style=False, sort_keys=False)

        return True

    except Exception as e:
        print(f"Error saving projects: {e}")
        return False


def load_projects(config_path: str) -> list[Project]:
    """Load projects from YAML config."""
    path = Path(config_path)
    if not path.exists():
        save_projects([], config_path)
        return []

    try:
        with open(path) as f:
            data = yaml.safe_load(f) or {}

        projects = []
        for p in data.get("projects", []):
            projects.append(
                Project(
                    name=p.get("name", "Unnamed"),
                    status=p.get("status", "planned"),
                    description=p.get("description", ""),
                    notes=p.get("notes"),
                    repo=p.get("repo"),
                    links=p.get("links", []),
                )
            )
        return projects

    except Exception as e:
        print(f"Error loading projects: {e}")
        return []
