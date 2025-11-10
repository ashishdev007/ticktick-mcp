import json
import logging
import subprocess
from datetime import datetime, timedelta
from typing import Dict, List, Any

from ..app import mcp
from ..ticktick_client import TickTickClient
from ..google_calendar_client import GoogleCalendarClient
from ..utils import format_project, get_now_in_user_timezone, get_today_in_user_timezone, format_date_for_display
from .ticktick import initialize_client as init_ticktick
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
        try:
            client = GoogleCalendarClient()
            if not client.authenticate():
                logger.error("Failed to authenticate with Google Calendar")
                return False
            google_calendar = client
        except Exception as e:
            logger.error(f"Exception while initializing Google Calendar client: {e}", exc_info=True)
            return False

    return True

def _event_declined(event: Dict[str, Any]) -> bool:
    if 'attendees' in event:
        user_attendee = next((att for att in event['attendees'] if att.get('self')), None)
        return user_attendee and user_attendee.get('responseStatus') == 'declined'
    return False

@mcp.tool()
async def get_tasks_and_events_for_date(iso_date_with_timezone: str) -> str:
    """
    Get tasks and events for a specific date. The iso_date_with_timezone must have a timezone 

    Args:
        iso_date_with_timezone: Date to get tasks and events for in ISO format with timezone (e.g., 2025-11-06T00:00:00-05:00)

    Returns:
        List of tasks and events
    """

    global google_calendar
    if google_calendar is None:
        if not initialize_clients():
            return "Error: Failed to initialize Google Calendar client. \
                Ensure the user knows that we were not able to get events from gcal and \
                    that the output of this tool call might be incomplete."

    dt = datetime.fromisoformat(iso_date_with_timezone.replace('Z', '+00:00'))

    # If no timezone info, add user's timezone
    if dt.tzinfo is None:
        from .ticktick import USER_TIMEZONE
        if USER_TIMEZONE:
            dt = dt.replace(tzinfo=USER_TIMEZONE)
        else:
            # Fallback to UTC if somehow timezone is not initialized
            from zoneinfo import ZoneInfo
            dt = dt.replace(tzinfo=ZoneInfo("UTC"))
    
    midnight = dt.replace(hour=0, minute=0, second=0, microsecond=0)

    # Get calendar events
    events = google_calendar.get_events_in_range(midnight, midnight + timedelta(days=1))
    events = [e for e in events if not _event_declined(e)]
    
    
    # Calculate days from today for TickTick tasks
    from .ticktick import USER_TIMEZONE
    now = get_now_in_user_timezone()
    target_date = midnight.replace(tzinfo=USER_TIMEZONE) if midnight.tzinfo is None else midnight
    days_diff = (target_date.date() - now.date()).days
    
    # Get TickTick tasks for that day
    tasks_result = await ticktick_api.get_tasks_in_day(iso_date_with_timezone)
    
    # Format the output
    output = f"📅 Tasks and Events for {midnight.strftime('%A, %B %d, %Y')}\n"
    output += "=" * 60 + "\n\n"
    
    # Add calendar events section if any exist
    if events:
        sorted_events = sorted(events, key=lambda e: e.get('start', ''))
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
    else:
        output += "📆 No calendar events found\n\n"
    
    # Add TickTick tasks section
    output += "✅ TickTick Tasks\n"
    output += "-" * 60 + "\n"
    output += tasks_result
    
    return output
