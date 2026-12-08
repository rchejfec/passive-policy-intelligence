"""Temporary script to test TEAMS_WEBHOOK_URL_DEV"""
import os
import requests
from dotenv import load_dotenv
from datetime import datetime
import socket

load_dotenv()

webhook_url = os.getenv("TEAMS_WEBHOOK_URL_DEV")
if not webhook_url:
    print("Error: TEAMS_WEBHOOK_URL_DEV not set in .env")
    exit(1)

print(f"Testing webhook URL: {webhook_url[:50]}...")

# Same Adaptive Card format as run_pipeline.ps1
payload = {
    "type": "message",
    "attachments": [
        {
            "contentType": "application/vnd.microsoft.card.adaptive",
            "content": {
                "type": "AdaptiveCard",
                "body": [
                    {
                        "type": "TextBlock",
                        "text": "Pipeline Status: Test",
                        "weight": "Bolder",
                        "size": "Medium",
                        "color": "Good"
                    },
                    {
                        "type": "TextBlock",
                        "text": "🧪 This is a test message for the DEV webhook.",
                        "wrap": True
                    },
                    {
                        "type": "FactSet",
                        "facts": [
                            {
                                "title": "Time",
                                "value": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                            },
                            {
                                "title": "Host",
                                "value": socket.gethostname()
                            }
                        ]
                    }
                ],
                "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
                "version": "1.2"
            }
        }
    ]
}

try:
    response = requests.post(webhook_url, json=payload)
    print(f"Status code: {response.status_code}")
    print(f"Response: {response.text}")
    response.raise_for_status()
    print("✅ DEV webhook test successful!")
except Exception as e:
    print(f"❌ Failed: {e}")
