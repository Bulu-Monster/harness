# Harness

A minimal coding-agent harness built around an Anthropic LLM. It runs a simple interactive loop where the model can use a small set of tools to inspect and edit local files.

## What it does

- Chats with you in the terminal
- Lets the model request tool calls in a simple `tool: name({...})` format
- Executes requested tools and feeds results back into the conversation
- Repeats until the task is complete

## Built-in tools

- `read_file` — read the contents of a file
- `list_files` — list entries in a directory
- `edit_file` — replace text in a file, or create/overwrite a file

## Setup

Requires Python 3.14+ and an Anthropic API key.

```bash
uv sync
```

Create a `.env` file with your API key:

```env
API_KEY=your_api_key_here
```

## Run

```bash
uv run python src/main.py
```

## Notes

This is a small learning project focused on the core mechanics of an agent harness: prompt + tool definitions + tool execution loop.