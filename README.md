# TickTick MCP Server

A [Model Context Protocol (MCP)](https://modelcontextprotocol.io/) server for TickTick that enables interacting with your TickTick task management system directly through Claude and other MCP clients.

## Features

- 📋 View all your TickTick projects and tasks
- ✏️ Create new projects and tasks through natural language
- 🔄 Update existing task details (title, content, dates, priority)
- ✅ Mark tasks as complete
- 🗑️ Delete tasks and projects
- 🔄 Full integration with TickTick's open API
- 🔌 Seamless integration with Claude and other MCP clients

## Prerequisites

- Python 3.10 or higher
- TickTick account with API access
- TickTick API credentials (Client ID, Client Secret, Access Token)

## Installation

1. **Clone this repository**:
   ```bash
   git clone https://github.com/jacepark12/ticktick-mcp.git
   cd ticktick-mcp
   ```

2. **Install with pip3**:
   ```bash
   # Create a virtual environment
   python3 -m venv .venv

   # Activate the virtual environment
   # On macOS/Linux:
   source .venv/bin/activate
   # On Windows:
   .venv\Scripts\activate

   # Install the package
   pip3 install -e .
   ```

3. **Authenticate with TickTick**:
   ```bash
   # Run the authentication flow
   python3 -m ticktick_mcp.cli auth
   ```

   This will:
   - Ask for your TickTick Client ID and Client Secret
   - Open a browser window for you to log in to TickTick
   - Automatically save your access tokens to a `.env` file

4. **Test your configuration**:
   ```bash
   python3 test_server.py
   ```
   This will verify that your TickTick credentials are working correctly.

## Authentication with Google Calendar (Optional)

The `get_tasks_and_events_for_date` tool integrates with Google Calendar to show your calendar events alongside TickTick tasks. To enable this feature:

### 1. Create Google Cloud Project and Enable Calendar API

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project or select an existing one
3. Enable the Google Calendar API:
   - Go to **APIs & Services** > **Library**
   - Search for "Google Calendar API"
   - Click **Enable**

### 2. Create OAuth 2.0 Credentials

1. Go to **APIs & Services** > **Credentials**
2. Click **Create Credentials** > **OAuth client ID**
3. If prompted, configure the OAuth consent screen:
   - User Type: **External** (or **Internal** if using Google Workspace)
   - Add your email as a test user
   - Scopes: Add `../auth/calendar.readonly`
4. Application type: **Desktop app**
5. Download the credentials JSON file
6. Rename it to `credentials.json` and place it in your project root directory

### 3. First-Time Authentication

When you first use the `get_tasks_and_events_for_date` tool:
1. A browser window will open automatically
2. Sign in with your Google account (ashish.dev@salesforce.com)
3. Grant permission to access your calendar
4. The tool will save a `token.json` file for future use

### 4. Environment Variables (Optional)

You can customize the credentials and token paths in your `.env` file:

```env
GOOGLE_CALENDAR_CREDENTIALS_PATH=/path/to/credentials.json
GOOGLE_CALENDAR_TOKEN_PATH=/path/to/token.json
```

**Note:** Google Calendar authentication is required for the `get_tasks_and_events_for_date` tool. If not set up, the tool will return an error.

### Troubleshooting Google Calendar Authentication

If you encounter errors with Google Calendar integration:

**"Failed to initialize Google Calendar client"**
- Verify that `credentials.json` exists in your project root directory
- Check the MCP server logs for detailed error messages
- Ensure you've completed all steps in the OAuth setup above

**"Token has been expired or revoked" or "invalid_grant" errors**
- Delete the `token.json` file from your project root
- Restart the MCP server
- Call the `get_tasks_and_events_for_date` tool again to trigger re-authentication
- A browser window will open for you to re-authorize

**Calendar events not showing**
- Check if the tool returns "No calendar events found" - this may be accurate if you have no events that day
- Ensure you're using the correct calendar ID (defaults to 'primary')
- Verify you granted calendar read permissions during OAuth consent

**After making code changes to fix errors**
- Always restart the MCP server for changes to take effect
- The Python code is loaded into memory at startup

## Authentication with TickTick

This server uses OAuth2 to authenticate with TickTick. The setup process is straightforward:

1. Register your application at the [TickTick Developer Center](https://developer.ticktick.com/manage)
   - Set the redirect URI to `http://localhost:8000/callback`
   - Note your Client ID and Client Secret

2. Run the authentication command:
   ```bash
   python3 -m ticktick_mcp.cli auth
   ```

3. Follow the prompts to enter your Client ID and Client Secret

4. A browser window will open for you to authorize the application with your TickTick account

5. After authorizing, you'll be redirected back to the application, and your access tokens will be automatically saved to the `.env` file

The server handles token refresh automatically, so you won't need to reauthenticate unless you revoke access or delete your `.env` file.

### Timezone Configuration

By default, the server uses your system's local timezone for date comparisons (e.g., determining which tasks are due today, overdue, etc.). If you want to specify a different timezone, you can add the `TICKTICK_TIMEZONE` environment variable to your `.env` file:

```env
TICKTICK_TIMEZONE=America/New_York  # For EST/EDT
```

Valid timezone values follow the [IANA timezone database](https://en.wikipedia.org/wiki/List_of_tz_database_time_zones) format. Examples:
- `America/New_York` - Eastern Time (EST/EDT)
- `America/Chicago` - Central Time (CST/CDT)
- `America/Los_Angeles` - Pacific Time (PST/PDT)
- `Europe/London` - British Time (GMT/BST)
- `Asia/Tokyo` - Japan Standard Time (JST)

If the `TICKTICK_TIMEZONE` variable is not set or is invalid, the server will use your system's local timezone.

## Authentication with Dida365

[滴答清单 - Dida365](https://dida365.com/home) is China version of TickTick, and the authentication process is similar to TickTick. Follow these steps to set up Dida365 authentication:

1. Register your application at the [Dida365 Developer Center](https://developer.dida365.com/manage)
   - Set the redirect URI to `http://localhost:8000/callback`
   - Note your Client ID and Client Secret

2. Add environment variables to your `.env` file:
   ```env
   TICKTICK_BASE_URL='https://api.dida365.com/open/v1'
   TICKTICK_AUTH_URL='https://dida365.com/oauth/authorize'
   TICKTICK_TOKEN_URL='https://dida365.com/oauth/token'
   ```

3. Follow the same authentication steps as for TickTick

## Usage with Claude for Desktop

1. Install [Claude for Desktop](https://claude.ai/download)
2. Edit your Claude for Desktop configuration file:

   **macOS**:
   ```bash
   nano ~/Library/Application\ Support/Claude/claude_desktop_config.json
   ```

   **Windows**:
   ```bash
   notepad %APPDATA%\Claude\claude_desktop_config.json
   ```

3. Add the TickTick MCP server configuration, using absolute paths:
   ```json
   {
      "mcpServers": {
         "ticktick": {
            "command": "<absolute path to python from your virtual environment>",
            "args": ["-m", "ticktick_mcp.cli", "run"]
         }
      }
   }
   ```
   **Note**: For the `command`, you need to provide the full, absolute path to the Python interpreter inside your `.venv` directory (e.g., `/path/to/ticktick-mcp/.venv/bin/python`). For this to work correctly, you may need to launch the Claude for Desktop application from your `ticktick-mcp` project directory.

4. Restart Claude for Desktop

Once connected, you'll see the TickTick MCP server tools available in Claude, indicated by the 🔨 (tools) icon.

## Available MCP Tools

| Tool | Description | Parameters |
|------|-------------|------------|
| `get_projects` | List all your TickTick projects | None |
| `get_project` | Get details about a specific project | `project_id` |
| `get_project_tasks` | List all tasks in a project | `project_id` |
| `get_task` | Get details about a specific task | `project_id`, `task_id` |
| `create_task` | Create a new task | `title`, `project_id`, `description` (optional), `kind` (optional), `checklist_items` (optional), `start_date` (optional), `due_date` (optional), `priority_x` (optional) |
| `update_task` | Update an existing task | `task_id`, `project_id`, `title` (optional), `checklist_items` (optional), `start_date` (optional), `due_date` (optional), `priority_x` (optional), `time_zone` (optional), `is_all_day` (optional), `reminders` (optional), `repeat_flag` (optional) |
| `complete_task` | Mark a task as complete | `project_id`, `task_id` |
| `delete_task` | Delete a task | `project_id`, `task_id` |
| `create_project` | Create a new project | `name`, `color` (optional), `view_mode` (optional) |
| `delete_project` | Delete a project | `project_id` |
| `create_subtask` | Create a subtask for a parent task | `subtask_title`, `parent_task_id`, `project_id`, `content` (optional), `priority_x` (optional) |
| `update_description` | Update only the description of a task | `task_id`, `project_id`, `description`, `kind` |
| `change_to_checklist` | Change a TEXT task to a CHECKLIST task | `task_id`, `project_id` |
| `add_checklist_item` | Add a checklist item to a CHECKLIST task | `task_id`, `project_id`, `checklist_item`, `start_date` (optional) |

## Task-specific MCP Tools

### Task Retrieval & Search
| Tool | Description | Parameters |
|------|-------------|------------|
| `get_all_tasks` | Get all tasks from all projects | None |
| `get_tasks_by_priority` | Get tasks filtered by priority level | `priority_id` (0: None, 1: Low, 3: Medium, 5: High) |
| `search_tasks` | Search tasks by title, content, or subtasks | `search_term`, `include_completed` (optional) |

### Date-Based Task Retrieval
| Tool | Description | Parameters |
|------|-------------|------------|
| `get_tasks_due_in_days` | Get tasks due in exactly X days | `days` (0 = today, 1 = tomorrow, etc.) |
| `get_tasks_due_this_week` | Get tasks due within the next 7 days | None |
| `get_overdue_tasks` | Get all overdue tasks | None |
| `get_tasks_and_events_for_date` | Get tasks and events for a specific date | `iso_date_with_timezone` |

**Note:** The `get_tasks_and_events_for_date` tool integrates with Google Calendar to show your calendar events alongside TickTick tasks. This requires Google Calendar authentication to be set up (see Google Calendar authentication section above).

### Getting Things Done (GTD) Framework
| Tool | Description | Parameters |
|------|-------------|------------|
| `batch_create_tasks` | Create multiple tasks at once | `tasks` (list of task dictionaries) |

### Utility Tools
| Tool | Description | Parameters |
|------|-------------|------------|
| `get_current_time_in_users_timezone` | Get the current time in the user's configured timezone | None |

## Example Prompts for Claude

Here are some example prompts to use with Claude after connecting the TickTick MCP server:

### General

- "Show me all my TickTick projects"
- "Create a new task called 'Finish MCP server documentation' in my work project with high priority"
- "List all tasks in my personal project"
- "Mark the task 'Buy groceries' as complete"
- "Create a new project called 'Vacation Planning' with a blue color"
- "When is my next deadline in TickTick?"

### Task Filtering Queries

- "What tasks do I have due today?"
- "Show me everything that's overdue"
- "Show me all tasks due this week"
- "Show me my tasks and events for today"
- "Search for tasks about 'project alpha'"
- "Show me all tasks with 'client' in the title or description"
- "Show me all my high priority tasks"

### GTD Workflow

Following David Allen's "Getting Things Done" framework, manage an Engaged and Next actions.

- Engaged will retrieve tasks of high priority, due today or overdue.
- Next will retrieve medium priority or due tomorrow.
- Break down complex actions into smaller actions with batch_creation

For example:

- "Time block the rest of my day from 2-8pm with items from my engaged list"
- "Walk me through my next actions and help my identify what I should focus on tomorrow?" 
- "Break down this project into 5 smaller actionable tasks"

## Development

### Project Structure

```
ticktick-mcp/
├── .env.template          # Template for environment variables
├── README.md              # Project documentation
├── requirements.txt       # Project dependencies
├── setup.py               # Package setup file
├── test_server.py         # Test script for server configuration
└── ticktick_mcp/          # Main package
    ├── __init__.py        # Package initialization
    ├── authenticate.py    # OAuth authentication utility
    ├── cli.py             # Command-line interface
    └── src/               # Source code
        ├── __init__.py    # Module initialization
        ├── auth.py        # OAuth authentication implementation
        ├── server.py      # MCP server implementation
        └── ticktick_client.py  # TickTick API client
```

### Authentication Flow

The project implements a complete OAuth 2.0 flow for TickTick:

1. **Initial Setup**: User provides their TickTick API Client ID and Secret
2. **Browser Authorization**: User is redirected to TickTick to grant access
3. **Token Reception**: A local server receives the OAuth callback with the authorization code
4. **Token Exchange**: The code is exchanged for access and refresh tokens
5. **Token Storage**: Tokens are securely stored in the local `.env` file
6. **Token Refresh**: The client automatically refreshes the access token when it expires

This simplifies the user experience by handling the entire OAuth flow programmatically.

### Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

1. Fork the repository
2. Create your feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add some amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## License

This project is licensed under the MIT License - see the LICENSE file for details.
