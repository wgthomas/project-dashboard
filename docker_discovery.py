"""Docker container discovery via socket."""

import asyncio
from dataclasses import dataclass
from datetime import datetime
import aiohttp


@dataclass
class Container:
    """Discovered Docker container."""

    id: str
    name: str
    image: str
    status: str
    state: str  # running, exited, paused, etc.
    created: datetime
    ports: list[str]
    health: str | None  # healthy, unhealthy, starting, none


async def discover_containers(socket_path: str = "/var/run/docker.sock") -> list[Container]:
    """Query Docker socket for all containers."""
    containers = []

    connector = aiohttp.UnixConnector(path=socket_path)
    async with aiohttp.ClientSession(connector=connector) as session:
        try:
            async with session.get("http://localhost/containers/json?all=true") as resp:
                if resp.status != 200:
                    return containers

                data = await resp.json()

                for c in data:
                    # Parse ports
                    ports = []
                    for p in c.get("Ports", []):
                        if p.get("PublicPort"):
                            ports.append(f"{p.get('PublicPort')}:{p.get('PrivatePort')}")

                    # Parse health
                    health = None
                    state = c.get("State", "unknown")
                    if "Health" in c.get("Status", ""):
                        if "healthy" in c["Status"].lower():
                            health = "healthy"
                        elif "unhealthy" in c["Status"].lower():
                            health = "unhealthy"
                        elif "starting" in c["Status"].lower():
                            health = "starting"

                    # Parse name (remove leading /)
                    name = c.get("Names", ["/unknown"])[0].lstrip("/")

                    containers.append(
                        Container(
                            id=c.get("Id", "")[:12],
                            name=name,
                            image=c.get("Image", "unknown"),
                            status=c.get("Status", "unknown"),
                            state=state,
                            created=datetime.fromtimestamp(c.get("Created", 0)),
                            ports=ports,
                            health=health,
                        )
                    )

        except Exception as e:
            print(f"Docker discovery error: {e}")

    return containers


async def get_container_logs(
    container_id: str, tail: int = 50, socket_path: str = "/var/run/docker.sock"
) -> str:
    """Get recent logs from a container."""
    connector = aiohttp.UnixConnector(path=socket_path)
    async with aiohttp.ClientSession(connector=connector) as session:
        try:
            url = f"http://localhost/containers/{container_id}/logs?stdout=true&stderr=true&tail={tail}"
            async with session.get(url) as resp:
                if resp.status != 200:
                    return f"Error fetching logs: {resp.status}"

                # Docker log format has 8-byte header per line
                raw = await resp.read()
                lines = []
                i = 0
                while i < len(raw):
                    if i + 8 > len(raw):
                        break
                    # First 4 bytes: stream type, next 4: size
                    size = int.from_bytes(raw[i + 4 : i + 8], "big")
                    if i + 8 + size > len(raw):
                        break
                    line = raw[i + 8 : i + 8 + size].decode("utf-8", errors="replace")
                    lines.append(line.rstrip())
                    i += 8 + size

                return "\n".join(lines)

        except Exception as e:
            return f"Error: {e}"
