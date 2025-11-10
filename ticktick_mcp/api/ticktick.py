import os
import logging
from datetime import datetime, timezone
from typing import Dict, List, Any, Optional, Callable
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

from ..app import mcp
from ..ticktick_client import TickTickClient
from ..utils import format_project, get_now_in_user_timezone, is_date_before_day, is_date_in_day, iso_to_unix_timestamp
from ..models.task import Task

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Create TickTick client
ticktick = None

# Create Google Calendar client
google_calendar = None

# Timezone configuration
USER_TIMEZONE = None

def ensure_timezone_initialized():
    """
    Lightweight initialization of just the USER_TIMEZONE.
    This is fast and doesn't make any API calls.
    """
    global USER_TIMEZONE
    
    if USER_TIMEZONE is not None:
        return True
    
    try:
        # Check if .env file exists
        load_dotenv()

        # Initialize timezone
        tz_name = os.getenv("TICKTICK_TIMEZONE", "").strip()
        if tz_name:
            try:
                USER_TIMEZONE = ZoneInfo(tz_name)
                logger.info(f"Using timezone: {tz_name}")
            except Exception as e:
                logger.warning(f"Invalid timezone '{tz_name}' in TICKTICK_TIMEZONE, using system local timezone. Error: {e}")
                USER_TIMEZONE = None

        if USER_TIMEZONE is None:
            # Use system's local timezone
            from tzlocal import get_localzone
            try:
                USER_TIMEZONE = get_localzone()
                logger.info(f"Using system local timezone: {USER_TIMEZONE}")
            except Exception as e:
                logger.warning(f"Failed to detect system timezone, falling back to UTC. Error: {e}")
                USER_TIMEZONE = ZoneInfo("UTC")
        
        return True
    except Exception as e:
        logger.error(f"Failed to initialize timezone: {e}")
        # Set a fallback so we don't keep trying
        USER_TIMEZONE = ZoneInfo("UTC")
        return False

def initialize_client():
    global ticktick, USER_TIMEZONE
    try:
        # First ensure timezone is initialized
        ensure_timezone_initialized()

        # Check if we have valid credentials
        if os.getenv("TICKTICK_ACCESS_TOKEN") is None:
            logger.error("No access token found in .env file. Please run 'uv run -m ticktick_mcp.cli auth' to authenticate.")
            return False

        # Initialize the client
        ticktick = TickTickClient()
        logger.info("TickTick client initialized successfully")

        # Test API connectivity
        projects = ticktick.get_projects()
        if 'error' in projects:
            logger.error(f"Failed to access TickTick API: {projects['error']}")
            logger.error("Your access token may have expired. Please run 'uv run -m ticktick_mcp.cli auth' to refresh it.")
            return False

        logger.info(f"Successfully connected to TickTick API with {len(projects)} projects")
        return True
    except Exception as e:
        logger.error(f"Failed to initialize TickTick client: {e}")
        return False


### Improved Task MCP Tools

# Helper Functions

PRIORITY_MAP = {0: "None", 1: "Low", 3: "Medium", 5: "High"}


def _validate_task_data(task_data: Dict[str, Any], task_index: int) -> Optional[str]:
    """
    Validate a single task's data for batch creation.

    Returns:
        None if valid, error message string if invalid
    """
    # Check required fields
    if 'title' not in task_data or not task_data['title']:
        return f"Task {task_index + 1}: 'title' is required and cannot be empty"

    if 'project_id' not in task_data or not task_data['project_id']:
        return f"Task {task_index + 1}: 'project_id' is required and cannot be empty"

    # Validate priority_x if provided
    priority_x = task_data.get('priority_x')
    if priority_x is not None and priority_x not in [0, 1, 3, 5]:
        return f"Task {task_index + 1}: Invalid priority_x {priority_x}. Must be 0 (None), 1 (Low), 3 (Medium), or 5 (High)"

    # Validate dates if provided
    for date_field in ['start_date', 'due_date']:
        date_str = task_data.get(date_field)
        if date_str:
            try:
                # Try to parse the date to validate it
                # Handle both with and without timezone info
                if date_str.endswith('Z'):
                    datetime.fromisoformat(date_str.replace("Z", "+00:00"))
                elif '+' in date_str or date_str.endswith(('00', '30')):
                    datetime.fromisoformat(date_str)
                else:
                    # Assume local timezone if no timezone specified
                    datetime.fromisoformat(date_str)
            except ValueError:
                return f"Task {task_index + 1}: Invalid {date_field} format '{date_str}'. Use ISO format: YYYY-MM-DDTHH:mm:ss or with timezone"

    return None

def _parse_and_convert_date_to_utc(date_str: str) -> Optional[str]:
    """
    Parse a date string and convert it to UTC for sending to TickTick.
    If the date string doesn't contain timezone information, it is assumed to be
    in the user's configured timezone.
    """
    if not date_str:
        return None

    try:
        # Handle Z suffix for UTC
        if date_str.endswith('Z'):
            dt = datetime.fromisoformat(date_str[:-1] + '+00:00')
        # Check for existing timezone info
        elif '+' in date_str or '-' in date_str[10:]:
            dt = datetime.fromisoformat(date_str)
        else:
            # No timezone, assume user's local timezone
            dt = datetime.fromisoformat(date_str).replace(tzinfo=USER_TIMEZONE)

        # Convert to UTC and format for TickTick API
        return dt.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S+0000')
    except ValueError:
        raise ValueError(f"Invalid date format '{date_str}'. Use ISO format like 'YYYY-MM-DDTHH:MM:SS'")


def _get_project_tasks_by_filter(projects: List[Dict], filter_func: Callable, filter_name: str) -> str:
    """
    Helper function to filter tasks across all projects.

    Args:
        projects: List of project dictionaries
        filter_func: Function that takes a Task object and returns True if it matches the filter
        filter_name: Name of the filter for output formatting

    Returns:
        Formatted string of filtered tasks
    """
    if not projects:
        return "No projects found."

    result = f"Found {len(projects)} projects:\n\n"

    for i, project in enumerate(projects, 1):
        if project.get('closed'):
            continue

        project_id = project.get('id', 'No ID')
        project_data = ticktick.get_project_with_data(project_id)
        tasks: List[Task] = project_data.get('tasks', [])


        def task_tree_matches(task: Task, a_filter: Callable) -> bool:
            """Recursively check if a task or any of its subtasks match the filter."""
            if a_filter(task):
                return True
            for subtask in task.subtasks:
                if task_tree_matches(subtask, a_filter):
                    return True
            return False

        # Filter tasks using the provided function
        filtered_tasks = [task for task in tasks if task_tree_matches(task, filter_func)]

        if len(filtered_tasks) == 0: 
            continue

        result += f"Project {project.get('name', project_id)} with {len(filtered_tasks)} tasks '{filter_name}':\n"
        result += f"{format_project(project)}"

        for t, task in enumerate(filtered_tasks, 1):
            result += f"Task {t}:\n{str(task)}\n"

        result += "\n\n"

    return result

# MCP Tools

@mcp.tool()
async def get_projects() -> str:
    """Get all projects from TickTick."""
    if not ticktick:
        if not initialize_client():
            return "Failed to initialize TickTick client. Please check your API credentials."

    try:
        projects = ticktick.get_projects()
        if 'error' in projects:
            return f"Error fetching projects: {projects['error']}"

        if not projects:
            return "No projects found."

        result = f"Found {len(projects)} projects:\n\n"
        for i, project in enumerate(projects, 1):
            result += f"Project {i}:\n" + format_project(project) + "\n"

        return result
    except Exception as e:
        logger.error(f"Error in get_projects: {e}")
        return f"Error retrieving projects: {str(e)}"

@mcp.tool()
async def get_project(project_id: str) -> str:
    """
    Get details about a specific project.

    Args:
        project_id: ID of the project
    """
    if not ticktick:
        if not initialize_client():
            return "Failed to initialize TickTick client. Please check your API credentials."

    try:
        project = ticktick.get_project(project_id)
        if 'error' in project:
            return f"Error fetching project: {project['error']}"

        return format_project(project)
    except Exception as e:
        logger.error(f"Error in get_project: {e}")
        return f"Error retrieving project: {str(e)}"

@mcp.tool()
async def get_project_tasks(project_id: str) -> str:
    """
    Get all tasks in a specific project.

    Args:
        project_id: ID of the project
    """
    if not ticktick:
        if not initialize_client():
            return "Failed to initialize TickTick client. Please check your API credentials."

    try:
        project_data = ticktick.get_project_with_data(project_id)
        if 'error' in project_data:
            return f"Error fetching project data: {project_data['error']}"

        tasks: List[Task] = project_data.get('tasks', [])
        if not tasks:
            return f"No tasks found in project '{project_data.get('project', {}).get('name', project_id)}'."

        result = f"Found {len(tasks)} tasks in project '{project_data.get('project', {}).get('name', project_id)}':\n\n"
        for i, task in enumerate(tasks, 1):
            result += f"Task {i}:\n" + str(task) + "\n"

        return result
    except Exception as e:
        logger.error(f"Error in get_project_tasks: {e}")
        return f"Error retrieving project tasks: {str(e)}"

@mcp.tool()
async def get_task(project_id: str, task_id: str) -> str:
    """
    Get details about a specific task.

    Args:
        project_id: ID of the project
        task_id: ID of the task
    """
    if not ticktick:
        if not initialize_client():
            return "Failed to initialize TickTick client. Please check your API credentials."

    try:
        task = ticktick.get_task(project_id, task_id)
        if 'error' in task:
            return f"Error fetching task: {task['error']}"

        return str(task)
    except Exception as e:
        logger.error(f"Error in get_task: {e}")
        return f"Error retrieving task: {str(e)}"

@mcp.tool()
async def create_task(
    title: str,
    project_id: str,
    description: str = None,
    kind: str = 'TEXT',
    checklist_items: List[str] = None,
    start_date: str = None,
    due_date: str = None,
    priority_x: int = 0
) -> str:
    """
    Create a new task in TickTick.

    Args:
        title: Task title (string, required)
        project_id: ID of the project to add the task to (string, required)
        description: Task description (string, optional). For TEXT tasks, this is stored as content. For CHECKLIST tasks, this is stored as desc.
        kind: Task kind - either 'TEXT' or 'CHECKLIST' (string, optional, defaults to 'TEXT')
        checklist_items: List of checklist item titles (list of strings, optional, only used for CHECKLIST tasks)
        start_date: Start date in ISO format (string: YYYY-MM-DDTHH:MM:SS or with timezone, optional). If no timezone is specified, it is assumed to be in your local timezone
        due_date: Due date in ISO format (string: YYYY-MM-DDTHH:MM:SS or with timezone, optional). If no timezone is specified, it is assumed to be in your local timezone
        priority_x: Priority level (integer: 0=None, 1=Low, 3=Medium, 5=High, optional, defaults to 0). Pass as a plain number like 3, not as a string
    """
    if not ticktick:
        if not initialize_client():
            return "Failed to initialize TickTick client. Please check your API credentials."

    # Convert priority_x to int (handles string, float, etc.)
    try:
        priority_x = int(priority_x)
    except (ValueError, TypeError):
        return f"Invalid priority_x value: {priority_x}. Must be an integer (0, 1, 3, or 5)."

    # Validate priority_x
    if priority_x not in [0, 1, 3, 5]:
        return "Invalid priority_x. Must be 0 (None), 1 (Low), 3 (Medium), or 5 (High)."

    # Validate kind
    if kind not in ['TEXT', 'CHECKLIST']:
        return "Invalid kind. Must be 'TEXT' or 'CHECKLIST'."

    try:
        # Parse and convert dates to UTC if provided
        converted_start_date = None
        converted_due_date = None

        if start_date:
            try:
                converted_start_date = _parse_and_convert_date_to_utc(start_date)
            except ValueError as e:
                return str(e)

        if due_date:
            try:
                converted_due_date = _parse_and_convert_date_to_utc(due_date)
            except ValueError as e:
                return str(e)

        # Prepare task parameters based on kind
        content_param = None
        desc_param = None
        items_param = None

        if description:
            if kind == 'CHECKLIST':
                desc_param = description
            else:
                content_param = description

        if checklist_items and kind == 'CHECKLIST':
            # Convert checklist items to the format expected by the API
            items_param = [{"title": item, "status": 0} for item in checklist_items]

        task = ticktick.create_task(
            title=title,
            project_id=project_id,
            content=content_param,
            desc=desc_param,
            kind=kind,
            items=items_param,
            start_date=converted_start_date,
            due_date=converted_due_date,
            priority=priority_x
        )

        if 'error' in task:
            return f"Error creating task: {task['error']}"

        return f"Task created successfully:\n\n" + str(task)
    except Exception as e:
        logger.error(f"Error in create_task: {e}")
        return f"Error creating task: {str(e)}"

@mcp.tool()
async def update_task(
    task_id: str,
    project_id: str,
    title: str = None,
    checklist_items: List[str] = None,
    start_date: str = None,
    due_date: str = None,
    priority_x: int = None,
    time_zone: str = None,
    is_all_day: bool = None,
    reminders: List[str] = None,
    repeat_flag: str = None
) -> str:
    """
    Update an existing task in TickTick.

    Args:
        task_id: ID of the task to update (string)
        project_id: ID of the project the task belongs to (string)
        title: New task title (string, optional)
        checklist_items: New list of checklist item titles (list of strings, optional, replaces entire checklist for CHECKLIST tasks)
        start_date: New start date in ISO format (string: YYYY-MM-DDTHH:MM:SS or with timezone, optional). If no timezone is specified, it is assumed to be in your local timezone
        due_date: New due date in ISO format (string: YYYY-MM-DDTHH:MM:SS or with timezone, optional). If no timezone is specified, it is assumed to be in your local timezone
        priority_x: New priority level (integer: 0=None, 1=Low, 3=Medium, 5=High, optional). Pass as a plain number like 3, not as a string
        time_zone: Timezone for the task (string in IANA format, e.g., "America/New_York", optional). If not provided, uses the configured timezone
        is_all_day: Whether this is an all-day task (boolean: true or false, optional)
        reminders: List of reminder strings (list of strings, optional)
        repeat_flag: Repeat configuration (string, optional)
    """
    if not ticktick:
        if not initialize_client():
            return "Failed to initialize TickTick client. Please check your API credentials."

    # Convert priority_x to int (handles string, float, etc.)
    if priority_x is not None:
        try:
            priority_x = int(priority_x)
        except (ValueError, TypeError):
            return f"Invalid priority_x value: {priority_x}. Must be an integer (0, 1, 3, or 5)."

    # Validate priority_x if provided
    if priority_x is not None and priority_x not in [0, 1, 3, 5]:
        return "Invalid priority_x. Must be 0 (None), 1 (Low), 3 (Medium), or 5 (High)."

    # Convert is_all_day to bool
    if is_all_day is not None:
        is_all_day = _to_bool(is_all_day)

    try:
        # Parse and convert dates to UTC if provided
        converted_start_date = None
        converted_due_date = None

        if start_date:
            try:
                converted_start_date = _parse_and_convert_date_to_utc(start_date)
            except ValueError as e:
                return str(e)

        if due_date:
            try:
                converted_due_date = _parse_and_convert_date_to_utc(due_date)
            except ValueError as e:
                return str(e)

        # Use configured timezone if none provided
        task_timezone = time_zone
        if task_timezone is None and USER_TIMEZONE:
            task_timezone = str(USER_TIMEZONE)

        # Prepare update parameters
        items_param = None

        # For description updates, we need to know the current task kind
        # If kind is being updated, use that; otherwise get current task

        if checklist_items is not None:
            # Convert checklist items to the format expected by the API
            items_param = [{"title": item, "status": 0} for item in checklist_items]

        task = ticktick.update_task(
            task_id=task_id,
            project_id=project_id,
            title=title,
            items=items_param,
            start_date=converted_start_date,
            due_date=converted_due_date,
            priority=priority_x,
            time_zone=task_timezone,
            is_all_day=is_all_day,
            reminders=reminders,
            repeat_flag=repeat_flag
        )

        if 'error' in task:
            return f"Error updating task: {task['error']}"

        return f"Task updated successfully:\n\n" + str(task)
    except Exception as e:
        logger.error(f"Error in update_task: {e}")
        return f"Error updating task: {str(e)}"

@mcp.tool()
async def complete_task(project_id: str, task_id: str) -> str:
    """
    Mark a task as complete.

    Args:
        project_id: ID of the project
        task_id: ID of the task
    """
    if not ticktick:
        if not initialize_client():
            return "Failed to initialize TickTick client. Please check your API credentials."

    try:
        result = ticktick.complete_task(project_id, task_id)
        if 'error' in result:
            return f"Error completing task: {result['error']}"

        return f"Task {task_id} marked as complete."
    except Exception as e:
        logger.error(f"Error in complete_task: {e}")
        return f"Error completing task: {str(e)}"

@mcp.tool()
async def delete_task(project_id: str, task_id: str) -> str:
    """
    Delete a task.

    Args:
        project_id: ID of the project
        task_id: ID of the task
    """
    if not ticktick:
        if not initialize_client():
            return "Failed to initialize TickTick client. Please check your API credentials."

    try:
        result = ticktick.delete_task(project_id, task_id)
        if 'error' in result:
            return f"Error deleting task: {result['error']}"

        return f"Task {task_id} deleted successfully."
    except Exception as e:
        logger.error(f"Error in delete_task: {e}")
        return f"Error deleting task: {str(e)}"

@mcp.tool()
async def create_project(
    name: str,
    color: str = "#F18181",
    view_mode: str = "list"
) -> str:
    """
    Create a new project in TickTick.

    Args:
        name: Project name
        color: Color code (hex format) (optional)
        view_mode: View mode - one of list, kanban, or timeline (optional)
    """
    if not ticktick:
        if not initialize_client():
            return "Failed to initialize TickTick client. Please check your API credentials."

    # Validate view_mode
    if view_mode not in ["list", "kanban", "timeline"]:
        return "Invalid view_mode. Must be one of: list, kanban, timeline."

    try:
        project = ticktick.create_project(
            name=name,
            color=color,
            view_mode=view_mode
        )

        if 'error' in project:
            return f"Error creating project: {project['error']}"

        return f"Project created successfully:\n\n" + format_project(project)
    except Exception as e:
        logger.error(f"Error in create_project: {e}")
        return f"Error creating project: {str(e)}"

@mcp.tool()
async def delete_project(project_id: str) -> str:
    """
    Delete a project.

    Args:
        project_id: ID of the project
    """
    if not ticktick:
        if not initialize_client():
            return "Failed to initialize TickTick client. Please check your API credentials."

    try:
        result = ticktick.delete_project(project_id)
        if 'error' in result:
            return f"Error deleting project: {result['error']}"

        return f"Project {project_id} deleted successfully."
    except Exception as e:
        logger.error(f"Error in delete_project: {e}")
        return f"Error deleting project: {str(e)}"

@mcp.tool()
async def get_all_tasks() -> str:
    """Get all tasks from TickTick. Ignores closed projects."""
    if not ticktick:
        if not initialize_client():
            return "Failed to initialize TickTick client. Please check your API credentials."

    try:
        projects = ticktick.get_projects()
        if 'error' in projects:
            return f"Error fetching projects: {projects['error']}"

        def all_tasks_filter(task: 'Task') -> bool:
            return True  # Include all tasks

        return _get_project_tasks_by_filter(projects, all_tasks_filter, "included")

    except Exception as e:
        logger.error(f"Error in get_all_tasks: {e}")
        return f"Error retrieving projects: {str(e)}"

@mcp.tool()
async def get_tasks_by_priority(priority_id: int) -> str:
    """
    Get all tasks from TickTick by priority. Ignores closed projects.

    Args:
        priority_id: Priority of tasks to retrieve (integer: 0=None, 1=Low, 3=Medium, 5=High). Pass as a plain number like 3, not as a string
    """
    if not ticktick:
        if not initialize_client():
            return "Failed to initialize TickTick client. Please check your API credentials."

    # Convert priority_id to int (handles string, float, etc.)
    try:
        priority_id = int(priority_id)
    except (ValueError, TypeError):
        return f"Invalid priority_id value: {priority_id}. Must be an integer."

    if priority_id not in PRIORITY_MAP:
        return f"Invalid priority_id. Valid values: {list(PRIORITY_MAP.keys())}"

    try:
        projects = ticktick.get_projects()
        if 'error' in projects:
            return f"Error fetching projects: {projects['error']}"

        def priority_filter(task: 'Task') -> bool:
            return task.priority == priority_id

        priority_name = f"{PRIORITY_MAP[priority_id]} ({priority_id})"
        return _get_project_tasks_by_filter(projects, priority_filter, f"priority '{priority_name}'")

    except Exception as e:
        logger.error(f"Error in get_tasks_by_priority: {e}")
        return f"Error retrieving projects: {str(e)}"

@mcp.tool()
async def get_overdue_tasks() -> str:
    """Get all overdue tasks from TickTick. Ignores closed projects."""
    if not ticktick:
        if not initialize_client():
            return "Failed to initialize TickTick client. Please check your API credentials."

    try:
        projects = ticktick.get_projects()
        if 'error' in projects:
            return f"Error fetching projects: {projects['error']}"

        def overdue_filter(task: 'Task') -> bool:
            return task.is_overdue

        return _get_project_tasks_by_filter(projects, overdue_filter, "overdue")

    except Exception as e:
        logger.error(f"Error in get_overdue_tasks: {e}")
        return f"Error retrieving projects: {str(e)}"

@mcp.tool()
async def get_tasks_due_in_days(days: int) -> str:
    """
    Get all tasks from TickTick that are due in exactly X days. Ignores closed projects.

    To get tasks due today, set days to 0.
    To get tasks due tomorrow, set days to 1.

    Args:
        days: Number of days from today (integer: 0=today, 1=tomorrow, etc.). Pass as a plain number like 0, not as a string
    """
    if not ticktick:
        if not initialize_client():
            return "Failed to initialize TickTick client. Please check your API credentials."

    # Convert days to int (handles string, float, etc.)
    try:
        days = int(days)
    except (ValueError, TypeError):
        return f"Invalid days value: {days}. Must be an integer."

    if days < 0:
        return "Days must be a non-negative integer."

    try:
        projects = ticktick.get_projects()
        if 'error' in projects:
            return f"Error fetching projects: {projects['error']}"

        def days_filter(task: 'Task') -> bool:
            return task.due_in_days == days

        day_description = "today" if days == 0 else f"in {days} day(s)"
        return _get_project_tasks_by_filter(projects, days_filter, f"due {day_description}")

    except Exception as e:
        logger.error(f"Error in get_tasks_due_in_days: {e}")
        return f"Error retrieving projects: {str(e)}"

@mcp.tool()
async def get_tasks_due_this_week() -> str:
    """Get all tasks from TickTick that are due within the next 7 days. Ignores closed projects."""
    if not ticktick:
        if not initialize_client():
            return "Failed to initialize TickTick client. Please check your API credentials."

    try:
        projects = ticktick.get_projects()
        if 'error' in projects:
            return f"Error fetching projects: {projects['error']}"

        def week_filter(task: 'Task') -> bool:
            if task.due_in_days is None:
                return False
            return 0 <= task.due_in_days <= 7

        return _get_project_tasks_by_filter(projects, week_filter, "due this week")

    except Exception as e:
        logger.error(f"Error in get_tasks_due_this_week: {e}")
        return f"Error retrieving projects: {str(e)}"

@mcp.tool()
async def search_tasks(search_term: str, include_completed: bool = False) -> str:
    """
    Search for tasks in TickTick by title, content, or subtask titles. Ignores closed projects.

    Args:
        search_term: Text to search for (string, case-insensitive, required)
        include_completed: Whether to include completed tasks in the search (boolean: true or false, optional, defaults to false)
    """
    if not ticktick:
        if not initialize_client():
            return "Failed to initialize TickTick client. Please check your API credentials."

    if not isinstance(include_completed, bool):
        return f"Invalid Argument! include_completed must be a boolean. Passed type: #{type(include_completed)}"

    if not search_term.strip():
        return "Search term cannot be empty."

    try:
        projects = ticktick.get_projects()
        if 'error' in projects:
            return f"Error fetching projects: {projects['error']}"

        def search_filter(task: 'Task') -> bool:
            # Case-insensitive search in title, content, and subtasks
            search_lower = search_term.lower()
            return task.matches_search(search_lower)

        return _get_project_tasks_by_filter(projects, search_filter, f"matching '{search_term}'")

    except Exception as e:
        logger.error(f"Error in search_tasks: {e}")
        return f"Error retrieving projects: {str(e)}"

@mcp.tool()
async def batch_create_tasks(tasks: List[Dict[str, Any]]) -> str:
    """
    Create multiple tasks in TickTick at once

    Args:
        tasks: List of task dictionaries. Each task must contain:
            - title (string, required): Task Name
            - project_id (string, required): ID of the project for the task
            - content (string, optional): Task description
            - start_date (string, optional): Start date in user timezone (YYYY-MM-DDTHH:mm:ss or with timezone)
            - due_date (string, optional): Due date in user timezone (YYYY-MM-DDTHH:mm:ss or with timezone)
            - priority_x (integer, optional): Priority level (0=None, 1=Low, 3=Medium, 5=High). Pass as plain number like 3

    Example:
        tasks = [
            {"title": "Example A", "project_id": "1234ABC", "priority_x": 5},
            {"title": "Example B", "project_id": "1234XYZ", "content": "Description", "start_date": "2025-07-18T10:00:00", "due_date": "2025-07-19T10:00:00"}
        ]
    """
    if not ticktick:
        if not initialize_client():
            return "Failed to initialize TickTick client. Please check your API credentials."

    if not tasks:
        return "No tasks provided. Please provide a list of tasks to create."

    if not isinstance(tasks, list):
        return "Tasks must be provided as a list of dictionaries."

    # Validate all tasks before creating any
    validation_errors = []
    for i, task_data in enumerate(tasks):
        if not isinstance(task_data, dict):
            validation_errors.append(f"Task {i + 1}: Must be a dictionary")
            continue

        error = _validate_task_data(task_data, i)
        if error:
            validation_errors.append(error)

    if validation_errors:
        return "Validation errors found:\n" + "\n".join(validation_errors)

    # Create tasks one by one and collect results
    created_tasks = []
    failed_tasks = []

    try:
        for i, task_data in enumerate(tasks):
            try:
                # Extract task parameters with defaults
                title = task_data['title']
                project_id = task_data['project_id']
                content = task_data.get('content')
                start_date = task_data.get('start_date')
                due_date = task_data.get('due_date')
                priority_x = task_data.get('priority_x', 0)

                # Create the task
                result = ticktick.create_task(
                    title=title,
                    project_id=project_id,
                    content=content,
                    start_date=start_date,
                    due_date=due_date,
                    priority=priority_x
                )

                if 'error' in result:
                    failed_tasks.append(f"Task {i + 1} ('{title}'): {result['error']}")
                else:
                    created_tasks.append((i + 1, title, result))

            except Exception as e:
                failed_tasks.append(f"Task {i + 1} ('{task_data.get('title', 'Unknown')}'): {str(e)}")

        # Format the results
        result_message = f"Batch task creation completed.\n\n"
        result_message += f"Successfully created: {len(created_tasks)} tasks\n"
        result_message += f"Failed: {len(failed_tasks)} tasks\n\n"

        if created_tasks:
            result_message += "✅ Successfully Created Tasks:\n"
            for task_num, title, task_obj in created_tasks:
                result_message += f"{task_num}. {title} (ID: {task_obj.get('id', 'Unknown')})\n"
            result_message += "\n"

        if failed_tasks:
            result_message += "❌ Failed Tasks:\n"
            for error in failed_tasks:
                result_message += f"{error}\n"

        return result_message

    except Exception as e:
        logger.error(f"Error in batch_create_tasks: {e}")
        return f"Error during batch task creation: {str(e)}"

@mcp.tool()
async def create_subtask(
    subtask_title: str,
    parent_task_id: str,
    project_id: str,
    content: str = None,
    priority_x: int = 0
) -> str:
    """
    Create a subtask for a parent task within the same project.

    Args:
        subtask_title: Title of the subtask (string, required)
        parent_task_id: ID of the parent task (string, required)
        project_id: ID of the project (string, required, must be same for both parent and subtask)
        content: Content/description for the subtask (string, optional)
        priority_x: Priority level (integer: 0=None, 1=Low, 3=Medium, 5=High, optional, defaults to 0). Pass as a plain number like 3, not as a string
    """
    if not ticktick:
        if not initialize_client():
            return "Failed to initialize TickTick client. Please check your API credentials."

    # Convert priority_x to int (handles string, float, etc.)
    try:
        priority_x = int(priority_x)
    except (ValueError, TypeError):
        return f"Invalid priority_x value: {priority_x}. Must be an integer (0, 1, 3, or 5)."

    # Validate priority_x
    if priority_x not in [0, 1, 3, 5]:
        return "Invalid priority_x. Must be 0 (None), 1: Low, 3: Medium, or 5 (High)."

    try:
        subtask = ticktick.create_subtask(
            subtask_title=subtask_title,
            parent_task_id=parent_task_id,
            project_id=project_id,
            content=content,
            priority=priority_x
        )

        if 'error' in subtask:
            return f"Error creating subtask: {subtask['error']}"

        return f"Subtask created successfully:\n\n" + str(subtask)
    except Exception as e:
        logger.error(f"Error in create_subtask: {e}")
        return f"Error creating subtask: {str(e)}"

async def get_tasks_in_day(day: str) -> str:
    """
    Get tasks for a specific day from TickTick. 
    This includes tasks that due on or before the given day and tasks that start on the given day or before the given day

    Args:
        day: Date to get tasks for in ISO format (YYYY-MM-DD) with timezone

    Returns:
        List of tasks
    """
    if not ticktick:
        if not initialize_client():
            return "Failed to initialize TickTick client. Please check your API credentials."

    try:
        projects = ticktick.get_projects()
        if 'error' in projects:
            return f"Error fetching projects: {projects['error']}"

        dt = datetime.fromisoformat(day.replace('Z', '+00:00'))

        if dt.tzinfo is None:
            return f"Given date must have a timezone. Try fetching user's time to get the timezone"

        def today_filter(task: 'Task') -> bool:
            due_today_or_overdue = is_date_before_day(day, task.dueDate)
            if due_today_or_overdue: return True
            starts_today_or_started = is_date_before_day(day, task.startDate)
            if starts_today_or_started: return True
            return False

        return _get_project_tasks_by_filter(projects, today_filter, "should be looked at today")

    except Exception as e:
        logger.error(f"Error in get_should_be_looked_at_today: {e}")
        return f"Error retrieving projects: {str(e)}"

@mcp.tool()
async def get_current_time_in_users_timezone() -> str:
    """
    Get the current time in the user's configured timezone.
    """
    # Only need timezone, not full client initialization
    ensure_timezone_initialized()
    
    now = get_now_in_user_timezone()
    return f"The current time is: {now.strftime('%Y-%m-%d %H:%M:%S %Z%z')}"

@mcp.tool()
async def update_description(task_id: str, project_id: str, description: str, kind: str) -> str:
    """
    Update ONLY the description of a task in TickTick.

    Args:
        task_id: ID of the task to update
        project_id: ID of the project the task belongs to
        description: New description for the task. If the task is a TEXT task, this will update the content. If the task is a CHECKLIST task, this will update the desc.
        kind: Kind of the task - either 'TEXT' or 'CHECKLIST'. Note: The kind will not be updated by this function.
    """

    if not kind:
        return "Kind is required. Must be 'TEXT' or 'CHECKLIST'."

    if kind not in ['TEXT', 'CHECKLIST']:
        return "Invalid kind. Must be 'TEXT' or 'CHECKLIST'."

    desc = description if kind == 'CHECKLIST' else None
    content = description if kind == 'TEXT' else None

    if not ticktick:
        if not initialize_client():
            return "Failed to initialize TickTick client. Please check your API credentials."
    
    task = Task.from_dict(ticktick.update_task(task_id, project_id, desc=desc, content=content, kind=kind))
    return str(task)

@mcp.tool()
async def change_to_checklist(task_id: str, project_id: str, first_checklist_item: str) -> str:
    """
    Change a TEXT task to a CHECKLIST task in TickTick. The content of the TEXT task will be stored as the desc of the CHECKLIST task.
    
    Note: TickTick requires at least one checklist item when converting to CHECKLIST type, so you must provide the first item.

    Args:
        task_id: ID of the task to update (string, required)
        project_id: ID of the project the task belongs to (string, required)
        first_checklist_item: Title of the first checklist item (string, required). TickTick requires at least one item when converting to CHECKLIST.
    """

    if not ticktick:
        if not initialize_client():
            return "Failed to initialize TickTick client. Please check your API credentials."

    task = ticktick.get_task(project_id, task_id)
    if 'error' in task:
        return f"Error fetching task: {task['error']}"
    
    # Move content to desc, clear content, and add the first checklist item
    # TickTick requires at least one item when converting to CHECKLIST
    task = Task.from_dict(ticktick.update_task(
        task_id, 
        project_id, 
        desc=task.get('content', ''), 
        content='',  # Clear content field
        kind='CHECKLIST',
        items=[{"title": first_checklist_item, "status": 0}]  # First checklist item (required for conversion)
    ))
    return str(task)

@mcp.tool()
async def add_checklist_item(task_id: str, project_id: str, checklist_item: str, start_date: str = None) -> str:
    """
    Add a checklist item to a CHECKLIST task in TickTick.

    Args:
        task_id: ID of the task to update
        project_id: ID of the project the task belongs to
        checklist_item: Title of the checklist item to add
        start_date: Start date of the checklist item in ISO format (YYYY-MM-DDTHH:MM:SS or with timezone). If no timezone is specified, it is assumed to be in your local timezone (optional)
    """
    if not ticktick:
        if not initialize_client():
            return "Failed to initialize TickTick client. Please check your API credentials."

    current_task = ticktick.get_task(project_id, task_id)
    if 'error' in current_task:
        return f"Error fetching task: {current_task['error']}"

    if current_task.get('kind') != 'CHECKLIST':
        return f"Error: Task is not a CHECKLIST task. This function only works on CHECKLIST tasks."

    items = current_task.get('items', [])
    items.append({
        "title": checklist_item,
        "startDate": iso_to_unix_timestamp(start_date) if start_date else None
    })

    task = ticktick.update_task(task_id, project_id, items=items)
    if 'error' in task:
        return f"Error adding checklist item: {task['error']}"
    return f"Checklist item added successfully:\n\n" + str(task)
        