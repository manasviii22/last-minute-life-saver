# ⚡ The Last-Minute Life Saver
### An AI-powered productivity companion that helps you *finish*, not just remember.

## Problem
Reminders are passive — people ignore notifications and still miss deadlines.
This app proactively **prioritizes, schedules, and pushes users to take action**,
instead of just pinging them.

## Key Features (mapped to challenge requirements)
| Requirement | Implementation |
|---|---|
| Intelligent task prioritization | `compute_ai_score()` — weighted urgency/importance/effort algorithm, recalculated live |
| AI-powered scheduling assistance | `/api/schedule` — auto-places top-priority tasks into open time blocks over the next 3 days |
| Personalized productivity recommendations | `/api/insights` — dynamic AI tips based on overdue/critical task counts and completion rate |
| Context-aware reminders | Each task card shows a tailored recommendation (e.g. "Critical: due in under 3 hours, start now") that changes as the deadline approaches |
| Calendar integration | "Auto-Schedule My Day" generates a concrete time-blocked plan |
| Goal & habit tracking | Habit tracker with streaks and weekly targets |
| Voice-enabled assistance | "Voice Add" button uses the Web Speech API to add tasks hands-free |
| Autonomous task planning | The scheduler doesn't just suggest — it assigns exact start/end times automatically |

## Architecture
- **Backend:** Python Flask (`app.py`) — REST API
- **Database:** SQLite (`lifesaver.db`, auto-created) — tasks, habits, activity log
- **Frontend:** HTML/CSS/vanilla JS (`templates/`, `static/`) — no build step needed
- **AI Engine:** Custom heuristic scoring engine (urgency exponential decay + importance + effort-vs-time-remaining), fully explainable and instantly demoable without external API keys

## How to Run

```bash
cd lastminute
pip install -r requirements.txt
python app.py
```

Then open: **http://localhost:5000**

The database is created automatically on first run.

## Demo Flow (for judges)
1. Add a task due in 2 hours with high importance → watch the AI score spike and the recommendation turn critical (🔥).
2. Add a low-priority task due in 5 days → see it ranked lower automatically.
3. Click **"Auto-Schedule My Day"** → AI assigns concrete time blocks for your tasks.
4. Add a task by **voice** using the mic button.
5. Check the **insights bar** — overdue/critical counts and completion rate update live.
6. Add a habit and check in to build a streak.

## Why this goes beyond a reminder app
- Scoring is **continuous and exponential**, so urgency genuinely escalates as deadlines near (not a static priority flag).
- Scheduling is **autonomous**: it doesn't just say "do this soon," it tells you exactly *when*.
- Recommendations are **context-aware text**, not generic push notifications.
- Everything is backed by a real database and a real API — extensible to calendar sync, LLM-based natural language task parsing, and push notifications.

## Future Extensions
- Plug in Claude/GPT for natural-language task creation ("remind me to submit the report by Friday at 5")
- Google/Outlook Calendar two-way sync
- Push notifications / SMS nudges at AI-determined optimal times
- Mobile app wrapper
