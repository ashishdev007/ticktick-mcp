#!/usr/bin/env python3
"""Test script for Google Calendar authentication and event fetching."""
import sys
import os
from datetime import datetime

# Add the project to the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ticktick_mcp.src.google_calendar_client import GoogleCalendarClient


def main():
    print("=" * 60)
    print("Google Calendar Authentication Test")
    print("=" * 60)
    print()
    
    # Check if credentials.json exists
    if not os.path.exists('credentials.json'):
        print("❌ Error: credentials.json not found in project root")
        print("Please download it from Google Cloud Console and place it here.")
        return 1
    
    print("✓ Found credentials.json")
    print()
    
    # Initialize the client
    print("Initializing Google Calendar client...")
    calendar = GoogleCalendarClient()
    
    # Authenticate
    print("Starting authentication...")
    print("(A browser window will open if this is your first time)")
    print()
    
    if not calendar.authenticate():
        print("❌ Authentication failed!")
        return 1
    
    print("✓ Authentication successful!")
    print()
    
    # Check if token was saved
    if os.path.exists('token.json'):
        print("✓ Token saved to token.json (will be used for future requests)")
    print()
    
    # Fetch today's events
    print("Fetching today's events from ashish.dev@salesforce.com...")
    print()
    
    calendar_email = "ashish.dev@salesforce.com"
    events = calendar.get_todays_events(calendar_id=calendar_email)
    
    if not events:
        print("📆 No events found for today")
        print()
        print("This could mean:")
        print("  - No events scheduled for today")
        print("  - Calendar ID might be incorrect")
        print("  - Calendar access permission not granted")
        return 0
    
    # Display events
    print(f"📆 Found {len(events)} events for today:")
    print("-" * 60)
    
    for i, event in enumerate(events, 1):
        title = event.get('title', 'Untitled Event')
        start = event.get('start', '')
        end = event.get('end', '')
        location = event.get('location', '')
        status = event.get('status', 'confirmed')
        
        print(f"\n{i}. {title}")
        
        # Format time
        try:
            if 'T' in start:
                start_dt = datetime.fromisoformat(start.replace('Z', '+00:00'))
                end_dt = datetime.fromisoformat(end.replace('Z', '+00:00'))
                time_range = f"{start_dt.strftime('%I:%M %p')} - {end_dt.strftime('%I:%M %p')}"
            else:
                time_range = "All day"
        except:
            time_range = f"{start} - {end}"
        
        print(f"   Time: {time_range}")
        
        if location:
            print(f"   Location: {location}")
        
        print(f"   Status: {status}")
    
    print()
    print("=" * 60)
    print("✓ Test completed successfully!")
    print("=" * 60)
    print()
    print("Next steps:")
    print("1. Restart your MCP server")
    print("2. Call get_overview_of_today to see tasks + calendar events")
    
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\n\nTest interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


