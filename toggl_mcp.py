from datetime import datetime
from zoneinfo import ZoneInfo
from mcp.server.fastmcp import FastMCP
from toggle_api import TogglApi

mcp = FastMCP("toggl")
client = TogglApi()

def _now() -> str:
    return datetime.now(ZoneInfo("America/New_York")).isoformat()


@mcp.resource("toggl://now")
def now_resource():
    """Get the current datetime in America/New_York"""
    return _now()

@mcp.tool()
def now() -> str:
    """Get a list of existing tags being used in Toggl. Cached daily."""
    return _now()


def _get_tags() -> str:
    tags = client.get_tags(names_only=True)
    return f'Existing Tags: {tags}'

@mcp.resource("toggl://tags")
def get_tags_resource():
    """Get a list of existing tags being used in Toggl. Cached daily."""
    return _get_tags()

@mcp.tool()
def get_tags() -> str:
    """Get a list of existing tags being used in Toggl. Cached daily."""
    return _get_tags()

def _get_entry_descriptions():
    entries = client.get_entries(names_only=True)
    return f'Existing Time Entry Descriptions: {entries}'


@mcp.resource("toggl://entries")
def get_entry_descriptions_resource():
    """Get a list of existing time entry descriptions being used in Toggl. Cached daily."""
    return _get_entry_descriptions()

@mcp.tool()
def get_entry_descriptions():
    """Get a list of existing time entry descriptions being used in Toggl. Cached daily."""
    return _get_entry_descriptions()


@mcp.tool()
def create_time_entry(start_time: str, end_time: str, description: str, tag: str) -> str:
    """
    Logs a new time entry into Toggl.
    LLM Notes:
    - Always use the get_tags tool first to find a matching existing tag before calling this tool.
    - Always check with get_entry_descriptions tool to see if there's a very similar description that exists and use that as the description.

    @param start_time the start datetime in ET (New York) e.g., "2026-03-07T07:30:00"
    @param end_time the end datetime in ET (New York) e.g., "2026-03-07T07:30:00"
    @param description the activity performed e.g., "Walked dog"
    @param tag the tag associated with the entry e.g., "chore"
    @returns a time entry object. Make sure to review it for what was actually added.
    """
    mcpResp = ''
    try:
        apiResp = client.post_entry(description, tag, start_time, end_time)
        mcpResp = f"""
            Successfully posted time entry
            API Client response: {apiResp}
            """.strip()
    except Exception as e:
        mcpResp = f'Failed to post time entry. Exception: {e}'
    
    return mcpResp

if __name__ == "__main__":
    mcp.run()