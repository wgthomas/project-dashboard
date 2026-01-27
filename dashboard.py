"""Project Dashboard - Main Gradio Application."""

import asyncio
from datetime import datetime
from typing import Any

import gradio as gr

from config import settings
from docker_discovery import Container, discover_containers, get_container_logs
from github_discovery import Repo, discover_repos, get_recent_commits
from health_checker import (
    Endpoint,
    HealthStatus,
    load_endpoints,
    save_endpoints,
    check_all_endpoints,
)


# Global state
class DashboardState:
    containers: list[Container] = []
    repos: list[Repo] = []
    endpoints: list[Endpoint] = []
    health_status: list[HealthStatus] = []
    last_refresh: dict[str, datetime] = {}


state = DashboardState()


def format_time_ago(dt: datetime | None) -> str:
    """Format datetime as relative time."""
    if not dt:
        return "unknown"

    # Handle timezone-aware datetimes
    now = datetime.now(dt.tzinfo) if dt.tzinfo else datetime.now()
    delta = now - dt

    if delta.days > 365:
        return f"{delta.days // 365}y ago"
    elif delta.days > 30:
        return f"{delta.days // 30}mo ago"
    elif delta.days > 0:
        return f"{delta.days}d ago"
    elif delta.seconds > 3600:
        return f"{delta.seconds // 3600}h ago"
    elif delta.seconds > 60:
        return f"{delta.seconds // 60}m ago"
    else:
        return "just now"


def get_status_badge(status: str) -> str:
    """Get colored status indicator."""
    colors = {
        "running": "🟢",
        "healthy": "🟢",
        "exited": "🔴",
        "unhealthy": "🔴",
        "paused": "🟡",
        "starting": "🟡",
        "unknown": "⚪",
    }
    return colors.get(status.lower(), "⚪")


async def refresh_docker():
    """Refresh Docker container data."""
    state.containers = await discover_containers(settings.docker_socket)
    state.last_refresh["docker"] = datetime.now()


async def refresh_github():
    """Refresh GitHub repo data."""
    state.repos = await discover_repos(settings.github_username, settings.github_token)
    state.last_refresh["github"] = datetime.now()


async def refresh_health():
    """Refresh health check data."""
    state.endpoints = load_endpoints(settings.endpoints_file)
    if state.endpoints:
        state.health_status = await check_all_endpoints(state.endpoints)
    state.last_refresh["health"] = datetime.now()


async def refresh_all():
    """Refresh all data sources."""
    await asyncio.gather(refresh_docker(), refresh_github(), refresh_health())


def build_containers_html() -> str:
    """Build HTML for container cards."""
    if not state.containers:
        return "<p style='color: #888;'>No containers found. Is Docker socket mounted?</p>"

    html = "<div class='card-grid'>"
    for c in state.containers:
        status_icon = get_status_badge(c.state)
        health_info = f" ({c.health})" if c.health else ""
        ports_str = ", ".join(c.ports) if c.ports else "no ports"

        html += f"""
        <div class='card' data-id='{c.id}' data-type='container'>
            <div class='card-header'>
                <span class='status-icon'>{status_icon}</span>
                <span class='card-title'>{c.name}</span>
            </div>
            <div class='card-body'>
                <div class='card-meta'>{c.image}</div>
                <div class='card-status'>{c.status}{health_info}</div>
                <div class='card-ports'>{ports_str}</div>
            </div>
        </div>
        """
    html += "</div>"
    return html


def build_repos_html() -> str:
    """Build HTML for repository cards."""
    if not state.repos:
        return "<p style='color: #888;'>No repositories found.</p>"

    html = "<div class='card-grid'>"
    for r in state.repos:
        time_ago = format_time_ago(r.last_push)
        lang_badge = f"<span class='lang-badge'>{r.language}</span>" if r.language else ""
        desc = r.description[:80] + "..." if r.description and len(r.description) > 80 else (r.description or "")

        html += f"""
        <div class='card' data-id='{r.full_name}' data-type='repo'>
            <div class='card-header'>
                <span class='card-title'>{r.name}</span>
                {lang_badge}
            </div>
            <div class='card-body'>
                <div class='card-desc'>{desc}</div>
                <div class='card-meta'>
                    <span>⭐ {r.stars}</span>
                    <span>🍴 {r.forks}</span>
                    <span>📋 {r.open_issues}</span>
                </div>
                <div class='card-time'>Last push: {time_ago}</div>
            </div>
        </div>
        """
    html += "</div>"
    return html


def build_health_html() -> str:
    """Build HTML for health status cards."""
    if not state.health_status:
        return "<p style='color: #888;'>No endpoints configured. Add them to endpoints.yaml</p>"

    html = "<div class='card-grid'>"
    for h in state.health_status:
        status_icon = get_status_badge("healthy" if h.healthy else "unhealthy")
        response = f"{h.response_time_ms:.0f}ms" if h.response_time_ms else h.error or "N/A"

        html += f"""
        <div class='card' data-id='{h.endpoint.name}' data-type='health'>
            <div class='card-header'>
                <span class='status-icon'>{status_icon}</span>
                <span class='card-title'>{h.endpoint.name}</span>
            </div>
            <div class='card-body'>
                <div class='card-meta'>{h.endpoint.url}</div>
                <div class='card-status'>Response: {response}</div>
            </div>
        </div>
        """
    html += "</div>"
    return html


def build_summary_html() -> str:
    """Build summary statistics."""
    running = sum(1 for c in state.containers if c.state == "running")
    total_containers = len(state.containers)
    total_repos = len(state.repos)
    healthy = sum(1 for h in state.health_status if h.healthy)
    total_health = len(state.health_status)

    return f"""
    <div class='summary-bar'>
        <div class='summary-item'>
            <span class='summary-value'>{running}/{total_containers}</span>
            <span class='summary-label'>Containers Running</span>
        </div>
        <div class='summary-item'>
            <span class='summary-value'>{total_repos}</span>
            <span class='summary-label'>GitHub Repos</span>
        </div>
        <div class='summary-item'>
            <span class='summary-value'>{healthy}/{total_health}</span>
            <span class='summary-label'>Services Healthy</span>
        </div>
    </div>
    """


async def get_detail_info(item_type: str, item_id: str) -> str:
    """Get detailed info for a selected item."""
    if item_type == "container":
        for c in state.containers:
            if c.id == item_id:
                logs = await get_container_logs(c.id, tail=30)
                return f"""## Container: {c.name}

**Image:** {c.image}
**Status:** {c.status}
**Created:** {c.created}
**Ports:** {', '.join(c.ports) if c.ports else 'None'}

### Recent Logs
```
{logs}
```
"""

    elif item_type == "repo":
        for r in state.repos:
            if r.full_name == item_id:
                commits = await get_recent_commits(r.full_name, 5, settings.github_token)
                commits_md = "\n".join(
                    [f"- `{c['sha']}` {c['message']} ({c['author']})" for c in commits]
                )
                return f"""## Repository: {r.name}

**URL:** [{r.url}]({r.url})
**Language:** {r.language or 'N/A'}
**Branch:** {r.default_branch}
**Stars:** {r.stars} | **Forks:** {r.forks} | **Issues:** {r.open_issues}
**Last Push:** {format_time_ago(r.last_push)}
**Topics:** {', '.join(r.topics) if r.topics else 'None'}

### Recent Commits
{commits_md}
"""

    elif item_type == "health":
        for h in state.health_status:
            if h.endpoint.name == item_id:
                status = "Healthy" if h.healthy else "Unhealthy"
                return f"""## Service: {h.endpoint.name}

**URL:** {h.endpoint.url}
**Status:** {status}
**Response Time:** {f'{h.response_time_ms:.0f}ms' if h.response_time_ms else 'N/A'}
**Last Check:** {h.checked_at.strftime('%H:%M:%S')}
**Error:** {h.error or 'None'}
"""

    return "Select an item to view details."


# CSS
DASHBOARD_CSS = """
:root {
    --bg-primary: #1a1a1a;
    --bg-secondary: #252525;
    --bg-card: #2d2d2d;
    --accent: #0095d5;
    --text-primary: #e0e0e0;
    --text-secondary: #888;
    --success: #4caf50;
    --warning: #ff9800;
    --error: #f44336;
}

.gradio-container {
    background: var(--bg-primary) !important;
    max-width: 1400px !important;
}

.card-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
    gap: 16px;
    padding: 16px 0;
}

.card {
    background: var(--bg-card);
    border-radius: 8px;
    padding: 16px;
    cursor: pointer;
    transition: transform 0.2s, box-shadow 0.2s;
    border: 1px solid #3d3d3d;
}

.card:hover {
    transform: translateY(-2px);
    box-shadow: 0 4px 12px rgba(0, 149, 213, 0.2);
    border-color: var(--accent);
}

.card-header {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-bottom: 12px;
}

.card-title {
    font-weight: 600;
    font-size: 1.1em;
    color: var(--text-primary);
}

.status-icon {
    font-size: 0.9em;
}

.lang-badge {
    background: var(--accent);
    color: white;
    padding: 2px 8px;
    border-radius: 12px;
    font-size: 0.75em;
    margin-left: auto;
}

.card-body {
    color: var(--text-secondary);
    font-size: 0.9em;
}

.card-meta {
    display: flex;
    gap: 12px;
    margin-top: 8px;
}

.card-desc {
    margin-bottom: 8px;
    line-height: 1.4;
}

.card-time, .card-status, .card-ports {
    margin-top: 4px;
}

.summary-bar {
    display: flex;
    gap: 32px;
    padding: 20px;
    background: var(--bg-secondary);
    border-radius: 8px;
    margin-bottom: 16px;
}

.summary-item {
    display: flex;
    flex-direction: column;
    align-items: center;
}

.summary-value {
    font-size: 2em;
    font-weight: 700;
    color: var(--accent);
}

.summary-label {
    color: var(--text-secondary);
    font-size: 0.9em;
}

.section-header {
    color: var(--text-primary);
    font-size: 1.3em;
    font-weight: 600;
    margin: 24px 0 8px 0;
    padding-bottom: 8px;
    border-bottom: 2px solid var(--accent);
}
"""


def create_ui():
    """Create the Gradio interface."""

    with gr.Blocks(css=DASHBOARD_CSS, title="Project Dashboard") as app:
        gr.Markdown("# Project Dashboard")

        with gr.Row():
            summary_html = gr.HTML(elem_classes=["summary-section"])

        with gr.Tabs():
            with gr.Tab("Containers"):
                containers_html = gr.HTML()

            with gr.Tab("GitHub Repos"):
                repos_html = gr.HTML()

            with gr.Tab("Services"):
                health_html = gr.HTML()

            with gr.Tab("Settings"):
                gr.Markdown("### Manage Service Endpoints")

                # Current endpoints display
                endpoints_display = gr.Dataframe(
                    headers=["Name", "URL", "Category", "Description"],
                    datatype=["str", "str", "str", "str"],
                    col_count=(4, "fixed"),
                    interactive=False,
                    label="Current Endpoints",
                )

                gr.Markdown("---")
                gr.Markdown("#### Add New Endpoint")

                with gr.Row():
                    new_name = gr.Textbox(label="Name", placeholder="My Service")
                    new_url = gr.Textbox(label="URL", placeholder="http://192.168.1.x:port")

                with gr.Row():
                    new_category = gr.Dropdown(
                        choices=["service", "infrastructure", "agent", "home", "ai"],
                        value="service",
                        label="Category",
                    )
                    new_description = gr.Textbox(label="Description (optional)", placeholder="What this service does")

                with gr.Row():
                    add_btn = gr.Button("Add Endpoint", variant="primary")
                    status_msg = gr.Textbox(label="Status", interactive=False)

                gr.Markdown("---")
                gr.Markdown("#### Remove Endpoint")

                with gr.Row():
                    remove_name = gr.Dropdown(choices=[], label="Select endpoint to remove")
                    remove_btn = gr.Button("Remove", variant="stop")

        gr.Markdown("---")

        with gr.Row():
            with gr.Column(scale=1):
                item_type = gr.Textbox(label="Type", visible=False)
                item_id = gr.Textbox(label="ID", visible=False)
                refresh_btn = gr.Button("🔄 Refresh All", variant="primary")

            with gr.Column(scale=3):
                detail_output = gr.Markdown("*Select an item to view details*")

        # Refresh handler
        async def do_refresh():
            await refresh_all()
            return (
                build_summary_html(),
                build_containers_html(),
                build_repos_html(),
                build_health_html(),
            )

        refresh_btn.click(
            fn=do_refresh,
            outputs=[summary_html, containers_html, repos_html, health_html],
        )

        # Settings tab handlers
        def get_endpoints_data():
            """Get endpoints as dataframe data."""
            endpoints = load_endpoints(settings.endpoints_file)
            return [[ep.name, ep.url, ep.category, ep.description or ""] for ep in endpoints]

        def get_endpoint_names():
            """Get list of endpoint names for dropdown."""
            endpoints = load_endpoints(settings.endpoints_file)
            return gr.Dropdown(choices=[ep.name for ep in endpoints])

        def add_endpoint(name, url, category, description):
            """Add a new endpoint."""
            if not name or not url:
                return get_endpoints_data(), "Name and URL are required", get_endpoint_names()

            endpoints = load_endpoints(settings.endpoints_file)

            # Check for duplicate
            if any(ep.name == name for ep in endpoints):
                return get_endpoints_data(), f"Endpoint '{name}' already exists", get_endpoint_names()

            # Add new endpoint
            endpoints.append(Endpoint(
                name=name,
                url=url,
                category=category,
                description=description if description else None,
            ))

            if save_endpoints(endpoints, settings.endpoints_file):
                return get_endpoints_data(), f"Added '{name}'", get_endpoint_names()
            else:
                return get_endpoints_data(), "Error saving endpoints", get_endpoint_names()

        def remove_endpoint(name):
            """Remove an endpoint by name."""
            if not name:
                return get_endpoints_data(), "Select an endpoint to remove", get_endpoint_names()

            endpoints = load_endpoints(settings.endpoints_file)
            endpoints = [ep for ep in endpoints if ep.name != name]

            if save_endpoints(endpoints, settings.endpoints_file):
                return get_endpoints_data(), f"Removed '{name}'", get_endpoint_names()
            else:
                return get_endpoints_data(), "Error saving endpoints", get_endpoint_names()

        add_btn.click(
            fn=add_endpoint,
            inputs=[new_name, new_url, new_category, new_description],
            outputs=[endpoints_display, status_msg, remove_name],
        )

        remove_btn.click(
            fn=remove_endpoint,
            inputs=[remove_name],
            outputs=[endpoints_display, status_msg, remove_name],
        )

        # Initial load
        async def do_initial_load():
            await refresh_all()
            return (
                build_summary_html(),
                build_containers_html(),
                build_repos_html(),
                build_health_html(),
                get_endpoints_data(),
                get_endpoint_names(),
            )

        app.load(
            fn=do_initial_load,
            outputs=[summary_html, containers_html, repos_html, health_html, endpoints_display, remove_name],
        )

    return app


if __name__ == "__main__":
    app = create_ui()
    app.launch(
        server_name=settings.ui_host,
        server_port=settings.ui_port,
        share=False,
    )
