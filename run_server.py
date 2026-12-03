#!/usr/bin/env python3
"""
Server Runner for Fraud Intelligence & Live Transaction Analytics Platform
"""
import uvicorn
from fraud_platform.config import settings

if __name__ == "__main__":
    print(f"Starting {settings.app_name} v{settings.app_version} on http://0.0.0.0:8000...")
    print(f"Interactive Swagger Docs available at: http://localhost:8000/docs")
    uvicorn.run("fraud_platform.api.app:app", host="0.0.0.0", port=8000, reload=False)
