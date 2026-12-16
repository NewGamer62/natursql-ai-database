"""Test E2E du parcours utilisateur complet (US-28) et couverture US-37/US-38/US-40/#10."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime
import os
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from NaturSQL import ui_gradio
from NaturSQL.ollama_client.llm import SQL_SYSTEM_PROMPT, Verification
from NaturSQL.service.auth import AuthResult
from NaturSQL.service.core import SQL_CHECK_CONCORDANT, CheckedQuery
from NaturSQL.storage.conversations import ConversationStorage, Message
from NaturSQL.storage.users import User


def _callback(app, name):
    return next(f for f in app.fns.values() if f.fn and f.fn.__name__ == name)


async def test_e2e_user_journey_signin_restore_chat_reload_csv_and_disconnect():
    """Valide le parcours complet : Connexion -> Restauration F5 -> Chat SQL -> Reload CSV -> Déconnexion."""
    user = User("Noa", "Gaillard", "hashed_pw", role="ADMIN")
    saved_messages: list[Message] = []

    with (
        patch("NaturSQL.ui_gradio.AuthService") as auth_cls,
        patch("NaturSQL.ui_gradio.ConversationStorage") as conv_cls,
        patch("NaturSQL.ui_gradio.get_system_status", return_value={"mariadb": True, "ollama": True}),
    ):
        auth = auth_cls.return_value
        auth.login.return_value = AuthResult(True, "Connexion réussie.", user=user)
        auth.storage.find_by_name.return_value = user

        storage = conv_cls.return_value
        storage.list_conversations.return_value = [
            SimpleNamespace(id=1, title="Liste des cours", created_at=datetime.now())
        ]
        storage.create_conversation.return_value = 1
        storage.get_user_activity_stats.return_value = {"conversations": 1, "questions": 1}
        storage.get_conversation_usage.return_value = None

        def add_msg(cid, role, content, sql_generated=None, **kwargs):
            saved_messages.append(
                Message(
                    id=len(saved_messages) + 1,
                    conversation_id=cid,
                    role=role,
                    content=content,
                    sql_generated=sql_generated,
                    created_at=datetime.now(),
                )
            )
            return len(saved_messages)

        storage.add_message.side_effect = add_msg
        storage.get_messages.side_effect = lambda cid: list(saved_messages)

        app = ui_gradio.build_app()

        # 1. Connexion -> génère un jeton signé de session
        signin_out = _callback(app, "do_sign_in").fn("Noa", "Gaillard", "Secret1!")
        session_user, token, view = signin_out[0], signin_out[1], signin_out[2]
        assert session_user == user
        assert view == "home"
        assert ui_gradio._verify_session_token(token) == ("Noa", "Gaillard")

        # 2. Rechargement F5 -> restaure l'utilisateur depuis le jeton signé
        restored = _callback(app, "restore_session").fn(token)
        assert restored[0] == user
        assert restored[2] == "home"

        # 3. Envoi d'une question -> réponse vérifiée avec tableau Markdown
        chat_upd, history = _callback(app, "add_user_msg").fn("Quels sont les cours ?", [])
        assert chat_upd["interactive"] is False
        with (
            patch("NaturSQL.ui_gradio.ask_database_checked", new_callable=AsyncMock) as ask,
            patch("NaturSQL.ui_gradio.LLMClient") as llm_cls,
        ):
            ask.return_value = CheckedQuery(
                "SELECT id_cours, intitule_cours FROM cours",
                [{"id_cours": "R1.01", "intitule_cours": "Initiation"}],
                SQL_CHECK_CONCORDANT,
            )
            llm_cls.return_value.summarize_results = AsyncMock(return_value="Le cours R1.01 est Initiation.")
            llm_cls.return_value.verify_answer = AsyncMock(return_value=Verification(True))
            replies = [r async for r in _callback(app, "bot_respond").fn(user, history, 1)]
        assert "| R1.01 |" in replies[-1][0][-1]["content"]

        # 4. Rechargement de la conversation -> bouton CSV réactivé (US-35)
        reloaded = _callback(app, "do_conv_action").fn('{"action":"select","cid":1}', user, None)
        csv_upd = reloaded[3]
        assert csv_upd["interactive"] is True
        csv_path = csv_upd["value"]
        assert csv_path and os.path.exists(csv_path)
        os.remove(csv_path)

        # 5. Déconnexion -> efface la session et le jeton
        disconnected = _callback(app, "do_disconnect").fn()
        assert disconnected[0] is None
        assert disconnected[1] == ""
        assert disconnected[2] == "signin"


def test_validated_sql_cache_normalization_and_persistence():
    """Vérifie la normalisation et le stockage du cache SQL validé (#10)."""
    assert ConversationStorage.normalize_question_key("  Quels   cours ? ") == "quels cours ?"

    executed: list[tuple[str, tuple]] = []

    class FakeCursor:
        def execute(self, sql, params=None):
            executed.append((sql, params or ()))

        def fetchone(self):
            return {"sql_query": "SELECT id_cours FROM cours"}

    @contextmanager
    def fake_tx():
        yield FakeCursor()

    with patch("NaturSQL.storage.conversations.db.transaction", fake_tx):
        storage = ConversationStorage()
        storage.save_validated_sql("Quels cours ?", "SELECT id_cours FROM cours")
        cached = storage.get_validated_sql("  quels   cours ? ")

    assert cached == "SELECT id_cours FROM cours"
    assert any("INSERT INTO validated_sql_cache" in sql for sql, _ in executed)


def test_sql_system_prompt_includes_us40_hardening_rules():
    """Vérifie que les règles US-40 (LIKE, num_sem, mono-requête) sont présentes dans le prompt."""
    assert "LIKE '%mot%'" in SQL_SYSTEM_PROMPT
    assert "num_sem" in SQL_SYSTEM_PROMPT
    assert "point-virgule" in SQL_SYSTEM_PROMPT
