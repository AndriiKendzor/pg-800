# PG-800

## 🚀 About

PG-800 is an AI-powered web application designed to simplify communication with PostgreSQL databases.  
It integrates an OpenAI Large Language Model (LLM) to help users generate, understand, and execute SQL queries through an intelligent chat interface.

The application bridges the gap between natural language and SQL by allowing users to interact with their database using AI assistance.

---

## ✨ Key Features

### 🔌 PostgreSQL Connection
Securely connect to a PostgreSQL database server.

### 🗂 Schema Exploration
Browse database structure, including tables, columns, and indexes.

### 🧠 AI Knowledge Base Integration
Automatically upload and embed the entire database schema into the AI agent’s knowledge base for context-aware query generation.

### 💬 AI-Powered SQL Generation
Generate SQL queries using a built-in chat interface powered by an OpenAI LLM.

### ▶️ Query Execution & Result Analysis
Execute generated or custom SQL queries and explore results directly in the application.

### 💾 Session & Query History
Save generated queries and AI conversations for future reference.


## Requirements
- Python (recommended: 3.11+)
- Node.js (recommended: 18+; used only for Tailwind)

## Quick start (Windows)
### 1) Create & activate a virtual environment
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### 2) Install Python dependencies
```powershell
pip install -r requirements.txt
```

### 3) Configure environment variables
This project optionally loads variables from `.env` in the repo root.

Create `.env` and set at least:
```env
# Required if you want to save/use user API keys (encryption)
PG800_FERNET_KEY=PASTE_A_FERNET_KEY_HERE

# Optional model overrides
PG800_CHAT_MODEL=gpt-4o-mini
PG800_EMBED_MODEL=text-embedding-3-small
```

Generate a Fernet key:
```powershell
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

### 4) Apply migrations
```powershell
python manage.py migrate
```

### 5) Run the app
```powershell
python manage.py runserver 127.0.0.1:8000
```

Then open `http://127.0.0.1:8000/`.

## Convenience script
On Windows you can run:
```powershell
.\start.bat
```
This starts the Django dev server in a separate window.

## Tailwind CSS (optional)
Tailwind input/output paths:
- `static/tailwind_css/input.css`
- `static/tailwind_css/output.css`

Install Node dependencies:
```powershell
npm install
```

Watch & rebuild Tailwind on changes:
```powershell
npx tailwindcss -i .\static\tailwind_css\input.css -o .\static\tailwind_css\output.css --watch
```

One-time build (no watch):
```powershell
npx tailwindcss -i .\static\tailwind_css\input.css -o .\static\tailwind_css\output.css
```

## Notes
- Database: SQLite (`db.sqlite3`).
- Settings module: `config.settings`.
