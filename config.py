"""Configuration for Project Dashboard."""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Dashboard settings with env var overrides."""

    # GitHub
    github_username: str = "wgthomas"
    github_token: str | None = None  # Optional, for higher rate limits

    # Docker socket
    docker_socket: str = "/var/run/docker.sock"

    # Config files
    endpoints_file: str = "/config/endpoints.yaml"
    projects_file: str = "/config/projects.yaml"

    # Refresh intervals (seconds)
    docker_refresh: int = 30
    github_refresh: int = 3600  # 1 hour
    health_refresh: int = 60

    # UI
    ui_port: int = 7850
    ui_host: str = "0.0.0.0"

    class Config:
        env_prefix = "DASHBOARD_"


settings = Settings()
