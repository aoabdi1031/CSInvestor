# CS:GO/CS2 Skin Price Tracker

A simple backend built with **FastAPI** to fetch and serve skin prices from the Steam Market.  
The backend can run locally and serve requests to your Android app.

Features
- Fetches real-time prices from Steam Market.
- Returns data in JSON format for use in external apps.
- Runs entirely on your local machine.

## 📦 Requirements
- Python 3.9+
- pip

Install dependencies:
```bash
pip install -r requirements.txt
```

Usage:
Open a terminal inside /BackendAPI/ and run:
```bash
uvicorn main:app --reload
```
And use the IP Uvicorn runs at and paste into backendUrl in MainActivity.kt (Currently set to HIDDEN)

