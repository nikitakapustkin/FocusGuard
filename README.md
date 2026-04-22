# FocusGuard

**Stay Focused or Pay the Price**

FocusGuard uses your webcam to monitor attention in real time. When you get distracted, a scary skeleton appears. Distract too often — your card gets charged.

## How It Works

- Detects 478 face landmarks via MediaPipe
- Computes **EAR** (eye closure), **Gaze Score** (looking away), and **Head Pose** (roll/pitch/yaw)
- Shows a full-screen warning overlay when distraction is detected
- Charges your card via Stripe after exceeding the free distraction limit

## Quick Start

```bash
pip install -r requirements.txt
python main.py
```

## Dashboard

```bash
pip install fastapi uvicorn
uvicorn dashboard.server:app --port 8000
```

Open `http://localhost:8000` to see session history and charts.

## Project Structure

```
FocusGuard/
├── app/              # Core application
├── dashboard/        # Web dashboard (FastAPI)
├── main.py           # Entry point
├── sessions.json     # Session history
└── .env              # STRIPE_API_KEY
```

## Tech Stack

- Python, OpenCV, MediaPipe — attention detection
- Tkinter — desktop UI
- Stripe API — payment processing
- FastAPI — web dashboard
