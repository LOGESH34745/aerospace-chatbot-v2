# Skyify – Aerospace Technology Chatbot

An AI-powered aerospace knowledge assistant built with Claude API, FastAPI, and a clean white UI.

---

## Project Structure

```
aerospace-chatbot/
├── backend/
│   ├── app.py              # FastAPI main server
│   ├── claude_client.py    # Claude API integration
│   ├── excel_loader.py     # Load & parse Excel knowledge base
│   ├── retriever.py        # Keyword-based retrieval
│   ├── requirements.txt
│   └── data/
│       ├── knowledge.xlsx  # Your Skyify_Contents.xlsx (renamed)
│       └── chat_memory.db   # SQLite stores persistent conversations
├── frontend/
│   ├── index.html
│   ├── style.css
│   └── script.js
├── Dockerfile
├── docker-compose.yml
├── .env.example
└── README.md
```

---

## Prerequisites

- Python 3.10+
- An Anthropic API key (https://console.anthropic.com/)
- Docker & Docker Compose (for containerized deployment)

---

## 1. Run Locally (Without Docker)

### Step 1: Clone / place files
Ensure the project folder is set up as shown above.

### Step 2: Create .env file
```bash
cp .env.example .env
# Edit .env and add your ANTHROPIC_API_KEY
```

### Step 3: Install dependencies
```bash
cd backend
pip install -r requirements.txt
```

### Step 4: Start the server
```bash
# From the backend/ directory
uvicorn app:app --reload --host 0.0.0.0 --port 8000
```

### Step 5: Open the chatbot
Navigate to: http://localhost:8000

---

## 2. Run with Docker

### Step 1: Create .env file
```bash
cp .env.example .env
# Add your ANTHROPIC_API_KEY to .env
```

### Step 2: Build and run
```bash
docker-compose up --build
```

### Step 3: Open the chatbot
Navigate to: http://localhost:8000

### Stop the container
```bash
docker-compose down
```

---

## 3. Deploy to Cloud

### Option A: Render.com (Recommended – Free Tier Available)

1. Push your project to a GitHub repository.
2. Go to https://render.com → New → Web Service.
3. Connect your GitHub repo.
4. Settings:
   - **Runtime**: Docker
   - **Port**: 8000
5. Add environment variable: `ANTHROPIC_API_KEY = your_key`
6. Deploy → you'll get a URL like `https://skyify-chatbot.onrender.com`

### Option B: Railway.app

1. Go to https://railway.app → New Project → Deploy from GitHub.
2. Add `ANTHROPIC_API_KEY` as an environment variable.
3. Railway auto-detects the Dockerfile and deploys.

### Option C: Fly.io

```bash
# Install flyctl
curl -L https://fly.io/install.sh | sh

# Launch app
fly launch

# Set secrets
fly secrets set ANTHROPIC_API_KEY=your_key

# Deploy
fly deploy
```

---

## 4. Embed in Your Website

Once deployed, add this link anywhere on your website:

```html
<a href="https://your-chatbot-url.com" target="_blank" rel="noopener noreferrer">
  Chat with Skyify
</a>
```

Or as a button:

```html
<a href="https://your-chatbot-url.com" target="_blank" rel="noopener noreferrer"
   style="display:inline-block;padding:12px 24px;background:#1a73e8;color:#fff;border-radius:8px;text-decoration:none;font-family:sans-serif;font-weight:600;">
  🚀 Ask Skyify
</a>
```

---

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET    | `/`      | Serves the chatbot UI |
| GET    | `/health`| Health check + KB entry count |
| POST   | `/chat`  | Main chat endpoint |

### POST /chat

**Request:**
```json
{ "message": "What are UAV components?" }
```

**Response:**
```json
{
  "answer": "UAV components include frames, propellers, motors...",
  "sources": [
    {
      "domain": "UAV",
      "topic": "UAV Components & Payloads",
      "url": "https://www.academyinnovaworld.org/..."
    }
  ]
}
```

---

## Updating the Knowledge Base

1. Replace `backend/data/knowledge.xlsx` with your new file (keep column structure).
2. Restart the server — it reloads on startup.

---

## Security Notes

- Never commit `.env` to version control.
- `.env.example` is safe to commit (no real keys).
- The API key is loaded server-side only; it is never exposed to the browser.
