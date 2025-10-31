# Google Calendar Integration Setup Guide

## Overview

The TickTick MCP server now integrates with Google Calendar to provide a unified view of your tasks and calendar events in the `get_overview_of_today` tool.

## What We Implemented

1. **Google Calendar Client** (`ticktick_mcp/src/google_calendar_client.py`)
   - OAuth2 authentication flow
   - Calendar event fetching
   - Automatic token refresh
   - Support for custom calendar IDs (defaults to ashish.dev@salesforce.com)

2. **Integration in Server** (`ticktick_mcp/src/server.py`)
   - Updated `get_overview_of_today` tool to fetch both TickTick tasks and Google Calendar events
   - Calendar events are displayed with:
     - ✓ Status indicators (confirmed/tentative/cancelled)
     - ⏰ Time ranges
     - 📍 Locations
     - Sorted by start time

3. **Dependencies Added**
   - `google-auth`
   - `google-auth-oauthlib`
   - `google-auth-httplib2`
   - `google-api-python-client`

## Setup Steps

### 1. Install Dependencies

```bash
cd /Users/ashish.dev/projects/personal/ticktick-mcp
pip install -r requirements.txt
```

### 2. Create Google Cloud Project

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project (or use existing)
3. Enable Google Calendar API:
   - APIs & Services > Library
   - Search "Google Calendar API"
   - Click Enable

### 3. Create OAuth Credentials

1. Go to APIs & Services > Credentials
2. Click "Create Credentials" > "OAuth client ID"
3. Configure OAuth consent screen:
   - User Type: External (or Internal for Workspace)
   - Add ashish.dev@salesforce.com as test user
   - Scopes: Add `.../auth/calendar.readonly`
4. Application type: **Desktop app**
5. Download credentials JSON
6. Save as `credentials.json` in project root

### 4. First Run

When you call `get_overview_of_today` for the first time:
1. Browser opens automatically
2. Sign in with Google (ashish.dev@salesforce.com)
3. Grant calendar read permission
4. `token.json` is saved for future use

## Usage

After setup, the `get_overview_of_today` tool will show:

```
📅 Today's Overview
============================================================

📆 Calendar Events (4 events)
------------------------------------------------------------
  1. ✓ AI Productivity: Thoughtluck (APAC and EMEA edition)
     ⏰ 02:30 AM - 03:30 AM

  2. ✓ AI Productivity:  Thoughtluck
     ⏰ 03:00 PM - 04:00 PM

  3. ✓ 🎃 Halloween Activation – NY Tower 👻
     ⏰ All day
     📍 NYC Tower 41st Floor- Ohana Floor

⚠️  Overdue (4 tasks)
------------------------------------------------------------
  ...

📌 Today (2 tasks)
------------------------------------------------------------
  ...

============================================================
📆 Calendar events: 4
✅ Tasks requiring attention: 6
```

## Troubleshooting

### Issue: "credentials.json not found"
- Make sure `credentials.json` is in the project root
- Or set `GOOGLE_CALENDAR_CREDENTIALS_PATH` in `.env`

### Issue: "Token expired"
- Delete `token.json` and re-authenticate
- The tool will automatically re-authenticate

### Issue: "Calendar not found"
- The default calendar ID is "ashish.dev@salesforce.com"
- To use a different calendar, modify the `calendar_email` parameter in `_get_calendar_events()`

### Issue: Calendar events not showing
- Check if Google Calendar authentication succeeded (check logs)
- The tool will still work and show TickTick tasks even if calendar fails
- Look for warnings in the logs for more details

## Optional: Environment Variables

Add to `.env` file:

```env
# Custom paths for Google Calendar credentials
GOOGLE_CALENDAR_CREDENTIALS_PATH=/path/to/credentials.json
GOOGLE_CALENDAR_TOKEN_PATH=/path/to/token.json
```

## Note About Previous AppleScript Approach

The AppleScript implementation (accessing macOS Calendar.app) has been stashed in git with the message:
```
"AppleScript calendar integration - timing out on terminal"
```

You can recover it later if needed with:
```bash
git stash list
git stash apply stash@{0}  # or the appropriate stash number
```

## Next Steps

1. Install dependencies: `pip install -r requirements.txt`
2. Set up Google Cloud credentials (follow steps above)
3. Restart the MCP server
4. Call `get_overview_of_today` to trigger OAuth flow
5. Enjoy your unified task + calendar view! 🎉


