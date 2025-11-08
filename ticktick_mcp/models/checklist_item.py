"""
ChecklistItem model for TickTick MCP server.
"""
from dataclasses import dataclass
from typing import Dict, Any, Optional

from ticktick_mcp.utils import format_unix_date_for_display


@dataclass
class ChecklistItem:
    """
    Represents a TickTick subtask, referred to as ChecklistItem in the API docs.

    Based on TickTick API documentation: https://developer.ticktick.com/api#/openapi?id=checklistitem
    """
    id: str
    title: str
    status: int = 0  # 0 for not completed, 1 for completed
    sortOrder: int = 0
    startDate: Optional[int] = None
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ChecklistItem':
        """
        Create a ChecklistItem instance from a dictionary (API response format).

        Args:
            data: Dictionary containing checklist item data from TickTick API

        Returns:
            ChecklistItem instance
        """
        return cls(
            id=data.get('id', ''),
            title=data.get('title', 'No Title'),
            status=data.get('status', 0),
            sortOrder=data.get('sortOrder', 0),
            startDate=data.get('startDate'),
        )

    @property
    def is_completed(self) -> bool:
        """Check if the checklist item is completed (status == 1)."""
        return self.status == 1

    def to_dict(self) -> Dict[str, Any]:
        """Convert the ChecklistItem object to a dictionary representation."""
        return {
            "id": self.id,
            "title": self.title,
            "completed": self.is_completed,
            "startDate": format_unix_date_for_display(self.startDate),
        }

    def __str__(self) -> str:
        """Formats the ChecklistItem object into a readable string."""
        return self.title
