# Telegram Summarizer

Web application for creating summaries of Telegram chats using AI (OpenAI, DeepSeek).

## Quick Start

### Requirements

- Python 3.10+
- Telegram API credentials (get them at https://my.telegram.org)
- API keys for OpenAI and/or DeepSeek

### Installation and Running

1. **Pre**

Clone the repository:
```bash
git clone <repository-url>
cd TgSummarizer
```

Create `.env` file:
```bash
cp .env.example .env
```
Edit `.env` and fill in the required variables.

2. **Installation**

Create a virtual environment and install dependencies:
```bash
python -m venv venv
source venv/bin/activate  # Linux/Mac
# or
venv\Scripts\activate  # Windows

pip install -r requirements.txt
```

3. **Run:**
```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Or use the script:
```bash
python run.py
```

The service will be available at `http://localhost:8000`

---

4. **Development:**

**For production:** FastAPI automatically serves the built frontend from `frontend/dist/`. If the `frontend/dist/` folder exists, the application will be available at `http://localhost:8000`.

**For frontend development** (if you need to modify the UI):
```bash
cd frontend
npm install
npm run dev
```
Frontend dev server will be available at `http://localhost:5173` (Vite dev server with hot-reload).

After making changes, build the frontend:
```bash
cd frontend
npm run build
```
Built files will be placed in `frontend/dist/`, and FastAPI will automatically start serving them.

---

## Docker

### Quick Start with Docker

**Important:** Make sure your `.env` file is configured before running docker-compose.

**Note:** Docker uses `network_mode: host` to allow Telegram API connections. This means the service will be accessible on `127.0.0.1:8000` on the host machine.

1. **Build and run with docker-compose:**
```bash
docker-compose up -d
```

2. **Or build and run manually:**
```bash
# Build the image
docker build -t telegram-summarizer .

# Run the container with host network
docker run -d \
  --name telegram-summarizer \
  --network host \
  --env-file .env \
  -v $(pwd)/sessions:/app/sessions \
  -v $(pwd)/summaries.db:/app/summaries.db \
  telegram-summarizer
```

3. **Access the application:**
Open `http://127.0.0.1:8000` in your browser.

### Docker Compose

The `docker-compose.yml` file includes:
- Automatic build of the application
- Host network mode (required for Telegram API connectivity)
- Volume mounts for sessions and database (data persists between restarts)
- DNS configuration for better connectivity
- Health checks
- Auto-restart on failure

**Why host network?** Telegram API can block connections from isolated Docker networks. Using `network_mode: host` gives the container direct access to the host network, which is necessary for Telegram connections to work properly.


## Important Information

### Data Storage

- **Telegram sessions** are stored locally in the `sessions/` folder in the project root. Each account has its own session file (`{account_name}.session`). These files contain authorization tokens and **should not** be shared with third parties.
- **Database** (SQLite) is stored in the `summaries.db` file in the project root. Contains the history of all created summaries.
- **User settings** (selected account, AI provider, prompt, chunk size) are saved in browser LocalStorage.

### Telegram Authorization

1. On first launch, open the `/login` page
2. Enter an account name (e.g., `main`, `work`, `personal`)
3. Scan the QR code in Telegram (Settings → Devices → Linked Devices)
4. If 2FA is enabled, enter your password
5. After successful authorization, you will be redirected to the main page

### Multiple Accounts

- You can add multiple Telegram accounts
- Switch between accounts via the dropdown in the header
- Each account has a separate session file

### Streaming Processing

- When processing **more than 120 messages**, streaming processing via SSE is automatically enabled
- Messages are split into chunks (default: 150 messages per chunk)
- Chunk size can be configured in the form (from 50 to 500 messages)
- Each chunk is processed with context from previous parts
- Results are displayed as they are processed

### API Endpoints

- `GET /api/v1/health` - service health check
- `POST /api/v1/summarize` - create summary (normal mode)
- `POST /api/v1/summarize/stream` - create summary with streaming (SSE)
- `GET /api/v1/chats` - list of chats with pagination
- `GET /api/v1/chats/{chat_id}` - chat information
- `GET /api/v1/providers` - list of available AI providers
- `GET /api/v1/summaries` - summary history
- `GET /api/v1/default-prompt` - default prompt
- `GET /api/v1/telegram/accounts` - list of accounts
- `POST /api/v1/telegram/accounts/switch` - switch account
- `POST /api/v1/telegram/qr-login` - authorization via QR code
- `GET /api/v1/telegram/qr-login/status` - authorization status
- `POST /api/v1/telegram/qr-login/password` - enter 2FA password
