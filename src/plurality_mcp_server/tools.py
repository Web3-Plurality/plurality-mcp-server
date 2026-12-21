import uuid
from collections import defaultdict
from datetime import datetime
from typing import Optional, List, Literal

from mcp.server.fastmcp.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import BaseModel, Field

from plurality_mcp_server.config import http_client, current_token, BACKEND_API_URL


class ChatMessage(BaseModel):
    """A single message in a conversation."""
    role: Literal["user", "assistant"] = Field(description="The role of the message sender")
    content: str = Field(description="The text content of the message")


LATEST_VERSION_LABEL = "Version: LATEST (this is the item's current content)"
NOT_LATEST_VERSION_LABEL = (
    "Version: NOT THE LATEST. This is an earlier version of the item; its current content may differ. "
    "If you use it, say that it comes from an earlier version."
)


# search_memory: how much of each matching chunk is shown, and how an item's
# stored summary is introduced. The summary is written by a model from a sample
# of the item, so it helps choose what to open but is not the item's text.
SEARCH_PREVIEW_MAX_CHARS = 1000

# read_context on an item that is still being processed: the backend only serves the
# whole saved text (from start_chunk=0) because no chunks exist yet. The server pages
# it itself, counting one "chunk" as this many characters, so `limit` still bounds the
# size of the answer.
PROCESSING_CHUNK_CHARS = 1500
SEARCH_SUMMARY_LABEL = "Summary of the whole item (auto-generated, to help choose what to open; answer from the matching text below, not from this)"


# Added under search results: a match is one chunk from somewhere inside an item,
# and its neighbours are cheaper to read than the whole item.
READ_AROUND_HINT = (
    "To see the text around a match, call read_context with that contextId, start_chunk = the match's "
    "chunk number minus 1 (not below 0) and limit=3. Read the whole item only when the task needs all of it."
)


def _version_number_label(nums) -> str:
    """The numbers of the version that was read. Without them, a first version that is
    current again after a restore only says "LATEST" and looks like the wrong one."""
    nums = [n for n in (nums or []) if n is not None]
    if not nums:
        return ""
    label = f"Version number: v{nums[-1]}"
    if len(nums) > 1:
        label += " (also " + ", ".join(f"v{n}" for n in nums[:-1]) + ": the same text, restored later)"
    if 1 in nums:
        label += ". This is the FIRST (original) version"
    return label


def _trash_label(deleted_at) -> str:
    """Line added to a read of an item that is in the trash."""
    return (
        f"IN THE TRASH (deletedAt: {deleted_at}). The user deleted this item; it is not part of their "
        "current saved knowledge. If you use it, say that it comes from a deleted item. It must be "
        "restored before it can be edited."
    )


# ── Tool annotations ──
# Every tool talks only to the AI Context Flow backend, so openWorldHint is False
# throughout. Read tools are readOnlyHint=True; every other tool states
# destructiveHint/idempotentHint explicitly so clients know which calls need
# user confirmation.
READ_ONLY = ToolAnnotations(readOnlyHint=True, openWorldHint=False)


def _write(destructive: bool, idempotent: bool) -> ToolAnnotations:
    return ToolAnnotations(
        readOnlyHint=False,
        destructiveHint=destructive,
        idempotentHint=idempotent,
        openWorldHint=False,
    )


# Bucket names: same limit the backend enforces on profileName.
MAX_BUCKET_NAME_LEN = 200


def _require_uuid(value: str, name: str) -> str:
    """Validate an ID before it is interpolated into a backend URL path.

    All bucket (profile), context and version IDs in plurality-backend-api are
    UUIDs, so anything else is rejected without calling the backend.
    """
    try:
        return str(uuid.UUID(str(value)))
    except (ValueError, TypeError, AttributeError):
        raise ToolError(
            f"{name} must be a UUID (got {str(value)[:60]!r}). {_id_source_hint(name)}"
        )


def _id_source_hint(name: str) -> str:
    """Where a valid ID of this kind comes from, for the error message."""
    if name == "version_id":
        return "Get valid version IDs from get_context_versions."
    if name == "context_id":
        return "Get valid item IDs from get_user_memory_buckets, list_items_in_memory_bucket or search_memory."
    # bucket_id, profile_id, profile_ids entry, source_bucket_id, target_bucket_id
    return "Get valid bucket IDs from get_user_memory_buckets."


def _require_bucket_name(value: Optional[str], name: str) -> str:
    cleaned = (value or "").strip()
    if not cleaned:
        raise ToolError(f"{name} must not be empty.")
    if len(cleaned) > MAX_BUCKET_NAME_LEN:
        raise ToolError(
            f"{name} is {len(cleaned)} characters; the maximum is {MAX_BUCKET_NAME_LEN}."
        )
    return cleaned


def _json_body(resp) -> dict:
    """Parse a JSON response body, or return {} if it isn't JSON."""
    if not resp.headers.get("content-type", "").startswith("application/json"):
        return {}
    try:
        body = resp.json()
    except Exception:
        return {}
    return body if isinstance(body, dict) else {}


def _error_detail(resp) -> str:
    """Short, sanitized error text from a backend response (never raw HTML)."""
    body = _json_body(resp)
    detail = body.get("error") or body.get("message") or ""
    return str(detail)[:300]


def _backend_error(resp, action: str) -> ToolError:
    """Build a sanitized error from a non-success backend response."""
    if resp.status_code == 401:
        return ToolError("Authentication expired or invalid. Reconnect the AI Context Flow connector and retry.")
    if resp.status_code == 429:
        return ToolError("Rate limit reached. Wait a moment and retry.")
    if resp.status_code >= 500:
        return ToolError(
            f"AI Context Flow had a server error while trying to {action} "
            f"(HTTP {resp.status_code}). Retry shortly."
        )
    detail = _error_detail(resp)
    return ToolError(f"Could not {action} (HTTP {resp.status_code}){': ' + detail if detail else ''}.")


def _unexpected(action: str, e: Exception) -> ToolError:
    """Generic failure without leaking internal exception text."""
    return ToolError(
        f"Unexpected error while trying to {action} ({type(e).__name__}). "
        f"Retry; if it persists, contact support."
    )


def _require_token() -> str:
    token = current_token.get()
    if not token:
        raise ToolError("Not authenticated. Reconnect the AI Context Flow connector and retry.")
    return token


def _conflict_error(detail: dict, context_id: str) -> ToolError:
    # The backend also answers 409 while a copy of this item is running. Nothing
    # was edited then, so a fresh read would not help.
    if detail.get("error") == "SOURCE_BUSY_COPYING":
        return ToolError(
            "This item is being copied right now, so it cannot be changed until the copy "
            "finishes. Nothing was changed. Retry in a moment with the same updatedAt."
        )
    current = detail.get("currentUpdatedAt", "unknown")
    return ToolError(
        f"Conflict: this item was edited after your last read. "
        f"Current updatedAt is {current}. Call read_context({context_id!r}) again "
        f"to get the latest state, then retry with the fresh updatedAt."
    )


def _outside_window_message(detail: dict, subject: str) -> str:
    age = detail.get("ageDays", "?")
    window = detail.get("windowDays", "?")
    still = detail.get("stillRecoverableForDays")
    min_plan = detail.get("minPlanRequired")
    msg = (
        f"Cannot restore — this {subject} is {age} days old, but the bucket owner's "
        f"plan restore window is {window} days."
    )
    if still and still > 0 and min_plan:
        msg += f" Upgrading to {min_plan} would still allow recovery for {still} more day(s)."
    else:
        msg += " Upgrading the plan would no longer recover it."
    return msg


def register_tools(mcp_app):
    """Register all MCP tools on the given FastMCP app instance."""

    def _format_bucket_item_line(item: dict, indent: str = "  ") -> str:
        title = item.get("title") or "Untitled"
        ctx_id = item.get("contextId") or "?"
        line = f"{indent}- **{title}** (contextId: {ctx_id})"
        details = []
        if item.get("sourceType"):
            details.append(item["sourceType"])
        if item.get("originalFileName"):
            details.append(item["originalFileName"])
        if details:
            line += f" [{', '.join(details)}]"
        updated = item.get("updatedAt")
        if updated:
            line += f"\n{indent}  updatedAt: {updated}"
        deleted = item.get("deletedAt")
        if deleted:
            line += f"\n{indent}  deletedAt: {deleted}"
        desc = item.get("description")
        if desc:
            line += f"\n{indent}  {desc[:150]}"
        return line

    # ── Read tools ──────────────────────────────────────────────────

    @mcp_app.tool(title="List memory buckets", annotations=READ_ONLY)
    async def get_user_memory_buckets(include_trashed: bool = False) -> str:
        """
        List the authenticated user's memory buckets (AI profiles) together
        with the items inside each one.

        Default mode shows active items per bucket (title, contextId,
        updatedAt, short description). Trash mode (include_trashed=True)
        shows only trashed items per bucket with their deletedAt timestamps;
        their contextIds can be passed to restore_context.

        The output includes every contextId and updatedAt value that the edit
        tools need, so an item named by title can be located here without a
        separate list_items_in_memory_bucket call.

        Item titles and descriptions are stored in their original language,
        so this listing is also the reliable way to find items for
        non-English queries (search_memory is English-optimized).

        Returns both owned buckets and buckets shared with the user. Each
        bucket has a `role` ('owner', 'editor', or 'viewer'); shared buckets
        also include the owner's name or email.

        Args:
            include_trashed: When True, return only trashed items under each
                bucket (with deletedAt). When False (default), return only
                active items.
        """
        token = _require_token()

        try:
            params = {"includeTrashed": "true"} if include_trashed else None
            resp = await http_client.get(
                f"{BACKEND_API_URL}/mcp/get-profiles-with-items",
                params=params,
                headers={"Authorization": f"Bearer {token}"},
            )
            if resp.status_code != 200:
                raise _backend_error(resp, "list memory buckets")

            data = resp.json() or {}
            owned = data.get("owned") or []
            shared = data.get("shared") or []

            if not owned and not shared:
                return "No memory buckets found. The user hasn't created any yet."

            item_label = "trashed item" if include_trashed else "item"

            def render_bucket(b: dict, header_extra: str = "") -> str:
                header = f"- **{b.get('name', 'Untitled')}** (id: {b.get('id', '?')}, {b.get('item_count', 0)} {item_label}s)"
                if header_extra:
                    header += f" {header_extra}"
                items = b.get("items") or []
                if not items:
                    return header + ("\n  (no trashed items)" if include_trashed else "\n  (empty)")
                item_lines = "\n".join(_format_bucket_item_line(it) for it in items)
                return header + "\n" + item_lines

            parts = []
            if owned:
                parts.append(
                    f"**Your buckets ({len(owned)}):**\n\n"
                    + "\n\n".join(render_bucket(b) for b in owned)
                )
            if shared:
                rendered = []
                for b in shared:
                    shared_by = b.get("owner_name") or b.get("owner_email") or "unknown"
                    role = b.get("role", "?")
                    rendered.append(
                        render_bucket(b, header_extra=f"[role: {role}, shared by {shared_by}]")
                    )
                parts.append(
                    f"**Shared with you ({len(shared)}):**\n\n" + "\n\n".join(rendered)
                )

            total = len(owned) + len(shared)
            header_mode = "memory bucket(s) (TRASH view)" if include_trashed else "memory bucket(s)"
            return f"Found {total} {header_mode}:\n\n" + "\n\n".join(parts)

        except ToolError:
            raise
        except Exception as e:
            raise _unexpected("list memory buckets", e)

    @mcp_app.tool(title="List items in a bucket", annotations=READ_ONLY)
    async def list_items_in_memory_bucket(
        profile_id: str,
        include_trashed: bool = False,
    ) -> str:
        """
        List stored items (documents, files, notes) inside a specific memory
        bucket.

        Default mode returns all non-trashed items with metadata: title,
        description, source type, file name, edit permission and updatedAt —
        but not the actual content (use read_context for that).

        Trash mode (include_trashed=True) returns only trashed items in that
        bucket with their deletedAt timestamps; their contextIds can be passed
        to restore_context.

        Args:
            profile_id: The ID of the memory bucket (profile) to list items from.
            include_trashed: When True, return only trashed items (with
                deletedAt). When False (default), return only active items.
        """
        token = _require_token()
        profile_id = _require_uuid(profile_id, "profile_id")

        try:
            params: dict = {"profileId": profile_id}
            if include_trashed:
                params["includeDeleted"] = "true"
            resp = await http_client.get(
                f"{BACKEND_API_URL}/ai/context",
                params=params,
                headers={"Authorization": f"Bearer {token}"},
            )
            if resp.status_code != 200:
                raise _backend_error(resp, "list items in the memory bucket")

            data = resp.json()
            contexts = data if isinstance(data, list) else data.get("contexts", data.get("data", []))

            if not contexts:
                label = "trashed items" if include_trashed else "items"
                return f"No {label} found in memory bucket {profile_id}."

            result_lines = []
            for c in contexts:
                ctx_id = c.get("contextId", "unknown")
                title = c.get("title", "Untitled")
                description = c.get("description", "")
                source_type = c.get("sourceType", "")
                original_file = c.get("originalFileName", "")
                can_edit = c.get("canEdit")
                deleted_at = c.get("deletedAt")
                updated_at = c.get("updatedAt")
                line = f"- **{title}** (contextId: {ctx_id})"
                details = []
                if source_type:
                    details.append(source_type)
                if original_file:
                    details.append(original_file)
                if can_edit is not None:
                    details.append("editable" if can_edit else "read-only")
                if details:
                    line += f" [{', '.join(details)}]"
                if updated_at and not include_trashed:
                    line += f"\n  updatedAt: {updated_at}"
                if deleted_at:
                    line += f"\n  deletedAt: {deleted_at}"
                if description:
                    line += f"\n  Summary: {description}"
                result_lines.append(line)

            label = "trashed item(s)" if include_trashed else "item(s)"
            return f"Found {len(contexts)} {label} in bucket {profile_id}:\n\n" + "\n".join(result_lines)

        except ToolError:
            raise
        except Exception as e:
            raise _unexpected("list items in the memory bucket", e)

    @mcp_app.tool(title="Search memory", annotations=READ_ONLY)
    async def search_memory(
        query: str,
        profile_ids: Optional[List[str]] = None,
        k: int = 5,
    ) -> str:
        """
        Search across the user's stored memory using semantic vector similarity.

        Finds relevant content even when the query doesn't exactly match the
        stored text. Searches all owned and shared buckets by default, or only
        the buckets listed in profile_ids. Returns results grouped by bucket
        and item, with each item's auto-generated summary, the matching text
        (up to 1000 characters per match), relevance scores and contextIds.
        Answer from the matching text; the summary only helps judge whether an
        item is worth opening.

        If a match needs more context, read around it: call read_context with
        start_chunk = the match's chunk number minus 1 and limit=3. Read the
        whole item only when the task needs all of it.

        Credits: each search uses a small fixed number of the user's credits
        (more than a list or a read).

        Language: the semantic index is English-optimized; results for
        non-English queries are unreliable. For non-English queries, item
        titles and descriptions (stored in their original language) are
        available via get_user_memory_buckets.

        Args:
            query: The search query to find relevant memories.
            profile_ids: Optional list of memory bucket IDs to search within.
                         If not provided, searches across all buckets.
            k: Number of results to return (default 5, max 20).
        """
        token = _require_token()
        if not query or not query.strip():
            raise ToolError("query must not be empty.")
        if profile_ids:
            profile_ids = [_require_uuid(p, "profile_ids entry") for p in profile_ids]
        k = max(1, min(20, k))

        try:
            body: dict = {"query": query, "k": k}
            if profile_ids:
                body["profileIds"] = profile_ids

            resp = await http_client.post(
                f"{BACKEND_API_URL}/mcp/semantic-search",
                json=body,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                },
                timeout=120.0,
            )
            if resp.status_code != 200:
                raise _backend_error(resp, "search memory")

            data = resp.json()
            results = data.get("results", [])

            if not results:
                return f"No results found for query: \"{query}\""

            # Group results by profileId → contextId
            buckets: dict = defaultdict(lambda: defaultdict(list))
            summaries: dict = {}
            for r in results:
                metadata = r.get("metadata", {})
                pid = metadata.get("profileId", "unknown")
                ctx_id = metadata.get("contextId", metadata.get("fileId", "unknown"))
                title = metadata.get("title", "Untitled")
                chunk_index = metadata.get("chunkIndex", "?")
                score = r.get("similarity_score", 0)
                content = r.get("content", "").strip()
                # Truncate long content for preview. Long enough that the matching
                # text itself usually answers the question without a follow-up read.
                preview = (
                    content[:SEARCH_PREVIEW_MAX_CHARS] + "..."
                    if len(content) > SEARCH_PREVIEW_MAX_CHARS
                    else content
                )
                if metadata.get("description") and ctx_id not in summaries:
                    summaries[ctx_id] = str(metadata["description"]).strip()

                buckets[pid][(ctx_id, title)].append({
                    "chunk_index": chunk_index,
                    "score": score,
                    "preview": preview,
                })

            # Format grouped output
            output_lines = [f"Search results for \"{query}\" ({len(results)} matches across {len(buckets)} bucket(s)):"]

            for pid, contexts in buckets.items():
                output_lines.append(f"\n## Bucket (profileId: {pid})")
                for (ctx_id, title), chunks in contexts.items():
                    best_score = max(c["score"] for c in chunks)
                    output_lines.append(f"\n### {title} (contextId: {ctx_id}, {len(chunks)} match(es), best score: {best_score:.2f})")
                    if summaries.get(ctx_id):
                        output_lines.append(f"{SEARCH_SUMMARY_LABEL}: {summaries[ctx_id]}")
                    for c in sorted(chunks, key=lambda x: x["score"], reverse=True):
                        output_lines.append(f"- [chunk {c['chunk_index']}, score: {c['score']:.2f}]: {c['preview']}")

            output_lines.append(f"\n{READ_AROUND_HINT}")
            return "\n".join(output_lines)

        except ToolError:
            raise
        except Exception as e:
            raise _unexpected("search memory", e)

    @mcp_app.tool(title="Read a memory item", annotations=READ_ONLY)
    async def read_context(
        context_id: str,
        start_chunk: int = 0,
        limit: int = 20,
    ) -> str:
        """
        Read the content of a specific stored memory item (document, file, or note).

        Returns the item's text with its title and updatedAt.
        Defaults to the first 20 chunks; use start_chunk/limit to page through
        larger documents. When more content is available, the response ends
        with the start_chunk value for the next page. To read around a
        search_memory match, pass start_chunk = the match's chunk number
        minus 1 and limit=3.

        The returned updatedAt is the value the edit tools expect as
        expected_updated_at.

        While an item is still being processed (usually under a minute after a
        large save or edit), the text is paged by characters instead of chunks
        and the output says so.

        The output is labelled "Version: LATEST" (this tool always returns the
        item's current content). An item that is in the trash is also labelled
        "IN THE TRASH": it is not part of the user's current saved knowledge, so
        if its content is used, say that it comes from a deleted item.

        Credits: each call uses a small fixed number of the user's credits.
        Read an item when its content is needed for the task, not to confirm
        a save that was just made, and do not re-read an item whose content is
        already in this conversation unless it is about to be edited or
        deleted (those tools need a fresh updatedAt).

        Args:
            context_id: The ID of the context/item to read.
            start_chunk: Chunk index to start reading from (default: 0).
            limit: Maximum number of chunks to return (default 20, max 100).
        """
        token = _require_token()
        context_id = _require_uuid(context_id, "context_id")
        start_chunk = max(0, start_chunk)
        limit = max(1, min(100, limit))

        async def fetch(first_chunk: int):
            return await http_client.get(
                f"{BACKEND_API_URL}/ai/context/{context_id}/content",
                params={
                    "startChunk": first_chunk,
                    "limit": limit,
                },
                headers={"Authorization": f"Bearer {token}"},
            )

        try:
            resp = await fetch(start_chunk)
            # A later page of an item that is still being processed: no chunks exist yet,
            # so the backend refuses it. Fetch the whole saved text instead; it is paged below.
            if resp.status_code == 409 and start_chunk > 0 and "CONTEXT_NOT_READY" in resp.text:
                resp = await fetch(0)
                if resp.status_code == 200 and (resp.json() or {}).get("totalChunks") is not None:
                    # Processing finished in between: real chunks exist now.
                    resp = await fetch(start_chunk)
            if resp.status_code == 404:
                if _error_detail(resp).startswith("No content found"):
                    if start_chunk > 0:
                        raise ToolError(
                            f"There is no content from start_chunk={start_chunk}: this item has fewer chunks. "
                            f"Read it from start_chunk=0 to see how many chunks it has."
                        )
                    raise ToolError(f"Context {context_id} has no readable content.")
                raise ToolError(f"Context {context_id} not found, or you do not have access to it.")
            if resp.status_code == 409:
                detail = _json_body(resp)
                if detail.get("error") == "CONTEXT_IN_ERROR":
                    raise ToolError(
                        "This item failed to process, so its content cannot be read. "
                        "It has to be saved again."
                    )
                msg = detail.get("message") or "This memory is still being processed."
                raise ToolError(f"{str(msg)[:300]} Retry in a moment.")
            if resp.status_code != 200:
                raise _backend_error(resp, "read the memory item")

            data = resp.json()
            title = data.get("title") or "Untitled"
            total_chunks = data.get("totalChunks")
            content = data.get("content") or ""
            next_chunk = data.get("nextChunk")
            source_type = data.get("sourceType", "")
            original_file = data.get("originalFileName", "")
            updated_at = data.get("updatedAt")
            deleted_at = data.get("deletedAt")

            # Build header
            header_parts = [f"**{title}**"]
            if original_file:
                header_parts.append(f"(file: {original_file})")
            if source_type:
                header_parts.append(f"[{source_type}]")
            header = " ".join(header_parts)

            if total_chunks is None:
                # Not embedded yet: the backend serves the whole saved text instead of chunks.
                # Page it here so `limit` still bounds the answer.
                total_chars = len(content)
                page_start = min(start_chunk * PROCESSING_CHUNK_CHARS, total_chars)
                page_end = min(page_start + limit * PROCESSING_CHUNK_CHARS, total_chars)
                if start_chunk > 0 and page_start >= total_chars:
                    raise ToolError(
                        f"There is no content from start_chunk={start_chunk}: this item has "
                        f"{total_chars} characters. Read it from start_chunk=0."
                    )
                content = content[page_start:page_end]
                next_chunk = start_chunk + limit if page_end < total_chars else None
                meta_lines = [
                    "Status: STILL BEING PROCESSED. The current text is below, but search may not find it "
                    "yet and it cannot be edited until processing finishes, usually within a minute.",
                    f"Characters: {page_start}-{page_end} of {total_chars} (while processing, one chunk "
                    f"counts as {PROCESSING_CHUNK_CHARS} characters; once processing finishes, chunk "
                    f"numbers change, so continue from start_chunk=0 then)",
                ]
            else:
                meta_lines = []
                if total_chunks:
                    last = (next_chunk - 1) if next_chunk else total_chunks - 1
                    meta_lines.append(f"Chunks: {start_chunk}-{last} of {total_chunks}")
            # The stored summary is left out of a read: the text follows, and a model can
            # mistake the summary for the text.
            # Surface updatedAt so mutation tools can pass it back as expected_updated_at.
            if updated_at:
                meta_lines.append(f"updatedAt: {updated_at}")
            # read_context always serves the current version. Say so, and say when
            # the item is in the trash, so the client model can answer accordingly.
            meta_lines.append(LATEST_VERSION_LABEL)
            if deleted_at:
                meta_lines.append(_trash_label(deleted_at))
            meta = "\n".join(meta_lines)

            result = f"{header}\n{meta}\n\n{content}"

            if next_chunk is not None:
                result += f"\n\n---\n_More content available. Call read_context with start_chunk={next_chunk} to continue._"

            return result

        except ToolError:
            raise
        except Exception as e:
            raise _unexpected("read the memory item", e)

    # ── Create tools ────────────────────────────────────────────────

    @mcp_app.tool(title="Save text to memory", annotations=_write(destructive=False, idempotent=False))
    async def save_memory(
        profile_id: str,
        content: str,
        title: Optional[str] = None,
        source_platform: str = "unknown",
        description: Optional[str] = None,
    ) -> str:
        """
        Save text content as a new item in a memory bucket.

        Saves to the bucket given by profile_id. Bucket IDs come from
        get_user_memory_buckets; create_memory_bucket creates a new one.
        Returns the new item's title and contextId.

        Credits: most of the cost of a save is generating the title and
        description. A save that includes both `title` and `description`
        costs the minimum of 3 credits at any size. To correct or extend an
        existing item, use replace_context_content instead of saving a second
        copy. Put related notes from one task into one item instead of saving
        many small items. The response confirms the save and returns the
        contextId, so there is no need to call read_context or search_memory
        afterwards to verify it; those calls use credits too.

        Content over 25 KB is stored as a text file and embedded in the
        background; it becomes searchable shortly after the call returns.

        Args:
            profile_id: The ID of the memory bucket to save to (required).
            content: The text content to save.
            title: A short title for this memory (2 to 6 words). If not provided,
                   one is generated automatically from the content.
            source_platform: The name of this MCP client platform
                             (e.g. "claude", "chatgpt", "cursor").
            description: A summary of the content shown in the user's memory list:
                         3 to 5 short bullet points, each on its own line starting
                         with "• ", in the same language as the content. Max 1000
                         characters. If not provided, one is generated automatically.
        """
        token = _require_token()
        profile_id = _require_uuid(profile_id, "profile_id")
        if not content or not content.strip():
            raise ToolError("content must not be empty.")

        # Route by content size — same threshold as the first-party UI and as
        # replace_context_content. ≤ 25 KB goes inline via /add-raw-context;
        # larger payloads go straight to /upload-file (async) so the MCP call
        # doesn't sit on a 20-30s sync embed and risk the client tool-call
        # timeout. The backend's sync ceiling is 500 KB, but we don't want to
        # rely on the 413 fallback below to handle the 25-500 KB band.
        content_bytes = content.encode("utf-8")
        SMALL_ADD_MAX_BYTES = 25_000

        async def upload_as_file(reason: str) -> str:
            ts = datetime.now().strftime("%Y-%m-%d %H-%M")
            filename = f"{title}.txt" if title else f"MCP saved text - {ts}.txt"
            files = {"file": (filename, content_bytes, "text/plain")}
            form = {"profileId": profile_id}
            # Same rule as the inline path: each is used when given, and both together
            # let the backend skip the LLM call, so the save costs only the minimum charge.
            if title and title.strip():
                form["title"] = title.strip()
            if description and description.strip():
                form["description"] = description.strip()
            upload_resp = await http_client.post(
                f"{BACKEND_API_URL}/ai/context/upload-file",
                files=files,
                data=form,
                headers={"Authorization": f"Bearer {token}"},
                timeout=120.0,
            )
            if upload_resp.status_code == 400:
                err = _error_detail(upload_resp) or "rejected by the server"
                raise ToolError(
                    f"Content is too large even as a file ({err}). "
                    f"Split the content into smaller pieces and retry."
                )
            if upload_resp.status_code != 200:
                raise _backend_error(upload_resp, "save the memory as a file")
            data = upload_resp.json()
            ctx_id = data.get("contextId", "unknown")
            final_title = data.get("title", filename)
            final_desc = data.get("description", "")
            result = (
                f"Memory saved as a file ({reason}).\n\n"
                f"- **Title:** {final_title}\n"
                f"- **Filename:** {filename}\n"
                f"- **Context ID:** {ctx_id}\n"
                f"- **Bucket ID:** {profile_id}\n"
                f"- **Status:** Processing in background; embeddings will be searchable shortly."
            )
            if final_desc:
                result += f"\n- **Description:** {final_desc}"
            return result

        try:
            # Big payload: skip the sync path entirely.
            if len(content_bytes) > SMALL_ADD_MAX_BYTES:
                return await upload_as_file(
                    f"content is {len(content_bytes) // 1024} KB, "
                    f"above the {SMALL_ADD_MAX_BYTES // 1024} KB inline threshold"
                )

            body = {
                "profileId": profile_id,
                "context": content,
                "sourcePlatform": f"mcp-{source_platform}",
            }
            if title:
                body["title"] = title
            # Title + description together let the backend skip the LLM call that
            # would otherwise generate them, which is nearly all of the credit cost of a save.
            if description and description.strip():
                body["description"] = description.strip()

            resp = await http_client.post(
                f"{BACKEND_API_URL}/ai/context/add-raw-context",
                json=body,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                },
                timeout=120.0,
            )
            if resp.status_code == 413:
                # Belt-and-suspenders: in case the backend's raw-text ceiling
                # is ever tuned below our 25 KB pre-check, still fall back.
                return await upload_as_file("content exceeded the raw-text size limit")
            if resp.status_code != 200:
                raise _backend_error(resp, "save the memory")

            data = resp.json()
            title = data.get("title", "Untitled")
            ctx_id = data.get("contextId", "unknown")
            desc = data.get("description", "")
            pid = data.get("profileId", profile_id)

            result = f"Memory saved successfully!\n\n"
            result += f"- **Title:** {title}\n"
            result += f"- **Context ID:** {ctx_id}\n"
            result += f"- **Bucket ID:** {pid}\n"
            if desc:
                result += f"- **Description:** {desc}\n"

            return result

        except ToolError:
            raise
        except Exception as e:
            raise _unexpected("save the memory", e)

    @mcp_app.tool(title="Save conversation to memory", annotations=_write(destructive=False, idempotent=False))
    async def save_conversation(
        profile_id: str,
        chat_history: List[ChatMessage],
        title: Optional[str] = None,
        source_platform: str = "unknown",
        description: Optional[str] = None,
    ) -> str:
        """
        Save a conversation (chat history) as a new item in a memory bucket.

        Use only when the user asks to save the conversation. Saves exactly
        the messages passed in chat_history.

        Saves to the bucket given by profile_id. Bucket IDs come from
        get_user_memory_buckets; create_memory_bucket creates a new one.
        Returns the new item's title, contextId and message count.

        Credits: most of the cost of a save is generating the title and
        description. A save that includes both `title` and `description`
        costs the minimum of 3 credits. To keep only an outcome (a decision,
        a summary, a piece of text) rather than the conversation itself, use
        save_memory.

        Args:
            profile_id: The ID of the memory bucket to save to (required).
            chat_history: List of chat messages, each with 'role' ("user" or "assistant")
                          and 'content' (the message text).
            title: Optional custom title for this conversation. If not provided, a title
                   is generated automatically from the conversation content.
            source_platform: The name of this MCP client platform
                             (e.g. "claude", "chatgpt", "cursor").
            description: A summary of the conversation shown in the user's memory
                         list: 2 to 3 plain sentences in the language of the
                         conversation. Max 1000 characters. If not provided, one
                         is generated automatically.
        """
        token = _require_token()
        profile_id = _require_uuid(profile_id, "profile_id")
        if not chat_history:
            raise ToolError("chat_history must contain at least one message.")

        try:
            body = {
                "profileId": profile_id,
                "chatHistory": [msg.model_dump() for msg in chat_history],
                "platform": f"mcp-{source_platform}",
            }
            if title:
                body["title"] = title
            # Title + description together let the backend skip the LLM call that
            # would otherwise generate them, which is nearly all of the credit cost of a save.
            if description and description.strip():
                body["description"] = description.strip()

            resp = await http_client.post(
                f"{BACKEND_API_URL}/ai/context/add-chat-context",
                json=body,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                },
                timeout=120.0,
            )
            if resp.status_code != 200:
                raise _backend_error(resp, "save the conversation")

            data = resp.json()
            title = data.get("title", "Untitled")
            ctx_id = data.get("contextId", "unknown")
            desc = data.get("description", "")
            pid = data.get("profileId", profile_id)
            msg_count = len(chat_history)

            result = f"Conversation saved successfully!\n\n"
            result += f"- **Title:** {title}\n"
            result += f"- **Context ID:** {ctx_id}\n"
            result += f"- **Bucket ID:** {pid}\n"
            result += f"- **Messages:** {msg_count}\n"
            if desc:
                result += f"- **Description:** {desc}\n"

            return result

        except ToolError:
            raise
        except Exception as e:
            raise _unexpected("save the conversation", e)

    @mcp_app.tool(title="Create memory bucket", annotations=_write(destructive=False, idempotent=False))
    async def create_memory_bucket(
        bucket_name: str,
    ) -> str:
        """
        Create a new, empty memory bucket (AI profile) for organizing saved
        content. Returns the new bucket's ID, which save_memory and
        save_conversation accept as profile_id.

        Args:
            bucket_name: A descriptive name for the new bucket (1-200
                characters, non-empty after trim).
        """
        token = _require_token()
        bucket_name = _require_bucket_name(bucket_name, "bucket_name")

        try:
            resp = await http_client.post(
                f"{BACKEND_API_URL}/ai/profile",
                json={"profileName": bucket_name},
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                },
            )
            if resp.status_code not in (200, 201):
                raise _backend_error(resp, "create the memory bucket")

            data = resp.json()
            pid = data.get("id", "unknown")
            name = data.get("profileName", bucket_name)

            return f"Memory bucket created successfully!\n\n- **Name:** {name}\n- **Bucket ID:** {pid}\n\nThis ID can be used with save_memory or save_conversation."

        except ToolError:
            raise
        except Exception as e:
            raise _unexpected("create the memory bucket", e)

    # ── Edit / delete tools ─────────────────────────────────────────

    @mcp_app.tool(title="Edit item title/description", annotations=_write(destructive=True, idempotent=True))
    async def update_context_metadata(
        context_id: str,
        expected_updated_at: str,
        title: Optional[str] = None,
        description: Optional[str] = None,
    ) -> str:
        """
        Update only the title and/or description of a memory item.
        Does not modify content. Instant, costs 1 credit. To change content,
        use replace_context_content.

        expected_updated_at must be the updatedAt value returned by the latest
        read_context call for this item. If it's stale (the item was edited
        since), the call fails with a conflict. Items in the trash (deletedAt
        set in the read_context output) must be restored (restore_context)
        before they can be edited.

        Args:
            context_id: The UUID of the context item to update.
            expected_updated_at: The updatedAt timestamp from the most recent
                read_context call for this item. Used to detect concurrent edits.
            title: New title (optional). Must be a non-empty string if provided.
            description: New description (optional). Empty string clears it.
        """
        token = _require_token()
        context_id = _require_uuid(context_id, "context_id")

        if title is None and description is None:
            raise ToolError("Provide at least one of title or description to update.")
        if title is not None and not title.strip():
            raise ToolError("title must not be empty when provided.")

        body: dict = {"expectedUpdatedAt": expected_updated_at}
        if title is not None:
            body["title"] = title
        if description is not None:
            body["description"] = description

        try:
            resp = await http_client.patch(
                f"{BACKEND_API_URL}/ai/context/{context_id}",
                json=body,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                },
            )

            if resp.status_code == 409:
                raise _conflict_error(_json_body(resp), context_id)
            if resp.status_code == 403:
                raise ToolError("You do not have permission to edit this context item.")
            if resp.status_code == 404:
                raise ToolError(f"Context {context_id} not found.")
            if resp.status_code != 200:
                raise _backend_error(resp, "update the item's title/description")

            data = resp.json()
            if data.get("noop"):
                return "No changes applied — title and description already match the provided values."

            ctx = data.get("context", {})
            new_title = ctx.get("title", "")
            new_desc = ctx.get("description", "")
            new_updated = ctx.get("updatedAt", "")

            lines = [f"Updated context {context_id}:"]
            if title is not None:
                lines.append(f"- title: {new_title!r}")
            if description is not None:
                lines.append(f"- description: {new_desc!r}")
            lines.append(f"- updatedAt: {new_updated}")
            return "\n".join(lines)

        except ToolError:
            raise
        except Exception as e:
            raise _unexpected("update the item's title/description", e)

    @mcp_app.tool(title="Move item to trash", annotations=_write(destructive=True, idempotent=True))
    async def delete_context(
        context_id: str,
        expected_updated_at: str,
    ) -> str:
        """
        Moves the item to trash. It disappears from search and list results
        immediately and can be restored with restore_context within the bucket
        owner's plan restore window. Items past the window are permanently
        removed along with their embeddings.

        expected_updated_at must be the updatedAt value returned by the latest
        read_context call for this item. If it's stale, the call fails with a
        conflict.

        Args:
            context_id: The UUID of the context item to delete.
            expected_updated_at: The updatedAt timestamp from the most recent
                read_context call for this item.
        """
        token = _require_token()
        context_id = _require_uuid(context_id, "context_id")

        try:
            resp = await http_client.request(
                "DELETE",
                f"{BACKEND_API_URL}/ai/context/{context_id}",
                json={"expectedUpdatedAt": expected_updated_at},
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                },
            )

            if resp.status_code == 409:
                raise _conflict_error(_json_body(resp), context_id)
            if resp.status_code == 403:
                raise ToolError("You do not have permission to delete this context item.")
            if resp.status_code == 404:
                raise ToolError(f"Context {context_id} not found (or already deleted).")
            if resp.status_code != 200:
                raise _backend_error(resp, "move the item to trash")

            return (
                f"Context {context_id} moved to trash. It can be restored with "
                f"restore_context within the bucket owner's plan restore window."
            )

        except ToolError:
            raise
        except Exception as e:
            raise _unexpected("move the item to trash", e)

    @mcp_app.tool(title="Restore item from trash", annotations=_write(destructive=False, idempotent=True))
    async def restore_context(context_id: str) -> str:
        """
        Restore a previously deleted (trashed) item back to its bucket.

        Works only on items currently in the trash. Trashed items and their
        contextIds are listed by get_user_memory_buckets or
        list_items_in_memory_bucket with include_trashed=True.

        Restore eligibility depends on the bucket owner's plan; if the item is
        outside the window the tool returns an error naming the plan that
        would still allow recovery.

        Args:
            context_id: The UUID of the trashed context item to restore.
        """
        token = _require_token()
        context_id = _require_uuid(context_id, "context_id")

        try:
            resp = await http_client.post(
                f"{BACKEND_API_URL}/ai/context/{context_id}/restore",
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                },
            )

            if resp.status_code == 403:
                detail = _json_body(resp)
                if detail.get("error") == "OUTSIDE_RESTORE_WINDOW":
                    raise ToolError(_outside_window_message(detail, "item"))
                raise ToolError("You do not have permission to restore this context item.")
            if resp.status_code == 404:
                raise ToolError(f"Context {context_id} not found.")
            if resp.status_code == 400:
                err = _error_detail(resp)
                if "not in the trash" in err.lower():
                    return f"Context {context_id} is not in the trash — nothing to restore."
                raise ToolError(err or "Invalid restore request.")
            if resp.status_code != 200:
                raise _backend_error(resp, "restore the item from trash")

            data = resp.json()
            title = (data.get("context") or {}).get("title") or "(untitled)"
            return f"Restored \"{title}\" (context {context_id}) from trash."

        except ToolError:
            raise
        except Exception as e:
            raise _unexpected("restore the item from trash", e)

    @mcp_app.tool(title="Replace item content", annotations=_write(destructive=True, idempotent=False))
    async def replace_context_content(
        context_id: str,
        content: str,
        expected_updated_at: str,
    ) -> str:
        """
        Replace the entire content of a memory item with new text.
        This re-embeds all chunks and overwrites the existing content.

        Prior content is automatically saved to version history and is
        recoverable within the bucket owner's plan restore window (see
        get_context_versions).

        To add to existing content rather than replace it, pass the combined
        text (current content from read_context plus the new text).

        The item's description is rewritten to match the new text on every
        edit, however small, and this also replaces a description written by
        hand. Only an edit that changes nothing but spaces or empty lines
        keeps it.

        Credits: an edit costs at least 3 credits; writing the new description
        is most of the cost, so make all changes in one edit instead of several
        small ones. Prefer this tool over save_memory when the user corrects or
        extends an item that already exists: it avoids a duplicate item. On
        embedding failure, no credits are charged and the
        original content remains intact.

        expected_updated_at must be the updatedAt value returned by the latest
        read_context call for this item. If it's stale, the call fails with a
        conflict.

        Args:
            context_id: The UUID of the context item to update.
            content: The full new content (replaces existing entirely).
            expected_updated_at: The updatedAt timestamp from the most recent
                read_context call for this item.
        """
        token = _require_token()
        context_id = _require_uuid(context_id, "context_id")

        if not content or not content.strip():
            raise ToolError("content must not be empty.")

        # Every edit goes to /replace-raw-context. The backend decides by size: small
        # text is embedded before it answers (200), larger text is handed to the
        # embedding workers (202). Either way the item stays what it was: a text, a chat
        # or a file with its own name.
        #
        # /file-replace is only for text above that route's size cap (413). It turns the
        # item into a file.
        async def file_replace():
            files = {"file": ("memory.txt", content.encode("utf-8"), "text/plain")}
            data = {"lastSeenUpdatedAt": expected_updated_at}
            return await http_client.post(
                f"{BACKEND_API_URL}/ai/context/{context_id}/file-replace",
                files=files,
                data=data,
                headers={"Authorization": f"Bearer {token}"},
                timeout=180.0,
            )

        try:
            resp = await http_client.post(
                f"{BACKEND_API_URL}/ai/context/{context_id}/replace-raw-context",
                json={"content": content, "lastSeenUpdatedAt": expected_updated_at},
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                },
                timeout=180.0,
            )
            if resp.status_code == 413:
                resp = await file_replace()

            if resp.status_code == 409:
                detail = _json_body(resp)
                err = str(detail.get("error") or "")
                if err.startswith("Context is in the trash"):
                    raise ToolError(
                        f"Cannot replace: context {context_id} is in the trash. "
                        f"Restore it with restore_context before editing."
                    )
                if err.startswith("Embedding in progress"):
                    raise ToolError(
                        "A previous save for this item is still being embedded. "
                        "Wait a few seconds and retry."
                    )
                raise _conflict_error(detail, context_id)
            if resp.status_code == 403:
                raise ToolError("You do not have permission to edit this context item.")
            if resp.status_code == 404:
                raise ToolError(f"Context {context_id} not found.")
            if resp.status_code == 413:
                raise ToolError("Content exceeds the maximum size limit. Split it into multiple items.")
            if resp.status_code == 502:
                raise ToolError("Embedding service failed. The original content was restored (auto-rollback). Retry shortly.")
            if resp.status_code not in (200, 202):
                raise _backend_error(resp, "replace the item's content")

            data = resp.json()

            # Large text (202): backend returned immediately;
            # worker will embed in the background.
            if resp.status_code == 202:
                new_version_id = data.get("currentVersionId")
                new_title = data.get("title", "")
                file_size = data.get("fileSize", "?")
                return (
                    f"Replacement queued for context {context_id}:\n"
                    f"- title: {new_title!r}\n"
                    f"- size: {file_size} bytes\n"
                    f"- newVersionId: {new_version_id}\n"
                    f"- status: queued (the embedding worker will process this in the background)"
                )

            # Sync path (replace-raw-context, 200)
            ctx = data.get("context", {})
            prior_version_id = data.get("priorVersionId")
            new_version_id = data.get("newVersionId")
            new_title = ctx.get("title", "")
            new_size = ctx.get("contentSize", "?")
            new_updated = ctx.get("updatedAt", "")

            lines = [f"Replaced content for context {context_id}:"]
            lines.append(f"- title: {new_title!r}")
            lines.append(f"- contentSize: {new_size} bytes")
            lines.append(f"- updatedAt: {new_updated}")
            if prior_version_id:
                lines.append(
                    f"- prior version archived as {prior_version_id} (restorable with "
                    f"restore_context_to_version within the bucket owner's plan restore window)"
                )
            if new_version_id:
                lines.append(f"- newVersionId: {new_version_id}")
            return "\n".join(lines)

        except ToolError:
            raise
        except Exception as e:
            raise _unexpected("replace the item's content", e)

    # ── Version history & sharing (read-only) ───────────────────────

    @mcp_app.tool(title="List item versions", annotations=READ_ONLY)
    async def get_context_versions(context_id: str) -> str:
        """
        List the version history of a saved item.

        Returns each version's id, version number(s), edit timestamp, who
        edited it, title at that point, and whether it can be restored right
        now under the bucket owner's plan (with the upgrade plan needed when
        it's outside the current window).

        Version numbers never change. Restoring an earlier version gives it a
        new, higher number and it keeps its old one, so an entry can list
        several (for example "v4 (also v1)"). For "what was in version N",
        read the entry that lists vN.

        read_context_version fetches the content of one version, and
        restore_context_to_version makes a historical version current again.

        Args:
            context_id: The UUID of the saved item whose history to fetch.
        """
        token = _require_token()
        context_id = _require_uuid(context_id, "context_id")

        try:
            resp = await http_client.get(
                f"{BACKEND_API_URL}/ai/context/{context_id}/versions",
                headers={"Authorization": f"Bearer {token}"},
            )
            if resp.status_code == 404:
                raise ToolError(f"Context {context_id} not found.")
            if resp.status_code != 200:
                raise _backend_error(resp, "list the item's versions")

            data = resp.json() or {}
            versions = data.get("versions") or []
            current_id = data.get("currentVersionId")
            if not versions:
                return f"No version history for context {context_id}."

            lines = [
                f"Version history for context {context_id} ({len(versions)} entries):",
                "Version numbers never change. A version that was restored keeps its old number and also gets a new, higher one, so one entry can list several numbers; \"version N\" means the entry that lists vN.",
                "Entries are ordered by when they last became current, so the bottom one is not necessarily the first version. The first (original) version is v1.",
            ]
            if not any(1 in (v.get("versionNums") or [v.get("versionNum")]) for v in versions):
                lines.append("v1 is no longer kept, so the text of the first version cannot be read.")
            for v in versions:
                vid = v.get("id", "?")
                vnum = v.get("versionNum")
                # A version restored at some point carries more than one number.
                other_nums = [n for n in (v.get("versionNums") or []) if n != vnum]
                vlabel = f"v{vnum}" if vnum is not None else "unnumbered (a save that has not finished, or was not kept)"
                if other_nums:
                    vlabel += " (also " + ", ".join(f"v{n}" for n in other_nums) + ")"
                edited_at = v.get("editedAt", "?")
                eb = (v.get("editedBy") or {})
                who = eb.get("name") or eb.get("email") or "unknown"
                src = v.get("editSource") or ""
                is_current = vid == current_id
                restorable = v.get("isRestorable")
                title = v.get("title") or "(untitled)"
                flags = []
                if is_current:
                    flags.append("CURRENT")
                if 1 in (v.get("versionNums") or [vnum]):
                    flags.append("FIRST VERSION")
                if v.get("restoredFromVersionNum") is not None:
                    flags.append(f"restored from v{v.get('restoredFromVersionNum')}")
                if not is_current:
                    if restorable:
                        flags.append("restorable")
                    else:
                        age = v.get("ageDays", "?")
                        window = v.get("windowDays", "?")
                        min_plan = v.get("minPlanRequired")
                        tag = f"outside window ({age}d > {window}d"
                        if min_plan:
                            tag += f"; needs {min_plan}"
                        tag += ")"
                        flags.append(tag)
                flag_str = f" [{', '.join(flags)}]" if flags else ""
                line = f"- {vlabel} (id: {vid}){flag_str}: {title}"
                line += f"\n  editedAt: {edited_at} by {who}"
                if src:
                    line += f" via {src}"
                lines.append(line)
            return "\n".join(lines)

        except ToolError:
            raise
        except Exception as e:
            raise _unexpected("list the item's versions", e)

    @mcp_app.tool(title="Read an item version", annotations=READ_ONLY)
    async def read_context_version(
        context_id: str,
        version_id: str,
        start_char: int = 0,
        max_chars: int = 40000,
    ) -> str:
        """
        Read the content of a specific historical version of a saved item.

        The version_id comes from get_context_versions. The current version is
        also readable. Cleanup tombstones and versions whose content could not
        be recovered return empty content.

        The text comes in pages of max_chars characters. When there is more,
        the output ends with the start_char to pass for the next page. Read
        further pages only when the task needs them: each call uses a small
        fixed number of the user's credits.

        The output is labelled "Version: LATEST" or "Version: NOT THE LATEST",
        plus "IN THE TRASH" when the item is deleted. An earlier version is not
        the item's current content: use it for questions about the item's
        history, and say that it is an earlier version when you use it.

        Args:
            context_id: The UUID of the saved item.
            version_id: The UUID of the specific version snapshot.
            start_char: Character position to start reading from (default: 0).
            max_chars: Maximum characters to return in this call
                (default: 40000, at most 200000).
        """
        token = _require_token()
        context_id = _require_uuid(context_id, "context_id")
        version_id = _require_uuid(version_id, "version_id")

        try:
            resp = await http_client.get(
                f"{BACKEND_API_URL}/ai/context/{context_id}/versions/{version_id}/content",
                params={
                    "offset": max(0, start_char),
                    "limit": max_chars if max_chars > 0 else 40000,
                },
                headers={"Authorization": f"Bearer {token}"},
            )
            if resp.status_code == 404:
                raise ToolError(f"Version {version_id} not found for context {context_id}.")
            if resp.status_code != 200:
                raise _backend_error(resp, "read the item version")

            d = resp.json() or {}
            title = d.get("title") or "(untitled)"
            edited_at = d.get("editedAt") or "?"
            content = d.get("content") or ""

            # The stored summary is left out of a read: the text follows, and a model can
            # mistake the summary for the text.
            header = f"**{title}**"
            header += f"\neditedAt: {edited_at}"
            number_label = _version_number_label(d.get("versionNums"))
            if number_label:
                header += f"\n{number_label}"
            if d.get("isCurrent") is True:
                header += f"\n{LATEST_VERSION_LABEL}"
            elif d.get("isCurrent") is False:
                header += f"\n{NOT_LATEST_VERSION_LABEL}"
            if d.get("deletedAt"):
                header += f"\n{_trash_label(d.get('deletedAt'))}"
            total_chars = d.get("totalChars")
            next_offset = d.get("nextOffset")
            page_start = d.get("offset") or 0
            if not content:
                if total_chars and page_start >= total_chars:
                    return f"{header}\n\n(no more content: this version has {total_chars} characters)"
                return f"{header}\n\n(this version has no stored content)"
            if isinstance(total_chars, int):
                header += f"\nCharacters: {page_start}-{next_offset if next_offset is not None else total_chars} of {total_chars}"
            result = f"{header}\n\n{content}"
            if next_offset is not None:
                result += (
                    f"\n\n---\n_More content available. Call read_context_version with "
                    f"start_char={next_offset} to continue._"
                )
            return result

        except ToolError:
            raise
        except Exception as e:
            raise _unexpected("read the item version", e)

    @mcp_app.tool(title="Show bucket activity", annotations=READ_ONLY)
    async def get_bucket_activity(bucket_id: str, limit: int = 20) -> str:
        """
        Show recent activity in a memory bucket: items created, edited,
        renamed, moved, deleted and restored, with who did each and when.
        Requires viewer, editor or owner access on the bucket.

        Args:
            bucket_id: The UUID of the bucket whose activity to fetch.
            limit: Maximum events to return (default 20, capped at 50).
        """
        token = _require_token()
        bucket_id = _require_uuid(bucket_id, "bucket_id")

        try:
            effective_limit = max(1, min(50, int(limit) if limit else 20))
            resp = await http_client.get(
                f"{BACKEND_API_URL}/ai/activity/profile/{bucket_id}",
                params={"limit": str(effective_limit)},
                headers={"Authorization": f"Bearer {token}"},
            )
            if resp.status_code == 404:
                raise ToolError(f"Bucket {bucket_id} not found or you do not have access.")
            if resp.status_code != 200:
                raise _backend_error(resp, "fetch bucket activity")

            d = resp.json() or {}
            events = d.get("activities") or []
            total = d.get("total", len(events))
            if not events:
                return f"No recent activity in bucket {bucket_id}."

            lines = [f"Activity in bucket {bucket_id} ({len(events)} of {total} shown):"]
            for ev in events:
                when = ev.get("createdAt", "?")
                action = ev.get("action", "?")
                actor = (ev.get("actor") or {})
                who = actor.get("name") or actor.get("email") or "unknown"
                tgt_type = ev.get("targetType") or ""
                tgt_id = ev.get("targetId") or ""
                suffix = ""
                if tgt_type:
                    suffix = f" — {tgt_type}"
                    if tgt_id:
                        suffix += f" {tgt_id}"
                meta = ev.get("metadata") or {}
                if action == "context_version_restored" and meta.get("restoredFromVersionNum") is not None:
                    suffix += f" (went back to v{meta['restoredFromVersionNum']}"
                    if meta.get("restoredAsVersionNum") is not None:
                        suffix += f", now also v{meta['restoredAsVersionNum']}"
                    suffix += ")"
                lines.append(f"- {when}: {who} {action}{suffix}")
            return "\n".join(lines)

        except ToolError:
            raise
        except Exception as e:
            raise _unexpected("fetch bucket activity", e)

    @mcp_app.tool(title="Show who can access a bucket", annotations=READ_ONLY)
    async def get_bucket_access(bucket_id: str) -> str:
        """
        List the users who have access to a memory bucket and their role
        (editor or viewer). Owner-only: the call fails with "not found" if the
        caller doesn't own the bucket.

        Granting and revoking access is not available through this server;
        it is done in Memory Studio.

        Args:
            bucket_id: The UUID of the bucket whose access list to fetch.
        """
        token = _require_token()
        bucket_id = _require_uuid(bucket_id, "bucket_id")

        try:
            resp = await http_client.get(
                f"{BACKEND_API_URL}/ai/profile/{bucket_id}/access",
                headers={"Authorization": f"Bearer {token}"},
            )
            if resp.status_code == 404:
                raise ToolError(f"Bucket {bucket_id} not found, or you are not its owner.")
            if resp.status_code != 200:
                raise _backend_error(resp, "fetch the bucket's access list")

            d = resp.json() or {}
            shares = d.get("shares") or []
            # Only the owner can call this, so the caller is the owner.
            owner_line = "- You (owner)"
            if not shares:
                return (
                    f"Access list for bucket {bucket_id}:\n{owner_line}\n"
                    f"It is not shared with anyone else yet."
                )

            lines = [f"Access list for bucket {bucket_id} (owner + {len(shares)} collaborator(s)):", owner_line]
            for s in shares:
                user = (s.get("user") or {})
                who = user.get("name") or user.get("email") or user.get("wallet") or "unknown user"
                role = s.get("role", "?")
                created = s.get("createdAt", "?")
                lines.append(f"- {who} ({role}) — added {created}")
            return "\n".join(lines)

        except ToolError:
            raise
        except Exception as e:
            raise _unexpected("fetch the bucket's access list", e)

    # ── Copy, move, roll back, rename, duplicate ────────────────────

    @mcp_app.tool(title="Copy item to another bucket", annotations=_write(destructive=False, idempotent=False))
    async def copy_context(
        context_id: str,
        target_bucket_id: str,
        expected_updated_at: str,
    ) -> str:
        """
        Copy a saved item into a different bucket. The original stays in
        place; a new contextId is created in the target. Re-embedding happens
        in the background, and the copy becomes searchable once it finishes.

        expected_updated_at must be the updatedAt value returned by the latest
        read_context call for this item; if it's stale, the call fails with a
        conflict instead of copying an outdated snapshot.

        Args:
            context_id: The UUID of the item to copy.
            target_bucket_id: The UUID of the destination bucket. Requires
                editor or owner access on it.
            expected_updated_at: The updatedAt timestamp from the most recent
                read_context call for this item.
        """
        token = _require_token()
        context_id = _require_uuid(context_id, "context_id")
        target_bucket_id = _require_uuid(target_bucket_id, "target_bucket_id")

        try:
            resp = await http_client.post(
                f"{BACKEND_API_URL}/ai/context/{context_id}/copy",
                json={
                    "targetProfileId": target_bucket_id,
                    "expectedUpdatedAt": expected_updated_at,
                },
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                },
            )

            if resp.status_code == 403:
                raise ToolError("You do not have permission to copy into the target bucket.")
            if resp.status_code == 404:
                raise ToolError(f"Context {context_id} not found.")
            if resp.status_code == 409:
                detail = _json_body(resp)
                err = str(detail.get("error") or "")[:300]
                if "trash" in err.lower():
                    raise ToolError(f"Context {context_id} is in the trash. Restore it with restore_context before copying.")
                if "embedding" in err.lower() or "error state" in err.lower():
                    raise ToolError(f"Source memory cannot be copied right now: {err}")
                raise _conflict_error(detail, context_id)
            if resp.status_code == 507:
                raise ToolError("The target bucket's owner has no storage left. Free space or upgrade the plan, then retry.")
            if resp.status_code not in (200, 202):
                raise _backend_error(resp, "copy the item")

            d = resp.json() or {}
            # The backend returns the queued copy as {"context": {...}}.
            new_id = (d.get("context") or {}).get("contextId") or d.get("newContextId") or d.get("contextId") or "?"
            return (
                f"Copy queued. New context {new_id} created in target bucket {target_bucket_id}. "
                f"It will become searchable once the embedding worker finishes."
            )

        except ToolError:
            raise
        except Exception as e:
            raise _unexpected("copy the item", e)

    @mcp_app.tool(title="Move item to another bucket", annotations=_write(destructive=True, idempotent=True))
    async def move_context(context_id: str, target_bucket_id: str) -> str:
        """
        Move a saved item from its current bucket to a different one.
        The contextId stays the same; only the parent bucket changes, and no
        re-embedding is needed. The item can be moved back the same way.

        Args:
            context_id: The UUID of the item to move.
            target_bucket_id: The UUID of the destination bucket. Requires
                editor access on the source and editor or owner access on the
                target.
        """
        token = _require_token()
        context_id = _require_uuid(context_id, "context_id")
        target_bucket_id = _require_uuid(target_bucket_id, "target_bucket_id")

        try:
            resp = await http_client.patch(
                f"{BACKEND_API_URL}/ai/context/{context_id}/move",
                json={"targetProfileId": target_bucket_id},
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                },
            )

            if resp.status_code == 403:
                raise ToolError("You do not have permission to move this item (need editor on source, editor/owner on target).")
            if resp.status_code == 404:
                raise ToolError(f"Context {context_id} not found.")
            if resp.status_code == 409:
                err = _error_detail(resp)
                if err == "SOURCE_BUSY_COPYING":
                    raise ToolError("This memory is currently being copied. Retry in a moment.")
                if "trash" in err.lower():
                    raise ToolError(f"Context {context_id} is in the trash. Restore it with restore_context before moving.")
                if "embedding" in err.lower():
                    raise ToolError("Source memory is still embedding; retry in a moment.")
                raise ToolError(f"Move did not complete: {err or 'concurrent change'}. Reload and retry.")
            if resp.status_code != 200:
                raise _backend_error(resp, "move the item")

            d = resp.json() or {}
            if d.get("unchanged"):
                return f"Context {context_id} is already in bucket {target_bucket_id} — nothing to move."
            return f"Moved context {context_id} into bucket {target_bucket_id}."

        except ToolError:
            raise
        except Exception as e:
            raise _unexpected("move the item", e)

    @mcp_app.tool(title="Roll item back to a version", annotations=_write(destructive=True, idempotent=False))
    async def restore_context_to_version(
        context_id: str,
        version_id: str,
        expected_updated_at: str,
    ) -> str:
        """
        Roll back the content of a saved item to one of its historical
        versions. The current content is archived to version history (still
        recoverable within the bucket owner's plan restore window) and the
        chosen version becomes current. No re-embedding is needed.

        version_id comes from get_context_versions. expected_updated_at must
        be the updatedAt value returned by the latest read_context call for
        this item; if it's stale, the call fails with a conflict.

        Args:
            context_id: The UUID of the saved item.
            version_id: The UUID of the historical version to make current.
            expected_updated_at: The updatedAt timestamp from the most recent
                read_context call for this item.
        """
        token = _require_token()
        context_id = _require_uuid(context_id, "context_id")
        version_id = _require_uuid(version_id, "version_id")

        try:
            resp = await http_client.post(
                f"{BACKEND_API_URL}/ai/context/{context_id}/versions/{version_id}/restore",
                json={"lastSeenUpdatedAt": expected_updated_at},
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                },
            )

            if resp.status_code == 403:
                detail = _json_body(resp)
                if detail.get("error") == "OUTSIDE_RESTORE_WINDOW":
                    raise ToolError(_outside_window_message(detail, "version"))
                raise ToolError("You do not have permission to restore versions of this item.")
            if resp.status_code == 404:
                raise ToolError(f"Version {version_id} not found for context {context_id}.")
            if resp.status_code == 400:
                err = _error_detail(resp)
                if "tombstone" in err.lower() or "no content" in err.lower():
                    raise ToolError(f"Version {version_id} cannot be restored (it has no stored content).")
                raise ToolError(f"{err or 'Invalid restore request'}.")
            if resp.status_code == 409:
                detail = _json_body(resp)
                err = str(detail.get("error") or "")
                if err == "SOURCE_BUSY_COPYING":
                    raise ToolError("This memory is currently being copied. Retry in a moment.")
                if "trash" in err.lower():
                    raise ToolError(f"Context {context_id} is in the trash. Restore it with restore_context before reverting versions.")
                raise _conflict_error(detail, context_id)
            if resp.status_code != 200:
                raise _backend_error(resp, "roll the item back to the version")

            return f"Restored context {context_id} to version {version_id}. The prior content is archived to history."

        except ToolError:
            raise
        except Exception as e:
            raise _unexpected("roll the item back to the version", e)

    @mcp_app.tool(title="Rename bucket", annotations=_write(destructive=True, idempotent=True))
    async def rename_bucket(bucket_id: str, new_name: str) -> str:
        """
        Rename a memory bucket. Only the owner can rename; the new name must
        be unique among the owner's buckets.

        Args:
            bucket_id: The UUID of the bucket to rename.
            new_name: New name (1-200 characters, non-empty after trim).
        """
        token = _require_token()
        bucket_id = _require_uuid(bucket_id, "bucket_id")
        new_name = _require_bucket_name(new_name, "new_name")

        try:
            resp = await http_client.put(
                f"{BACKEND_API_URL}/ai/profile/{bucket_id}",
                json={"profileName": new_name},
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                },
            )

            if resp.status_code == 404:
                raise ToolError(f"Bucket {bucket_id} not found, or you don't own it (only owners can rename).")
            if resp.status_code == 409:
                raise ToolError(f"A bucket named {new_name!r} already exists. Pick a different name.")
            if resp.status_code == 400:
                raise ToolError(f"{_error_detail(resp) or 'Invalid rename request'}.")
            if resp.status_code != 200:
                raise _backend_error(resp, "rename the bucket")

            d = resp.json() or {}
            return f"Renamed bucket to {d.get('profileName', new_name)!r} (id: {bucket_id})."

        except ToolError:
            raise
        except Exception as e:
            raise _unexpected("rename the bucket", e)

    @mcp_app.tool(title="Duplicate bucket", annotations=_write(destructive=False, idempotent=False))
    async def duplicate_bucket(
        source_bucket_id: str,
        new_name: Optional[str] = None,
    ) -> str:
        """
        Create a new bucket that is a full copy of an existing one. Every item
        is copied in the background; the original bucket is untouched.

        Cost: duplicating consumes storage equal to the source bucket on the
        owner's plan and may incur re-embedding credits — 1 credit for every
        item copied (a 200-item bucket costs 200 credits). Item counts per
        bucket are listed by get_user_memory_buckets.

        Args:
            source_bucket_id: The UUID of the bucket to duplicate.
            new_name: Optional explicit name (1-200 characters). If omitted,
                an auto-suffixed name like "<source name> (2)" is derived.
        """
        token = _require_token()
        source_bucket_id = _require_uuid(source_bucket_id, "source_bucket_id")
        if new_name is not None and new_name.strip():
            new_name = _require_bucket_name(new_name, "new_name")
        else:
            new_name = None

        try:
            body: dict = {}
            if new_name:
                body["newName"] = new_name
            resp = await http_client.post(
                f"{BACKEND_API_URL}/ai/profile/{source_bucket_id}/duplicate",
                json=body,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                },
            )

            if resp.status_code == 404:
                raise ToolError(f"Bucket {source_bucket_id} not found.")
            if resp.status_code == 409:
                err = _error_detail(resp)
                if err == "BUCKET_NAME_TAKEN":
                    raise ToolError(f"A bucket named {new_name!r} already exists. Pick a different name or omit it for an auto-suffixed name.")
                if err == "NAME_SUFFIX_EXHAUSTED":
                    raise ToolError("Could not derive a unique auto-name. Provide an explicit new_name.")
                raise ToolError(f"{err or 'Concurrent change'}. Reload and retry.")
            if resp.status_code == 507:
                raise ToolError("Not enough storage on the plan to duplicate this bucket. Free space or upgrade, then retry.")
            if resp.status_code not in (200, 201, 202):
                raise _backend_error(resp, "duplicate the bucket")

            d = resp.json() or {}
            # The backend answers {bucket: {id, name, itemCount}, queuedAsync: [...], ...}.
            bucket = d.get("bucket") or {}
            new_bid = bucket.get("id") or "?"
            resolved_name = bucket.get("name") or new_name or "?"
            queued = len(d.get("queuedAsync") or []) or bucket.get("itemCount")
            queued_str = f" Queuing {queued} item(s) to copy in the background." if queued else ""
            return (
                f"Duplication started. New bucket {resolved_name!r} (id: {new_bid}) created.{queued_str} "
                f"Items become searchable as the worker finishes."
            )

        except ToolError:
            raise
        except Exception as e:
            raise _unexpected("duplicate the bucket", e)
