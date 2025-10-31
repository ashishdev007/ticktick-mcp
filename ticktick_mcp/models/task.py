"""
Task model for TickTick MCP server.
"""
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any

from .subtask import SubTask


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
    priority: int = 0
    status: int = 0  # 0 for normal, 2 for completed
    dueDate: Optional[str] = None
    startDate: Optional[str] = None
    items: List[SubTask] = field(default_factory=list)  # Subtasks

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Task':
        """
        Create a Task instance from a dictionary (API response format).

        Args:
            data: Dictionary containing task data from TickTick API

        Returns:
            Task instance
        """
        # Convert subtask dicts to SubTask objects
        subtask_items = [SubTask.from_dict(item) for item in data.get('items', [])]

        return cls(
            id=data.get('id', ''),
            projectId=data.get('projectId', ''),
            title=data.get('title', 'No Title'),
            content=data.get('content', ''),
            priority=data.get('priority', 0),
            status=data.get('status', 0),
            dueDate=data.get('dueDate'),
            startDate=data.get('startDate'),
            items=subtask_items
        )

    @property
    def is_completed(self) -> bool:
        """Check if the task is completed (status == 2)."""
        return self.status == 2

    @property
    def is_overdue(self) -> bool:
        """
        Check if the task is overdue.
        Note: This requires datetime parsing which would need timezone context.
        For now, this is a placeholder - implementation would depend on current time.
        """
        # TODO: Implement overdue logic with proper datetime handling
        return False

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

        # Search in content
        if search_term in self.content.lower():
            return True

        # Search in subtasks
        for item in self.items:
            if search_term in item.title.lower():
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
                  f"Start Date: {start_date}\n"
                  f"Due Date: {due_date}\n"
                  f"Priority: {priority}\n"
                  f"Status: {status}")

        # Add content if present
        if self.content:
            result += f"\nContent: {self.content}"

        # Add subtasks if present
        if self.items:
            result += f"\nSubtasks: {len(self.items)}"
            for i, item in enumerate(self.items, 1):
                status_marker = "✓" if item.is_completed else " "
                result += f"\n  {i}. [{status_marker}] {str(item)}"

        return result
