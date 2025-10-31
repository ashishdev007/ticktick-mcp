from datetime import datetime, date, timezone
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

def format_task(task: Dict) -> str:
    """Formats a task dictionary into a readable string."""
    task_id = task.get('id', 'N/A')
    title = task.get('title', 'N/A')
    project_id = task.get('projectId', 'N/A')

    start_date = format_date_for_display(task.get('startDate'))
    due_date = format_date_for_display(task.get('dueDate'))
    completed_time = format_date_for_display(task.get('completedTime'))

    priority_map = {0: "None", 1: "Low", 3: "Medium", 5: "High"}
    priority = priority_map.get(task.get('priority'), "Unknown")

    status_map = {0: "Active", 1: "Completed"}
    status = status_map.get(task.get('status'), "Unknown")

    return (f"ID: {task_id}\n"
            f"Title: {title}\n"
            f"Project ID: {project_id}\n"
            f"Start Date: {start_date}\n"
            f"Due Date: {due_date}\n"
            f"Completed: {completed_time}\n"
            f"Priority: {priority}\n"
            f"Status: {status}")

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
