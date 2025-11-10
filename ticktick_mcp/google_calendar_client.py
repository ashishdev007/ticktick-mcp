"""Google Calendar API client for fetching calendar events."""
import os
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from ticktick_mcp.utils import get_now_in_user_timezone

logger = logging.getLogger(__name__)

# If modifying these scopes, delete the file token.json.
SCOPES = ['https://www.googleapis.com/auth/calendar.readonly']


class GoogleCalendarClient:
    """Client for interacting with Google Calendar API."""
    
    def __init__(self, credentials_path: Optional[str] = None, token_path: Optional[str] = None):
        """
        Initialize the Google Calendar client.
        
        Args:
            credentials_path: Path to credentials.json file from Google Cloud Console
            token_path: Path to store the token.json file
        """
        # Get project root directory (one level up from this file's parent)
        project_root = Path(__file__).parent.parent
        
        # Use absolute paths relative to project root
        default_creds = str(project_root / 'credentials.json')
        default_token = str(project_root / 'token.json')
        
        self.credentials_path = credentials_path or os.getenv('GOOGLE_CALENDAR_CREDENTIALS_PATH', default_creds)
        self.token_path = token_path or os.getenv('GOOGLE_CALENDAR_TOKEN_PATH', default_token)
        self.creds = None
        self.service = None
        
    def authenticate(self) -> bool:
        """
        Authenticate with Google Calendar API.
        
        Returns:
            True if authentication successful, False otherwise
        """
        try:
            # The file token.json stores the user's access and refresh tokens
            if os.path.exists(self.token_path):
                self.creds = Credentials.from_authorized_user_file(self.token_path, SCOPES)
            
            # If there are no (valid) credentials available, let the user log in.
            if not self.creds or not self.creds.valid:
                if self.creds and self.creds.expired and self.creds.refresh_token:
                    logger.info("Refreshing Google Calendar token...")
                    self.creds.refresh(Request())
                else:
                    if not os.path.exists(self.credentials_path):
                        logger.error(f"Google Calendar credentials file not found: {self.credentials_path}")
                        logger.error("Please follow the instructions in GOOGLE_CALENDAR_SETUP.md to create this file.")
                        return False
                    
                    logger.info("Starting Google Calendar OAuth flow...")
                    flow = InstalledAppFlow.from_client_secrets_file(
                        self.credentials_path, SCOPES)
                    self.creds = flow.run_local_server(port=0)
                
                # Save the credentials for the next run
                with open(self.token_path, 'w') as token:
                    token.write(self.creds.to_json())
                logger.info(f"Token saved to {self.token_path}")
            
            # Build the service
            self.service = build('calendar', 'v3', credentials=self.creds)
            logger.info("Google Calendar client authenticated successfully")
            return True
            
        except Exception as e:
            logger.error(f"Error authenticating with Google Calendar: {e}", exc_info=True)
            return False

    def get_events_in_range(self, start_datetime: datetime, end_datetime: datetime, calendar_id: str = 'primary') -> List[Dict[str, Any]]:
        """
        Get events from Google Calendar within a specific date/time range.

        Args:
            start_datetime: Start datetime for the range (timezone-aware preferred)
            end_datetime: End datetime for the range (timezone-aware preferred)
            calendar_id: Calendar ID to fetch events from (default: 'primary')

        Returns:
            List of event dictionaries with keys: title, start, end, location, status
        """
        if not self.service:
            if not self.authenticate():
                return []

        try:
            # Format as ISO 8601 for API call
            # Google Calendar API accepts timezone-aware datetimes
            time_min = start_datetime.isoformat()
            time_max = end_datetime.isoformat()

            logger.info(f"Fetching events from {calendar_id} between {time_min} and {time_max}")

            # Call the Calendar API
            events_result = self.service.events().list(
                calendarId=calendar_id,
                timeMin=time_min,
                timeMax=time_max,
                singleEvents=True,
                orderBy='startTime'
            ).execute()

            events = events_result.get('items', [])

            # Format events to match our expected structure
            formatted_events = []
            for event in events:
                # Filter out events where the user has declined the invitation
                if 'attendees' in event:
                    user_attendee = next((att for att in event['attendees'] if att.get('self')), None)
                    if user_attendee and user_attendee.get('responseStatus') == 'declined':
                        logger.info(f"Skipping declined event: {event.get('summary')}")
                        continue

                start = event['start'].get('dateTime', event['start'].get('date'))
                end = event['end'].get('dateTime', event['end'].get('date'))

                formatted_event = {
                    'title': event.get('summary', 'Untitled Event'),
                    'start': start,
                    'end': end,
                    'location': event.get('location', ''),
                    'status': event.get('status', 'confirmed')
                }
                formatted_events.append(formatted_event)

            logger.info(f"Retrieved {len(formatted_events)} events from Google Calendar")
            return formatted_events

        except HttpError as error:
            logger.error(f"An error occurred fetching Google Calendar events: {error}")
            return []
        except Exception as e:
            logger.error(f"Error getting events in range: {e}")
            return []



    def get_todays_events(self, calendar_id: str = 'primary', user_timezone=None) -> List[Dict[str, Any]]:
        """
        Get today's events from Google Calendar.

        Args:
            calendar_id: Calendar ID to fetch events from (default: 'primary')
                        Can be an email address like 'ashish.dev@salesforce.com'
            user_timezone: Optional timezone object (from zoneinfo.ZoneInfo) to use for "today"

        Returns:
            List of event dictionaries with keys: title, start, end, location, status
        """
        today_start = get_now_in_user_timezone().replace(hour=0, minute=0, second=0, microsecond=0)
        today_end = today_start + timedelta(days=1)
        return self.get_events_in_range(today_start, today_end, calendar_id)

