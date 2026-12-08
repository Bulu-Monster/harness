# https://www.youtube.com/watch?v=s7ZzkdvCMDY

from typing import Any
import inspect
import json
from dotenv import load_dotenv
from pathlib import Path
import anthropic
import os

# CONSTANTS

ASSISTANT_COLOR = "\033[34m"
YOU_COLOR = "\033[32m"
DEBUG_COLOR = "\033[33m"
RESET_COLOR = "\033[0m"
DEBUG = False

load_dotenv()

client = anthropic.Anthropic(api_key=os.environ["API_KEY"])
# claude-haiku-5-5

SYSTEM_PROMPT = """
You are a helpful coding assistant whose goal is to help complete coding tasks.
- Ideally make the responses brief, simple, and concise without any formatting when having a conversation.
- For the coding part, favor simplicity above all else. Always keep it stupidly simple.

You have access to a series of tools you can execute. Here are the tools you have access to:

{tool_list_str}

when you want to use a tool reply with exactly one line in the format: `tool: TOOL_NAME({{JSON_ARGS}})
Use compact single-line JSON with double quotes. After receiving a tool_result(...) message you should continue with the task.
If no tools needed, respond normally.
"""


def resolve_abs_path(path_str: str) -> Path:
    path = Path(path_str).expanduser().resolve()
    return path


# 3 core basic tools of a harness


def read_file_tool(file_name: str) -> dict[str, Any]:
    """
    Gets the full content of a file provided by the user.
    :param filename: The name of the file to read.
    :return: The full content of the file
    """

    full_path = resolve_abs_path(file_name)

    if not full_path.exists():
        return {
            "error": f"{full_path} does not exist",
        }

    if not full_path.is_file():
        return {
            "error": f"{full_path} is not a file",
        }

    try:
        content = full_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        return {
            "error": f"Could not read: {full_path}: {e}",
        }

    return {"file_path": str(full_path), "content": content}


def list_files_tool(path: str) -> dict[str, Any]:
    """
    List the files in a directory provided by the user.
    :param path: The path to the directory to list files from.
    :return: A list of files in the directory.
    """

    full_path = resolve_abs_path(path)
    all_files = []

    for item in full_path.iterdir():
        all_files.append(
            {"filename": item.name, "type": "file" if item.is_file() else "dir"}
        )

    return {"path": str(full_path), "files": all_files}


def edit_file_tool(path: str, old_str: str, new_str: str) -> dict[str, Any]:
    """
    Replaces first occurrence of old_str with new_str in file. If old str is empty,
    creates/overwrite file with new_str.
    :param path: The path to the file to edit.
    :param old_str: The string to replace.
    :param new_str: The string to replace with.
    :return: A dictionary with the path to the file and action taken.
    """

    full_path = resolve_abs_path(path)
    if old_str == "":
        full_path.write_text(new_str, encoding="utf-8")
        return {"path": str(full_path), "action": "created_file"}

    original = full_path.read_text(encoding="utf-8")
    if original.find(old_str) == -1:
        return {"path": str(full_path), "action": "old_str not found"}

    edited = original.replace(old_str, new_str, 1)
    full_path.write_text(edited, encoding="utf-8")

    return {"path": str(full_path), "action": "edited"}


TOOL_REGISTRY = {
    "read_file": read_file_tool,
    "list_files": list_files_tool,
    "edit_file": edit_file_tool,
}

# Loop
# 1. Issue prompt
# 2. LLM responsds, mentions if it needs a tool
# 3. Execute tool call if needed or keep the conversation going
# 4. Loop


def get_tool_str_representation(tool_name: str) -> str:
    tool = TOOL_REGISTRY[tool_name]
    return f"""
    Name: {tool_name}
    Description: {tool.__doc__}
    Signature: {inspect.signature(tool)}
    """


def get_full_system_prompt() -> str:
    tools_str = ""
    for tool_name in TOOL_REGISTRY:
        tools_str += f"\nTOOL {'=' * 14}" + get_tool_str_representation(tool_name)
        tools_str += f"{'=' * 15}\n"

    return SYSTEM_PROMPT.format(tool_list_str=tools_str)


def extract_tool_invocations(text: str) -> list[tuple[str, dict[str, Any]]]:
    """
    Return list of (tool_name, args) requested in 'tool': name({...})' lines.
    The parser expects single-line, compact JSON in parentheses.
    """
    invocations = []

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line.startswith("tool:"):
            continue
        try:
            call = line[5:].strip()
            name, rest = call.split("(", 1)
            if not rest.endswith(")"):
                continue

            json_str = rest.removesuffix(")")
            args = json.loads(json_str)
            invocations.append((name, args))
        except Exception as e:
            print(f"Error: extract_tool_invocation - {e}")
            continue

    return invocations


def execute_llm_call(conversation: list[dict[str, str]]):
    response = client.messages.create(
        model="claude-haiku-5-5",
        max_tokens=2000,
        system=get_full_system_prompt(),
        messages=conversation,
    )

    for block in response.content:
        if block.type == "text":
            return block.text

    return ""


def run_coding_agent_loop():
    if DEBUG:
        print(get_full_system_prompt())

    conversation = []

    while True:
        try:
            user_input = input(f"\n{YOU_COLOR}YOU{RESET_COLOR}: ")
        except (KeyboardInterrupt, EOFError):
            break
        conversation.append({"role": "user", "content": user_input.strip()})

        while True:
            assistant_response = execute_llm_call(conversation)
            tool_invocations = extract_tool_invocations(assistant_response)

            # no tools
            if not tool_invocations:
                print(
                    f"\n{ASSISTANT_COLOR}ASSISTANT{RESET_COLOR}: {assistant_response}"
                )
                conversation.append(
                    {
                        "role": "assistant",
                        "content": assistant_response,
                    }
                )
                break

            # have tools
            conversation.append(
                {
                    "role": "assistant",
                    "content": assistant_response,
                }
            )

            # match the tool call
            for name, args in tool_invocations:
                if DEBUG:
                    print(
                        f"\n{DEBUG_COLOR}DEBUG{RESET_COLOR}: tool_invocation: ({name}, {args})"
                    )

                try:
                    tool = TOOL_REGISTRY[name]
                    result = tool(**args)
                except Exception as e:
                    result = {"error": str(e)}

                conversation.append(
                    {"role": "user", "content": f"tool_result({json.dumps(result)})"}
                )


if __name__ == "__main__":
    print("\nBULU IGINT")
    run_coding_agent_loop()
