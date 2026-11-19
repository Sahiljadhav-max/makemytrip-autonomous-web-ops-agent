import os

# Backend URL: change this in one place when connecting your backend.
API_BASE_URL = os.getenv(
    "API_BASE_URL",
    "http://127.0.0.1:8001"
).rstrip("/")

# API settings
REQUEST_TIMEOUT = 20
POLL_INTERVAL_SECONDS = 2.5

# Run states
TERMINAL_STATES = {
    "completed",
    "pending_review",
    "failed",
}

# Supported workflows only
WORKFLOWS = {
    "offers": "Competitor Offers",
    "hotels": "Hotel Pricing",
    "campaigns": "Campaign Monitoring",
}

# Confidence threshold from api_contract.md
CONFIDENCE_THRESHOLD = 0.7