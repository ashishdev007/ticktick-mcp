import json
import logging
import subprocess
from datetime import datetime
from typing import Dict, List, Any

from ..app import mcp
from ..ticktick_client import TickTickClient
from ..google_calendar_client import GoogleCalendarClient
from ..utils import format_task, format_project, get_now_in_user_timezone, get_today_in_user_timezone, format_date_for_display
from .ticktick import _is_task_overdue, _is_task_due_today, initialize_client as init_ticktick
from . import ticktick as ticktick_api

# Set up logging
logger = logging.getLogger(__name__)

# Create TickTick client
ticktick = None

# Create Google Calendar client
google_calendar = None

def initialize_clients():
    """Initialize both TickTick and Google Calendar clients."""
    global ticktick, google_calendar

    # Initialize TickTick client if needed
    if ticktick is None:
        from .ticktick import initialize_client as init_ticktick
        init_ticktick()

    # Initialize Google Calendar client if needed
    if google_calendar is None:
        google_calendar = GoogleCalendarClient()
        if not google_calendar.authenticate():
            logger.warning("Failed to authenticate with Google Calendar")
            return False

    return True

def _get_calendar_events(calendar_email: str = "ashish.dev@salesforce.com") -> List[Dict[str, Any]]:
    """
    Get today's calendar events from Google Calendar.

    Args:
        calendar_email: Email address of the calendar to fetch events from

    Returns:
        List of calendar event dictionaries
    """
    global google_calendar

    try:
        # Initialize Google Calendar client if not already done
        if google_calendar is None:
            if not initialize_clients():
                return []

        # Import USER_TIMEZONE from ticktick module
        from .ticktick import USER_TIMEZONE

        # Fetch events using user's timezone
        events = google_calendar.get_todays_events(calendar_id=calendar_email, user_timezone=USER_TIMEZONE)
        return events

    except Exception as e:
        logger.warning(f"Error getting Google Calendar events: {e}")
        return []

@mcp.tool()
async def get_overview_of_today() -> str:
    """
    Get an overview of today's tasks including overdue tasks and calendar events.
    Fetches TickTick tasks via AppleScript and calendar events from Google Calendar API.
    
    Note: This tool requires the TickTick macOS app to be installed and running.
    """
    try:
        # Execute the AppleScript command for TickTick
        result = subprocess.run(
            ['osascript', '-e', 'tell application "TickTick" to today tasks'],
            capture_output=True,
            text=True,
            timeout=10
        )

        if result.returncode != 0:
            error_msg = result.stderr.strip()
            if "Application isn't running" in error_msg or "Application can't be found" in error_msg:
                return "Error: TickTick app is not running or not installed. Please make sure TickTick is installed and running on your Mac."
            return f"Error executing AppleScript: {error_msg}"

        # Parse the JSON output from TickTick
        try:
            data = json.loads(result.stdout.strip())
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse AppleScript output: {e}")
            return f"Error parsing TickTick response. Output was: {result.stdout[:200]}"

        # Get calendar events from Google Calendar
        calendar_events = _get_calendar_events()

        # Format the output
        if not data and not calendar_events:
            return "No tasks or calendar events found for today."

        output = "📅 Today's Overview\n"
        output += "=" * 60 + "\n\n"

        # Add calendar events section if any exist
        if calendar_events:
            sorted_events = sorted(calendar_events, key=lambda e: e.get('start', ''))
            output += f"📆 Calendar Events ({len(sorted_events)} events)\n"
            output += "-" * 60 + "\n"

            for i, event in enumerate(sorted_events, 1):
                title = event.get('title', 'Untitled Event')
                start = event.get('start', '')
                end = event.get('end', '')
                location = event.get('location', '')
                status = event.get('status', '')

                # Format the time range
                try:
                    if 'T' in start:
                        start_dt = datetime.fromisoformat(start.replace('Z', '+00:00'))
                        end_dt = datetime.fromisoformat(end.replace('Z', '+00:00'))
                        time_range = f"{start_dt.strftime('%I:%M %p')} - {end_dt.strftime('%I:%M %p')}"
                    else:
                        time_range = "All day"
                except:
                    time_range = f"{start} - {end}"

                # Add status indicator
                status_symbol = ""
                if status == "confirmed":
                    status_symbol = "✓ "
                elif status == "tentative":
                    status_symbol = "? "
                elif status == "cancelled":
                    status_symbol = "✗ "

                output += f"  {i}. {status_symbol}{title}\n"
                output += f"     ⏰ {time_range}\n"

                if location:
                    output += f"     📍 {location}\n"

                output += "\n"

            output += "\n"

        # Add TickTick tasks
        total_tasks = 0
        if data:
            for group in data:
                group_name = group.get('name', 'Unknown')
                tasks = group.get('tasks', [])

                # Count tasks
                task_count = len(tasks)
                total_tasks += task_count

                # Add group header
                if group_name == "Overdue":
                    output += f"⚠️  {group_name} ({task_count} tasks)\n"
                elif group_name == "Today":
                    output += f"📌 {group_name} ({task_count} tasks)\n"
                else:
                    output += f"📋 {group_name} ({task_count} tasks)\n"

                output += "-" * 60 + "\n"

                if not tasks:
                    output += "  No tasks\n\n"
                    continue

                # Sort tasks by priority (high to low)
                sorted_tasks = sorted(tasks, key=lambda t: t.get('priority', 0), reverse=True)

                for i, task in enumerate(sorted_tasks, 1):
                    title = task.get('title', 'Untitled')
                    priority = task.get('priority', 0)
                    project_id = task.get('projectId', '')
                    task_id = task.get('id', '')
                    start_date = task.get('startDate', '')

                    # Priority symbol
                    priority_symbol = ""
                    if priority == 5:
                        priority_symbol = "🔴 "
                    elif priority == 3:
                        priority_symbol = "🟡 "
                    elif priority == 1:
                        priority_symbol = "🔵 "

                    # Format task line
                    output += f"  {i}. {priority_symbol}{title}\n"

                    # Add metadata
                    if project_id and not project_id.startswith('inbox'):
                        output += f"     Project: {project_id}\n"

                    if start_date:
                        # Use our timezone-aware formatter
                        formatted_date = format_date_for_display(start_date)
                        output += f"     Start: {formatted_date}\n"

                    if task_id:
                        output += f"     ID: {task_id}\n"

                    output += "\n"

                output += "\n"

        # Add summary
        output += "=" * 60 + "\n"
        output += f"📆 Calendar events: {len(calendar_events)}\n"
        output += f"✅ Tasks requiring attention: {total_tasks}\n"

        return output

    except subprocess.TimeoutExpired:
        return "Error: AppleScript command timed out. TickTick app may not be responding."
    except FileNotFoundError:
        return "Error: osascript command not found. This tool only works on macOS."
    except Exception as e:
        logger.error(f"Error in get_overview_of_today: {e}")
        return f"Error getting today's overview: {str(e)}"
