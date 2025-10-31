import asyncio
import json
import os
import logging
from datetime import datetime, timezone, date, timedelta
from typing import Dict, List, Any, Optional
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

from .app import mcp
from .ticktick_client import TickTickClient
from .google_calendar_client import GoogleCalendarClient

# Import API modules to register their tools
from .api import ticktick, google_calendar

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Create TickTick client
ticktick_client = None

# Create Google Calendar client
google_calendar_client = None

# Timezone configuration
USER_TIMEZONE = None

def initialize_clients():
    """Initialize all clients (TickTick and Google Calendar)."""
    global ticktick_client, google_calendar_client, USER_TIMEZONE

    # Load environment variables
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

    # Initialize TickTick client
    if os.getenv("TICKTICK_ACCESS_TOKEN") is None:
        logger.error("No access token found in .env file. Please run 'uv run -m ticktick_mcp.cli auth' to authenticate.")
        return False

    ticktick_client = TickTickClient()
    logger.info("TickTick client initialized successfully")

    # Test API connectivity
    projects = ticktick_client.get_projects()
    if 'error' in projects:
        logger.error(f"Failed to access TickTick API: {projects['error']}")
        logger.error("Your access token may have expired. Please run 'uv run -m ticktick_mcp.cli auth' to refresh it.")
        return False

    logger.info(f"Successfully connected to TickTick API with {len(projects)} projects")

    # Initialize Google Calendar client
    google_calendar_client = GoogleCalendarClient()
    if not google_calendar_client.authenticate():
        logger.warning("Failed to authenticate with Google Calendar")
        # Don't fail completely if Google Calendar auth fails
    else:
        logger.info("Google Calendar client initialized successfully")

    return True

def main():
    """Main entry point for the MCP server."""
    # Initialize all clients
    if not initialize_clients():
        logger.error("Failed to initialize clients. Please check your API credentials.")
        return

    # Run the server
    mcp.run(transport='stdio')

if __name__ == "__main__":
    main()