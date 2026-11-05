"""Local addition to yandex-tracker-mcp: download issue attachments.

Upstream (aikts/yandex-tracker-mcp) only lists attachment metadata; the `content`
URL it returns needs the server's Tracker credentials. This tool downloads the file
with the same client and auth as the other tools, saves it to a shared directory
mounted from the host, and returns images inline so the agent can view them.

Environment:
    TRACKER_ATTACHMENTS_DIR        directory inside the container (default /attachments)
    TRACKER_ATTACHMENTS_HOST_DIR   same directory as seen from the host, for the returned path
    TRACKER_ATTACHMENTS_MAX_BYTES  download size limit (default 50 MB)
"""

import base64
import json
import os
import re
from pathlib import Path
from typing import Annotated, Any
from urllib.parse import quote

from aiohttp import ClientTimeout
from mcp.server import FastMCP
from mcp.server.fastmcp import Context
from mcp.types import ImageContent, TextContent, ToolAnnotations
from pydantic import Field

from mcp_tracker.mcp.context import AppContext
from mcp_tracker.mcp.params import IssueID
from mcp_tracker.mcp.tools._access import check_issue_access
from mcp_tracker.mcp.utils import get_yandex_auth
from mcp_tracker.settings import Settings

ATTACHMENTS_DIR = Path(os.environ.get("TRACKER_ATTACHMENTS_DIR", "/attachments"))
ATTACHMENTS_HOST_DIR = os.environ.get("TRACKER_ATTACHMENTS_HOST_DIR", "")
MAX_BYTES = int(os.environ.get("TRACKER_ATTACHMENTS_MAX_BYTES", str(50 * 1024 * 1024)))
INLINE_IMAGE_MAX_BYTES = 5 * 1024 * 1024
DOWNLOAD_TIMEOUT = ClientTimeout(total=300)


def _safe_name(name: str) -> str:
    cleaned = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", name).strip(" .")
    return cleaned or "attachment"


def _host_path(container_path: Path) -> tuple[str, str | None]:
    """Path as seen from the host plus a warning when it cannot be resolved."""
    # The container is Linux but the host path may be a Windows one ("D:/tmp/..."),
    # which pathlib does not treat as absolute here.
    if not ATTACHMENTS_HOST_DIR or not (
        ATTACHMENTS_HOST_DIR.startswith("/") or re.match(r"^[A-Za-z]:[\\/]", ATTACHMENTS_HOST_DIR)
    ):
        return str(container_path), (
            "TRACKER_ATTACHMENTS_HOST_DIR is not set to an absolute path in .env: "
            "'path' is the path inside the container, the file is in the mounted "
            "attachments directory on the host"
        )
    relative = container_path.relative_to(ATTACHMENTS_DIR)
    return str(Path(ATTACHMENTS_HOST_DIR, relative)), None


def register_attachment_download_tools(settings: Settings, mcp: FastMCP[Any]) -> None:
    """Register the attachment download tool."""

    @mcp.tool(
        title="Download Issue Attachment",
        description=(
            "Download one attachment of a Yandex Tracker issue by its attachment id "
            "(take the id from issue_get_attachments). The file is saved to the shared "
            "attachments directory and its host path is returned; images up to 5 MB are "
            "also returned inline so they can be viewed."
        ),
        annotations=ToolAnnotations(readOnlyHint=True),
        # Without this FastMCP also serialises the content blocks (incl. base64 image data)
        # into structuredContent, so the image reaches the client twice.
        structured_output=False,
    )
    async def issue_download_attachment(
        ctx: Context[Any, AppContext],
        issue_id: IssueID,
        attachment_id: Annotated[
            str,
            Field(description="Attachment id from issue_get_attachments, e.g. '2429074'"),
        ],
    ) -> list[TextContent | ImageContent]:
        check_issue_access(settings, issue_id)

        issues = ctx.request_context.lifespan_context.issues
        auth = get_yandex_auth(ctx)

        attachments = await issues.issue_get_attachments(issue_id, auth=auth)
        attachment = next((a for a in attachments if str(a.id) == str(attachment_id)), None)
        if attachment is None:
            raise ValueError(f"Attachment {attachment_id} not found in issue {issue_id}")

        # The cached protocol wrapper keeps the HTTP client in `_original`.
        client = getattr(issues, "_original", issues)
        session = getattr(client, "_session", None)
        build_headers = getattr(client, "_build_headers", None)
        if session is None or build_headers is None:
            raise RuntimeError(
                "Tracker client has no _session/_build_headers: upstream internals changed, "
                "update attachment_download.py"
            )

        url = f"v3/issues/{issue_id}/attachments/{attachment.id}/{quote(attachment.name, safe='')}"
        chunks: list[bytes] = []
        size = 0
        async with session.get(
            url, headers=await build_headers(auth), timeout=DOWNLOAD_TIMEOUT
        ) as response:
            response.raise_for_status()
            async for chunk in response.content.iter_chunked(64 * 1024):
                size += len(chunk)
                if size > MAX_BYTES:
                    raise ValueError(
                        f"Attachment is larger than the {MAX_BYTES} bytes limit "
                        "(TRACKER_ATTACHMENTS_MAX_BYTES)"
                    )
                chunks.append(chunk)
            mimetype = attachment.mimetype or response.content_type or "application/octet-stream"
        data = b"".join(chunks)

        target = ATTACHMENTS_DIR / issue_id / str(attachment.id) / _safe_name(attachment.name)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)

        host_path, warning = _host_path(target)
        info = {
            "issue_id": issue_id,
            "attachment_id": str(attachment.id),
            "name": attachment.name,
            "mimetype": mimetype,
            "size": len(data),
            "path": host_path,
        }
        if warning:
            info["warning"] = warning
        result: list[TextContent | ImageContent] = [
            TextContent(type="text", text=json.dumps(info, ensure_ascii=False))
        ]
        if mimetype.startswith("image/") and len(data) <= INLINE_IMAGE_MAX_BYTES:
            result.append(
                ImageContent(
                    type="image",
                    data=base64.b64encode(data).decode("ascii"),
                    mimeType=mimetype,
                )
            )
        return result
