"""Prepare an Uplika draft and optionally send it through an external MCP server.

No public publishing is performed by this module.
"""
import asyncio
from contextlib import nullcontext
import json
import os
from pathlib import Path
from urllib.parse import urlparse

DEFAULT_MCP_URL = "https://api.uplika.com/mcp"
SUPPORTED_CHANNELS = {"youtube", "instagram", "tiktok"}


def make_manifest(video, title, caption, channels):
    video = Path(video).resolve()
    if not video.is_file() or video.suffix.lower() != ".mp4" or not video.stat().st_size:
        raise ValueError("Provide an existing, nonempty MP4 video.")
    title = title.strip()
    caption = caption.strip()
    channels = list(dict.fromkeys(channels))
    if not channels or set(channels) - SUPPORTED_CHANNELS:
        raise ValueError("Choose YouTube, Instagram or TikTok explicitly.")
    if not title or len(title) > 100:
        raise ValueError("Title must be 1–100 characters.")
    if "youtube" in channels and len(caption.encode("utf-8")) > 5000:
        raise ValueError("YouTube description exceeds 5000 UTF-8 bytes.")
    if set(channels) & {"instagram", "tiktok"} and len(caption) > 2200:
        raise ValueError("Instagram/TikTok caption exceeds 2200 characters.")
    if video.stat().st_size > 8 * 1024**3:
        raise ValueError("Video exceeds Uplika's 8 GB upload limit.")
    options = {}
    if "youtube" in channels:
        options["youtube"] = {"title": title, "privacyStatus": "private", "containsSyntheticMedia": True}
    if "instagram" in channels:
        options["instagram"] = {"contentType": "reel", "isAiGenerated": True}
    if "tiktok" in channels:
        options["tiktok"] = {"isAigc": True}
    return {"video": str(video), "channels": channels, "content": caption,
            "draft": True, "options": options, "aiGenerated": True}


def unpack_result(result):
    if result.isError:
        raise RuntimeError("Uplika returned an MCP tool error; inspect the service dashboard.")
    payload = result.structuredContent
    if payload is None:
        for block in result.content:
            if getattr(block, "type", None) == "text":
                try:
                    payload = json.loads(block.text)
                    break
                except ValueError:
                    continue
    if not isinstance(payload, dict) or payload.get("error") or payload.get("success") is False:
        raise RuntimeError("Uplika returned an error or an unexpected response.")
    return payload.get("data", payload)


async def create_draft(manifest, *, workspace_id=None, confirm=None):
    """Select and inspect accounts, ask for explicit approval, upload, save a draft."""
    from mcp import ClientSession
    from mcp.client.streamable_http import streamablehttp_client
    import httpx

    endpoint = os.getenv("UPLIKA_MCP_URL") or DEFAULT_MCP_URL
    token = os.getenv("UPLIKA_MCP_TOKEN", "")
    if urlparse(endpoint).scheme != "https" or not urlparse(endpoint).hostname:
        raise ValueError("Configure UPLIKA_MCP_URL with the HTTPS MCP endpoint supplied by Uplika.")
    headers = {"Authorization": "Bearer " + token} if token else {}
    workspace = {"workspaceId": workspace_id} if workspace_id else {}

    from src.uplika_auth import oauth_provider
    with (nullcontext(None) if token else oauth_provider(endpoint)) as auth:
        async with streamablehttp_client(endpoint, headers=headers, auth=auth) as (read, write, _):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = await session.list_tools()
                available = {tool.name for tool in tools.tools}

                async def call(name, **args):
                    if name not in available:
                        raise RuntimeError(f"Configured server does not expose {name}.")
                    return unpack_result(await session.call_tool(name, {**args, **workspace}))

                accounts = await call("list_accounts")
                selection = await call("select_channels", scope=manifest["channels"])
                ids = selection.get("accountIds") if isinstance(selection, dict) else None
                if not isinstance(ids, list) or not ids or selection.get("skipped"):
                    raise RuntimeError("No complete channel selection. Reconnect accounts and check your selection in Uplika.")
                rows = accounts if isinstance(accounts, list) else accounts.get("accounts", []) if isinstance(accounts, dict) else []
                selected = [row for row in rows if row.get("id") in ids]
                if len(selected) != len(ids) or any(row.get("status") != "active" or row.get("health") != "ok" or row.get("publishMissing") for row in selected):
                    raise RuntimeError("Selected account health or permissions could not be verified.")
                if {row.get("platform") for row in selected} != set(manifest["channels"]):
                    raise RuntimeError("Selected accounts do not match the requested platforms.")
                review = {"accounts": [{"platform": r.get("platform"), "handle": r.get("handle"), "id": r.get("id")} for r in selected], "draft": manifest}
                if confirm is None:
                    print(json.dumps(review, indent=2, ensure_ascii=False))
                    allowed = input("Type CREATE DRAFT to upload this video and save an unpublished draft: ").strip() == "CREATE DRAFT"
                else:
                    allowed = bool(confirm(review))
                if not allowed:
                    return None
                video = Path(manifest["video"])
                size = video.stat().st_size
                media = await call("media_presign", fileName=video.name, bytes=size,
                                   contentType="video/mp4", aiGenerated=True)
                media_id = media.get("id") or media.get("mediaId")
                upload_url = media.get("uploadUrl", "")
                if not media_id or urlparse(upload_url).scheme != "https":
                    raise RuntimeError("Uplika did not provide a secure media upload URL.")
                # Do not send the MCP token to the signed storage URL.
                with video.open("rb") as source, httpx.Client(timeout=httpx.Timeout(600, connect=30), follow_redirects=False) as client:
                    response = client.put(upload_url, content=source, headers={"Content-Type": "video/mp4", "Content-Length": str(size)})
                    if response.status_code != 200:
                        raise RuntimeError(f"Video upload failed (HTTP {response.status_code}).")
                await call("media_complete", id=media_id)
                return await call("publish", accountIds=ids, mediaIds=[media_id],
                                  content=manifest["content"], options=manifest["options"], draft=True)


def run_draft(manifest, workspace_id=None, confirm=None):
    return asyncio.run(create_draft(manifest, workspace_id=workspace_id, confirm=confirm))
