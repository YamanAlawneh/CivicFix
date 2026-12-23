"""Versioned pilot configuration. Rebuild synthetic crews if departments change."""

DEPTS = {
    "Pothole": "Roads",
    "Broken light": "Lighting",
    "Garbage": "Sanitation",
    "Blocked drain": "Drainage",
}
DISTRICTS = ["North", "South"]
HOURS = {"High": 24, "Medium": 72, "Low": 168}
RADIUS_M = 50
MAX_REPORTS = 5
MAX_JOBS = 8
REOPEN_LIMIT = 2
CONFIRM_DAYS = 7
WARN_FRACTION = 0.8
