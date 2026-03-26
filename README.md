# tom-service-chat

Browser-facing chat service for the TOM workspace.

## Role

- stores user-to-conversation metadata in `chatdb`
- exposes conversation APIs for the frontend
- relays thread and message execution to `tom-service-aegra`

This repo is intentionally modeled after `chat-base-starter/chat-service` and is meant to pair with a separate Aegra runtime repo.

## Environment

Copy `.env.example` to `.env` and adjust values as needed.

- `AEGRA_API_URL`: base URL for the Aegra runtime
- `AEGRA_ASSISTANT_ID`: graph/assistant identifier to invoke
- `GATEWAY_SECRET`: shared secret expected from the upstream gateway or BFF
- `DATABASE_URL`: PostgreSQL URL for the chat metadata database
- `USER_SERVICE_BASE_URL`: base URL for TOM user service profile lookup

## Local run

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## API surface

- `GET /health`
- `GET /api/chat/conversations`
- `POST /api/chat/conversations`
- `GET /api/chat/conversations/{conversation_id}`
- `POST /api/chat/conversations/{conversation_id}/messages`
