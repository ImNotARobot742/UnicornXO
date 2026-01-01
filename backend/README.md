# XO - TicTacToe Backend (FastAPI)

This is a minimal FastAPI backend scaffold for the Tic-Tac-Toe MVP. It implements a simple WebSocket-based matchmaker and in-memory game manager for quick local testing.

Features:
- WebSocket endpoint at `/ws` for join/move messages
- In-memory matchmaking (pair players as they join)
- Game validation and broadcasting
- Health endpoint at `/health`

Quick start (PowerShell):

```powershell
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload
```

WebSocket protocol (JSON):
- Client sends: `{ "type": "join", "user": "alice" }` to join
- Server pairs two players and sends `{ "type": "start", "game_id": ..., "state": [...], "you": "alice" }`
- Client sends moves: `{ "type": "move", "game_id": "g...", "cell": 4 }`
- Server broadcasts updates and finished events

Notes:
- This is an MVP scaffold. For production, add persistent storage (Postgres), presence via Redis, authentication, and push notification integration (FCM/OneSignal/APNs).

Postgres persistence

This project supports optional game persistence via SQLAlchemy and a relational database.

Quick start (local Postgres):

1. Install dependencies that support Postgres (run from backend/):
   - Install SQLAlchemy: pip install SQLAlchemy
   - Install database driver: pip install psycopg2-binary

2. Create a Postgres database and set the `DATABASE_URL` environment variable, e.g.:
   - Windows PowerShell:
     $env:DATABASE_URL = "postgresql+psycopg2://user:password@localhost:5432/xo"

3. Start the server. The database tables will be created automatically on startup using SQLAlchemy's `Base.metadata.create_all()`.

Notes:
- In CI or development where SQLAlchemy is unavailable or incompatible (e.g., this environment), the server will still run with in-memory games (no persistence).
- For production, consider using Alembic for migrations instead of `create_all` and configure connection pooling for performance.
