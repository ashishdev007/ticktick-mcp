set calendarName to "ashish.dev@salesforce.com"
set output to ""

tell application "Calendar"
	set theCalendars to every calendar whose name is calendarName
	if (count of theCalendars) is 0 then
		return "[]"
	end if
	
	set targetCalendar to item 1 of theCalendars
	set todayStart to current date
	set time of todayStart to 0
	set todayEnd to todayStart + (24 * 60 * 60)
	
	set theEvents to (every event of targetCalendar whose start date ≥ todayStart and start date < todayEnd)
	
	set eventList to "["
	set firstEvent to true
	
	repeat with anEvent in theEvents
		if not firstEvent then
			set eventList to eventList & ","
		end if
		set firstEvent to false
		
		set eventTitle to summary of anEvent
		set eventStart to start date of anEvent
		set eventEnd to end date of anEvent
		set eventLocation to location of anEvent
		set eventStatus to status of anEvent
		
		-- Format dates as ISO 8601
		set startStr to my formatDate(eventStart)
		set endStr to my formatDate(eventEnd)
		
		-- Escape quotes in strings
		set eventTitle to my escapeQuotes(eventTitle)
		if eventLocation is not missing value then
			set eventLocation to my escapeQuotes(eventLocation)
		else
			set eventLocation to ""
		end if
		
		set eventJSON to "{\"title\":\"" & eventTitle & "\",\"start\":\"" & startStr & "\",\"end\":\"" & endStr & "\",\"location\":\"" & eventLocation & "\",\"status\":\"" & eventStatus & "\"}"
		set eventList to eventList & eventJSON
	end repeat
	
	set eventList to eventList & "]"
	return eventList
end tell

on formatDate(theDate)
	set y to year of theDate as string
	set m to text -2 thru -1 of ("0" & (month of theDate as integer))
	set d to text -2 thru -1 of ("0" & (day of theDate))
	set h to text -2 thru -1 of ("0" & (hours of theDate))
	set min to text -2 thru -1 of ("0" & (minutes of theDate))
	set s to text -2 thru -1 of ("0" & (seconds of theDate))
	return y & "-" & m & "-" & d & "T" & h & ":" & min & ":" & s
end formatDate

on escapeQuotes(txt)
	set AppleScript's text item delimiters to "\""
	set txtItems to text items of txt
	set AppleScript's text item delimiters to "\\\""
	set txt to txtItems as string
	set AppleScript's text item delimiters to ""
	return txt
end escapeQuotes

