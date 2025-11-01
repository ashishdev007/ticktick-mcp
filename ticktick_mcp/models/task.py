"""
Task model for TickTick MCP server.
"""
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any

from .checklist_item import ChecklistItem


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
        from ..utils import get_now_in_user_timezone
        from datetime import datetime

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

    def __str__(self) -> str:
        """Formats the Task object into a readable string."""
        from ..utils import format_date_for_display
        start_date = format_date_for_display(self.startDate)
        due_date = format_date_for_display(self.dueDate)

        priority_map = {0: "None", 1: "Low", 3: "Medium", 5: "High"}
        priority = priority_map.get(self.priority, "Unknown")

        status_map = {0: "Active", 2: "Completed"}
        status = status_map.get(self.status, "Unknown")

        result = (f"ID: {self.id}\n"
                  f"Title: {self.title}\n"
                  f"Project ID: {self.projectId}\n"
                  f"Kind: {self.kind}\n"
                  f"Start Date: {start_date}\n"
                  f"Due Date: {due_date}\n"
                  f"Priority: {priority}\n"
                  f"Status: {status}")

        # Add description if present
        if self.description:
            result += f"\nDescription: {self.description}"

        # Add checklist items if present
        if self.items:
            result += f"\nChecklist: {len(self.items)}"
            for i, item in enumerate(self.items, 1):
                status_marker = "✓" if item.is_completed else " "
                result += f"\n  {i}. [{status_marker}] {str(item)}"

        # Add subtasks if present
        if self.subtasks:
            result += f"\nSubtasks:"
            for subtask in self.subtasks:
                status_marker = "✓" if subtask.is_completed else " "
                result += f"\n  - [{status_marker}] {subtask.title}"

        return result
