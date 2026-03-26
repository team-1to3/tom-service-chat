from typing import Any, Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models import Conversation
from app.services.aegra_client import AegraClient


BOOTSTRAP_PROMPT = (
    "상담을 시작해줘. 먼저 간단히 인사하고 학생의 학년과 관심 분야를 물어봐."
)


class ChatService:
    def __init__(self, aegra_client: AegraClient) -> None:
        self.aegra_client = aegra_client

    async def list_conversations(self, db: Session, user_id: str) -> list[Conversation]:
        return (
            db.query(Conversation)
            .filter(Conversation.user_id == user_id)
            .order_by(Conversation.updated_at.desc())
            .all()
        )

    async def create_conversation(
        self,
        db: Session,
        user_id: str,
        username: str,
        title: Optional[str],
        request_id: str,
    ) -> Conversation:
        aegra_thread_id = await self.aegra_client.create_thread(request_id)
        conversation = Conversation(
            user_id=user_id,
            username=username,
            title=title or "새 대화",
            aegra_thread_id=aegra_thread_id,
        )
        db.add(conversation)
        db.commit()
        db.refresh(conversation)
        return conversation

    async def bootstrap_conversation(
        self,
        db: Session,
        conversation_id: str,
        user_id: str,
        user_email: str,
        username: str,
        request_id: str,
    ) -> dict[str, Any]:
        conversation = self._require_conversation(db, conversation_id, user_id)
        state = await self.aegra_client.get_thread_state(
            conversation.aegra_thread_id, request_id
        )
        existing_messages = self._extract_messages(state)
        if existing_messages:
            return {"conversation": conversation, "messages": existing_messages}

        result = await self.aegra_client.run_message(
            conversation.aegra_thread_id,
            BOOTSTRAP_PROMPT,
            request_id,
            {
                "user_email": user_email,
                "username": username,
                "conversation_id": conversation.id,
            },
        )
        messages = self._normalize_messages(result["messages"])
        if (
            messages
            and messages[0].get("role") == "human"
            and messages[0].get("content") == BOOTSTRAP_PROMPT
        ):
            messages = messages[1:]

        return {
            "conversation": conversation,
            "messages": messages,
        }

    async def get_conversation(
        self, db: Session, conversation_id: str, user_id: str, request_id: str
    ) -> dict[str, Any]:
        conversation = self._require_conversation(db, conversation_id, user_id)
        state = await self.aegra_client.get_thread_state(
            conversation.aegra_thread_id, request_id
        )
        messages = self._extract_messages(state)
        return {"conversation": conversation, "messages": messages}

    async def send_message(
        self,
        db: Session,
        conversation_id: str,
        user_id: str,
        user_email: str,
        username: str,
        content: str,
        request_id: str,
    ) -> dict[str, Any]:
        conversation = self._require_conversation(db, conversation_id, user_id)
        result = await self.aegra_client.run_message(
            conversation.aegra_thread_id,
            content,
            request_id,
            {
                "user_email": user_email,
                "username": username,
                "conversation_id": conversation.id,
            },
        )
        if conversation.title == "새 대화":
            conversation.title = content[:40]
        db.add(conversation)
        db.commit()
        db.refresh(conversation)
        return {
            "conversation": conversation,
            "messages": self._normalize_messages(result["messages"]),
        }

    async def delete_conversations_by_user_id(self, db: Session, user_id: str) -> int:
        conversations = (
            db.query(Conversation).filter(Conversation.user_id == user_id).all()
        )
        deleted_count = len(conversations)
        for conversation in conversations:
            db.delete(conversation)
        db.commit()
        return deleted_count

    def _require_conversation(
        self, db: Session, conversation_id: str, user_id: str
    ) -> Conversation:
        conversation = (
            db.query(Conversation)
            .filter(Conversation.id == conversation_id, Conversation.user_id == user_id)
            .first()
        )
        if conversation is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found"
            )
        return conversation

    def _extract_messages(self, state: dict[str, Any]) -> list[dict[str, Any]]:
        values = state.get("values", {})
        return self._normalize_messages(values.get("messages", []))

    def _normalize_messages(
        self, messages: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        normalized_messages: list[dict[str, Any]] = []
        for message in messages:
            message_type = message.get("type")
            if message_type not in {"human", "ai"}:
                continue

            content = message.get("content")
            normalized_content = self._normalize_content(content)
            if not normalized_content.strip():
                continue

            normalized_messages.append(
                {
                    **message,
                    "content": normalized_content,
                    "role": "human" if message_type == "human" else "ai",
                }
            )

        return normalized_messages

    def _normalize_content(self, content: Any) -> str:
        if isinstance(content, str):
            return content
        if content is None:
            return ""
        if isinstance(content, list):
            parts: list[str] = []
            for item in content:
                if isinstance(item, str):
                    parts.append(item)
                elif isinstance(item, dict):
                    text = item.get("text")
                    if isinstance(text, str):
                        parts.append(text)
            return "".join(parts).strip()
        if isinstance(content, dict):
            text = content.get("text")
            if isinstance(text, str):
                return text
        return str(content).strip()
