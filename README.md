# ✦ TaskFlow

A full-stack task manager with login, database and REST API.

**Live demo:** ADD-YOUR-LIVE-LINK-HERE

## Features
- Signup, login and logout with hashed passwords
- Kanban board (To Do, Doing, Done) with drag and drop
- Priority, due dates, overdue alerts, search and filter
- Progress bar, dark mode, mobile friendly
- Each user sees only their own tasks

## Tech stack
Python (Flask), SQLite, HTML, CSS, JavaScript

## Run locally
```bash
pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000

## REST API
| Method | Endpoint | Purpose |
|---|---|---|
| POST | /api/register | Create account |
| POST | /api/login | Log in |
| POST | /api/logout | Log out |
| GET | /api/me | Current user |
| GET | /api/tasks | List tasks |
| POST | /api/tasks | Add task |
| PUT | /api/tasks/<id> | Update task |
| DELETE | /api/tasks/<id> | Delete task |

POST, PUT and DELETE need `Content-Type: application/json`.

## Tests
```bash
python -m unittest discover tests
```
