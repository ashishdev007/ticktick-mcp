from datetime import datetime, date, timedelta, timezone
from typing import Dict, Optional


def get_now_in_user_timezone() -> datetime:
    """Get current datetime in user's configured timezone."""
    # Import dynamically to get the initialized value
    from .api.ticktick import USER_TIMEZONE
    
    if USER_TIMEZONE is None:
        # Fallback to UTC if somehow timezone is not initialized
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo("UTC"))
    
    return datetime.now(USER_TIMEZONE)

def get_today_in_user_timezone() -> date:
    """Get today's date in user's configured timezone."""
    return get_now_in_user_timezone().date()

def format_date_for_display(date_str: Optional[str], format_str: str = '%b %d, %I:%M %p') -> str:
    """
    Convert a date string from TickTick API to user's timezone and format it for display.
    """
    if not date_str:
        return "Not set"

    try:
        # Import dynamically to get the initialized value
        from .api.ticktick import USER_TIMEZONE
        
        # Parse the UTC date from TickTick API
        dt_utc = datetime.fromisoformat(date_str.replace('+0000', '+00:00'))

        # Convert to user's local timezone
        if USER_TIMEZONE:
            dt_local = dt_utc.astimezone(USER_TIMEZONE)
        else:
            # Fallback: keep as UTC
            dt_local = dt_utc

        return dt_local.strftime(format_str)
    except (ValueError, TypeError):
        return "Invalid date format"


def format_unix_date_for_display(unix_timestamp: Optional[int], format_str: str = '%b %d, %I:%M %p') -> str:
    """
    Convert a Unix timestamp (milliseconds) to a specified timezone and format it for display.
    
    Args:
        unix_timestamp: Unix timestamp in milliseconds (as used by TickTick API)
        timezone_str: Timezone string (e.g., 'America/New_York', 'UTC')
        format_str: Format string for datetime display
        
    Returns:
        Formatted date string or "Not set" if timestamp is None
    """
    if not unix_timestamp:
        return "Not set"
    
    try:
        from .api.ticktick import USER_TIMEZONE
        
        # Parse the UTC date from TickTick API
        dt_utc = datetime.fromtimestamp(unix_timestamp / 1000, tz=timezone.utc)

        # Convert to user's local timezone
        if USER_TIMEZONE:
            dt_local = dt_utc.astimezone(USER_TIMEZONE)
        else:
            # Fallback: keep as UTC
            dt_local = dt_utc

        return dt_local.strftime(format_str)
    except (ValueError, TypeError, KeyError):
        return "Invalid date format"


def format_project(project: Dict) -> str:
    """Format a project into a human-readable string."""
    formatted = f"Name: {project.get('name', 'No name')}\n"
    formatted += f"ID: {project.get('id', 'No ID')}\n"

    # Add color if available
    if project.get('color'):
        formatted += f"Color: {project.get('color')}\n"

    # Add view mode if available
    if project.get('viewMode'):
        formatted += f"View Mode: {project.get('viewMode')}\n"

    # Add closed status if available
    if 'closed' in project:
        formatted += f"Closed: {'Yes' if project.get('closed') else 'No'}\n"

    # Add kind if available
    if project.get('kind'):
        formatted += f"Kind: {project.get('kind')}\n"

    return formatted

def iso_to_unix_timestamp(iso_string):
    """
    Convert ISO 8601 string to Unix timestamp. If no timezone is specified, it is assumed to be in your local timezone.
    
    Args:
        iso_string: ISO 8601 formatted string
    
    Returns:
        Unix timestamp (float)
    """


    from .api.ticktick import USER_TIMEZONE
    # Try parsing with timezone info first
    dt = datetime.fromisoformat(iso_string.replace('Z', '+00:00'))
    
    # If no timezone info, handle accordingly
    if dt.tzinfo is None:
        if USER_TIMEZONE:
            dt = dt.replace(tzinfo=USER_TIMEZONE)
        else:
            # Fallback: keep as UTC
            dt = dt.replace(tzinfo=timezone.utc)
    
    return int(dt.timestamp() * 1000)
        

def is_date_in_day(target_day, given_date) -> bool:
    """
    Checks if the given date falls in the target day

    Args:
        target_day: ISO 8601 formatted string with time zone
        given_date: ISO 8601 formatted string with time zone
    
    Returns:
        True if given_date falls on the same calendar day as target_day (in target_day's timezone)
    
    Raises:
        ValueError: If either date string doesn't have timezone information
    """
    # Parse both date strings
    target_dt = datetime.fromisoformat(target_day.replace('Z', '+00:00'))
    given_dt = datetime.fromisoformat(given_date.replace('Z', '+00:00'))
    
    # Check if both have timezone info
    if target_dt.tzinfo is None:
        raise ValueError(f"target_day must have timezone information: {target_day}")
    if given_dt.tzinfo is None:
        raise ValueError(f"given_date must have timezone information: {given_date}")
    
    # Convert given_date to the timezone of target_day
    given_dt_in_target_tz = given_dt.astimezone(target_dt.tzinfo)
    
    # Check if they fall on the same calendar day
    return (target_dt.year == given_dt_in_target_tz.year and
            target_dt.month == given_dt_in_target_tz.month and
            target_dt.day == given_dt_in_target_tz.day)

def is_date_before_day(target_day: str, given_date: Optional[str]) -> bool:
    """
    Checks if the given date is on or before target_day

    Args:
        target_day: ISO 8601 formatted string with time zone
        given_date: ISO 8601 formatted string with time zone (can be None)
    
    Returns:
        True if given_date is on or before the calendar day of target_day (in target_day's timezone)
        False if given_date is None
    
    Raises:
        ValueError: If either date string doesn't have timezone information
    """
    if given_date is None:
        return False
    
    # Parse both date strings
    target_dt = datetime.fromisoformat(target_day.replace('Z', '+00:00'))
    given_dt = datetime.fromisoformat(given_date.replace('Z', '+00:00'))
    
    # Check if both have timezone info
    if target_dt.tzinfo is None:
        raise ValueError(f"target_day must have timezone information: {target_day}")
    if given_dt.tzinfo is None:
        raise ValueError(f"given_date must have timezone information: {given_date}")
    
    # Convert given_date to the timezone of target_day
    given_dt_in_target_tz = given_dt.astimezone(target_dt.tzinfo)
    
    # Get the start of the target day (midnight)
    target_day_start = target_dt.replace(hour=0, minute=0, second=0, microsecond=0)
    
    # Get the end of the target day (just before midnight of next day)
    target_day_end = target_day_start + timedelta(days=1)
    
    # Check if given_date is before or during the target day
    return given_dt_in_target_tz < target_day_end