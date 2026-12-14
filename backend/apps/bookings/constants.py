from datetime import time

TIME_WINDOWS = [
    {"key": "morning", "label": "Morning", "start": time(8, 0), "end": time(11, 0)},
    {"key": "afternoon", "label": "Afternoon", "start": time(13, 0), "end": time(16, 0)},
    {"key": "evening", "label": "Evening", "start": time(16, 0), "end": time(18, 0)},
]
WINDOW_BY_KEY = {window["key"]: window for window in TIME_WINDOWS}
TIME_WINDOW_CHOICES = [(window["key"], window["label"]) for window in TIME_WINDOWS]

CONSENT_VERSION = "2026-12"
