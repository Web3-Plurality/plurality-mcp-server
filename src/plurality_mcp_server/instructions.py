"""Text the server returns as `instructions` when a client connects.

ChatGPT reads it together with the tool descriptions; other clients may ignore
it. Rules that matter for one tool belong in that tool's description. OpenAI
advises putting the most important details in the first 512 characters, so how
to find and read things comes first. The text leaves the decision when to save
to the user and the agent.
"""

SERVER_INSTRUCTIONS = """\
AI Context Flow is the user's own memory, shared across their AI apps: notes, documents and saved conversations, in buckets by project, client or topic.

Finding things:
- By meaning: search_memory. Reliable only for English queries.
- By name, or in another language: get_user_memory_buckets, then match titles and descriptions. It shows up to 10 items per bucket; list_items_in_memory_bucket shows all.
- Open an item: read_context. For long items, read only the part you need.

Changing things:
- save_memory adds a new item to a bucket. replace_context_content changes the content of an existing one.
- When a tool takes expected_updated_at, pass the updatedAt from a fresh read_context call.
- Some buckets are shared with other people. The user's role decides what they can change; viewers can only read.
"""
