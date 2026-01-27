"""Service health checking."""

import asyncio
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import aiohttp
import yaml


@dataclass
class Endpoint:
    """Service endpoint to monitor."""

    name: str
    url: str
    description: str | None = None
    category: str = "service"


@dataclass
class HealthStatus:
    """Health check result."""

    endpoint: Endpoint
    healthy: bool
    response_time_ms: float | None
    status_code: int | None
    error: str | None
    checked_at: datetime


def load_endpoints(config_path: str) -> list[Endpoint]:
    """Load endpoints from YAML config."""
    path = Path(config_path)
    if not path.exists():
        return []

    try:
        with open(path) as f:
            data = yaml.safe_load(f)

        endpoints = []
        for ep in data.get("endpoints", []):
            endpoints.append(
                Endpoint(
                    name=ep.get("name", "Unknown"),
                    url=ep.get("url", ""),
                    description=ep.get("description"),
                    category=ep.get("category", "service"),
                )
            )
        return endpoints

    except Exception as e:
        print(f"Error loading endpoints: {e}")
        return []


async def check_endpoint(endpoint: Endpoint, timeout: float = 5.0) -> HealthStatus:
    """Check health of a single endpoint."""
    start = datetime.now()

    try:
        timeout_config = aiohttp.ClientTimeout(total=timeout)
        async with aiohttp.ClientSession(timeout=timeout_config) as session:
            async with session.get(endpoint.url, ssl=False) as resp:
                elapsed = (datetime.now() - start).total_seconds() * 1000
                return HealthStatus(
                    endpoint=endpoint,
                    healthy=resp.status < 500,
                    response_time_ms=elapsed,
                    status_code=resp.status,
                    error=None,
                    checked_at=datetime.now(),
                )

    except asyncio.TimeoutError:
        return HealthStatus(
            endpoint=endpoint,
            healthy=False,
            response_time_ms=None,
            status_code=None,
            error="Timeout",
            checked_at=datetime.now(),
        )

    except Exception as e:
        return HealthStatus(
            endpoint=endpoint,
            healthy=False,
            response_time_ms=None,
            status_code=None,
            error=str(e)[:50],
            checked_at=datetime.now(),
        )


async def check_all_endpoints(endpoints: list[Endpoint]) -> list[HealthStatus]:
    """Check all endpoints concurrently."""
    tasks = [check_endpoint(ep) for ep in endpoints]
    return await asyncio.gather(*tasks)
