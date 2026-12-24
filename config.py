"""Versioned pilot configuration. Rebuild synthetic crews if departments change."""

DEPTS = {
    "Pothole": "Roads",
    "Broken light": "Lighting",
    "Garbage": "Sanitation",
    "Blocked drain": "Drainage",
}
# Pilot service areas, not administrative borders. The line belongs to North.
DISTRICT_LAT = 31.5
DISTRICTS = ["North", "South"]
HOURS = {"High": 24, "Medium": 72, "Low": 168}
RADIUS_M = 50
REPORT_RADIUS_M = 100
MAX_REPORTS = 5
MAX_JOBS = 8
REOPEN_LIMIT = 2
CONFIRM_DAYS = 7
WARN_FRACTION = 0.8
DISPATCH_SECONDS = 30 * 60

# Visible names are independent of the stable OIDC subject and crew ID.
STAFF_GROUPS = {
    "Dispatcher": {"ar": "تنسيق البلاغات وتوزيع المهام", "en": "Report dispatch"},
    "Roads": {"ar": "صيانة الطرق والحفر", "en": "Road and pothole repairs"},
    "Lighting": {"ar": "صيانة إنارة الشوارع", "en": "Street lighting"},
    "Sanitation": {"ar": "النظافة وجمع النفايات", "en": "Waste collection"},
    "Drainage": {"ar": "تصريف مياه الأمطار", "en": "Stormwater drainage"},
    "Supervisor": {"ar": "الإشراف ومتابعة الأداء", "en": "Service supervision"},
    "Admin": {
        "ar": "إدارة النظام وسجل التدقيق",
        "en": "System administration and audit",
    },
}


def staff_name(group, crew=None):
    if crew is not None:
        return {
            "ar": f"{STAFF_GROUPS[group]['ar']} · طاقم {crew}",
            "en": f"{STAFF_GROUPS[group]['en']} · Crew {crew}",
        }
    return {
        "Dispatcher": {"ar": "منسّق البلاغات", "en": "Report dispatcher"},
        "Supervisor": {
            "ar": "مشرف الخدمات البلدية",
            "en": "Municipal services supervisor",
        },
        "Admin": {"ar": "مدير النظام", "en": "System administrator"},
    }[group]
