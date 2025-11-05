"""
Task model for TickTick MCP server.
"""
import json
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional, Dict, Any

from .checklist_item import ChecklistItem
from ..utils import format_date_for_display, get_now_in_user_timezone


@dataclass
class Task:
    """
    Represents a TickTick task with all its properties.

    Based on TickTick API documentation: https://developer.ticktick.com/api#/openapi?id=projectdata
    """
    id: str
    projectId: str
    title: str
    content: str = ''
    desc: str = ''
    priority: int = 0
    status: int = 0  # 0 for normal, 2 for completed
    kind: str = 'TEXT'  # 'TEXT' or 'CHECKLIST'
    dueDate: Optional[str] = None
    startDate: Optional[str] = None
    items: List[ChecklistItem] = field(default_factory=list)  # Checklist items
    parentId: Optional[str] = None
    subtasks: List['Task'] = field(default_factory=list, repr=False) # To avoid recursion in repr

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Task':
        """
        Create a Task instance from a dictionary (API response format).

        Args:
            data: Dictionary containing task data from TickTick API

        Returns:
            Task instance
        """
        # Convert checklist item dicts to ChecklistItem objects
        subtask_items = [ChecklistItem.from_dict(item) for item in data.get('items', [])]

        return cls(
            id=data.get('id', ''),
            projectId=data.get('projectId', ''),
            title=data.get('title', 'No Title'),
            content=data.get('content', ''),
            desc=data.get('desc', ''),
            priority=data.get('priority', 0),
            status=data.get('status', 0),
            kind=data.get('kind', 'TEXT'),
            dueDate=data.get('dueDate'),
            startDate=data.get('startDate'),
            items=subtask_items,
            parentId=data.get('parentId')
        )

    @property
    def is_completed(self) -> bool:
        """Check if the task is completed (status == 2)."""
        return self.status == 2

    @property
    def is_overdue(self) -> bool:
        """
        Check if the task is overdue.
        """
        if not self.dueDate:
            return False

        try:
            # Parse the due date (assuming it's in ISO format)
            due_dt = datetime.fromisoformat(self.dueDate.replace('+0000', '+00:00'))
            now = get_now_in_user_timezone()
            return due_dt < now
        except (ValueError, TypeError):
            return False

    @property
    def due_in_days(self) -> Optional[int]:
        """
        Get the number of days until the task is due.
        Today is 0, tomorrow is 1, etc.
        Past due is negative.
        """
        if not self.dueDate:
            return None

        try:
            due_dt = datetime.fromisoformat(self.dueDate.replace('+0000', '+00:00'))
            now = get_now_in_user_timezone()
            # Convert to user's timezone before comparing dates
            due_dt_in_user_tz = due_dt.astimezone(now.tzinfo)
            return (due_dt_in_user_tz.date() - now.date()).days
        except (ValueError, TypeError):
            return 0

    @property
    def started_in_days(self) -> Optional[int]:
        """
        Get the number of days since the task was started.
        Today is 0, tomorrow is 1, etc.
        Past started is negative.
        """
        if not self.startDate:
            return None
        
        try:
            start_dt = datetime.fromisoformat(self.startDate.replace('+0000', '+00:00'))
            now = get_now_in_user_timezone()
            # Convert to user's timezone before comparing dates
            start_dt_in_user_tz = start_dt.astimezone(now.tzinfo)
            return (start_dt_in_user_tz.date() - now.date()).days
        except (ValueError, TypeError):
            return None

    @property
    def description(self) -> str:
        """Returns the appropriate description based on the task kind."""
        if self.kind == 'CHECKLIST':
            return self.desc
        return self.content

    def matches_search(self, search_term: str) -> bool:
        """
        Check if this task matches a search term (case-insensitive).

        Args:
            search_term: The term to search for

        Returns:
            True if the task matches the search term
        """
        search_term = search_term.lower()

        # Search in title
        if search_term in self.title.lower():
            return True

        # Search in description (content or desc depending on kind)
        if search_term in self.description.lower():
            return True

        # Search in subtasks
        for item in self.items:
            if search_term in item.title.lower():
                return True
        
        # Search in full subtasks recursively
        for subtask in self.subtasks:
            if subtask.matches_search(search_term):
                return True

        return False

    def to_dict(self, include_subtasks: bool = True) -> Dict[str, Any]:
        """
        Convert the Task object to a dictionary representation.
        
        Args:
            include_subtasks: Whether to include subtasks recursively (default: True)
            
        Returns:
            Dictionary representation of the task
        """
        priority_map = {0: "None", 1: "Low", 3: "Medium", 5: "High"}
        status_map = {0: "Active", 2: "Completed"}
        
        data = {
            "ID": self.id,
            "Title": self.title,
            "Kind": self.kind,
            "Start Date": format_date_for_display(self.startDate),
            "Due Date": format_date_for_display(self.dueDate),
            "Priority": priority_map.get(self.priority, "Unknown"),
            "Status": status_map.get(self.status, "Unknown")
        }

        # Add project ID if the task is not a subtask
        if not self.parentId:
            data["Project ID"] = self.projectId

        if self.desc:
            data["Description"] = self.desc
        elif self.content:
            data["Content"] = self.content
        
        # Add checklist items if present
        if self.items:
            data["Checklist"] = [
                {
                    "title": item.title,
                    "status": "✓" if item.is_completed else " ",
                    "completed": item.is_completed
                }
                for item in self.items
            ]
        
        # Add subtasks if present (recursively)
        if include_subtasks and self.subtasks:
            data["Subtasks"] = [
                {
                    "status": "✓" if subtask.is_completed else " ",
                    "completed": subtask.is_completed,
                    **subtask.to_dict(include_subtasks=True)
                }
                for subtask in self.subtasks
            ]

        return data

    def __str__(self) -> str:
        """Formats the Task object into a readable JSON string."""
        return json.dumps(self.to_dict(), indent=1, ensure_ascii=False)
