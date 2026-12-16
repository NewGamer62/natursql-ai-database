"""Tests unitaires pour le Lot 2 (US-35 CSV reload, US-36 session signée, #10 déterminisme LLM)."""

from __future__ import annotations

import os
from unittest.mock import AsyncMock

import pytest

from NaturSQL import config, ui_gradio
from NaturSQL.ollama_client.async_client import AsyncOllamaClient
from NaturSQL.ollama_client.llm import LLMClient


# =====================================================================
# US-35 : Réactivation de l'export CSV depuis l'historique Markdown
# =====================================================================


def test_extract_markdown_table_rows_parses_standard_table():
    md = (
        "Voici les enseignants trouvés :\n\n"
        "| nom_ens | prenom_ens |\n"
        "| --- | --- |\n"
        "| Dupont | Jean |\n"
        "| Martin | Alice |\n\n"
        "*Vérifié.*"
    )
    rows = ui_gradio.extract_markdown_table_rows(md)
    assert rows == [
        {"nom_ens": "Dupont", "prenom_ens": "Jean"},
        {"nom_ens": "Martin", "prenom_ens": "Alice"},
    ]


def test_latest_csv_from_history_creates_csv_from_last_assistant_table():
    history = [
        {"role": "user", "content": "Liste des cours ?"},
        {
            "role": "assistant",
            "content": "| id_cours | intitule_cours |\n| --- | --- |\n| R1.01 | Initiation |",
        },
        {"role": "user", "content": "Merci"},
        {"role": "assistant", "content": "Avec plaisir."},
    ]
    csv_path = ui_gradio._latest_csv_from_history(history)
    assert csv_path is not None
    try:
        with open(csv_path, encoding="utf-8-sig") as f:
            content = f.read()
        assert "id_cours;intitule_cours" in content
        assert "R1.01;Initiation" in content
    finally:
        if os.path.exists(csv_path):
            os.remove(csv_path)


def test_latest_csv_from_history_returns_none_without_table():
    history = [
        {"role": "user", "content": "Bonjour"},
        {"role": "assistant", "content": "Bonjour, posez une question sur la base."},
    ]
    assert ui_gradio._latest_csv_from_history(history) is None


# =====================================================================
# US-36 : Jeton de session signé (persistance F5)
# =====================================================================


def test_session_token_roundtrip_and_tamper_rejection():
    token = ui_gradio._sign_session_token("Noa", "Gaillard", ttl_seconds=3600)
    assert ui_gradio._verify_session_token(token) == ("Noa", "Gaillard")

    # Signature altérée -> refusée
    bad_token = token[:-1] + ("0" if token[-1] != "0" else "1")
    assert ui_gradio._verify_session_token(bad_token) is None

    # Jeton expiré -> refusé
    expired = ui_gradio._sign_session_token("Noa", "Gaillard", ttl_seconds=-10)
    assert ui_gradio._verify_session_token(expired) is None


# =====================================================================
# Issue #10 : Déterminisme LLM (temperature=0 et seed fixe)
# =====================================================================


async def test_llm_sql_generation_uses_zero_temperature_and_fixed_seed(fake_ollama):
    fake, url = fake_ollama
    seen_options: list[dict] = []

    def responder(body):
        seen_options.append(body.get("options", {}))
        return 200, {"response": "SELECT id_cours FROM cours", "done_reason": "stop"}

    fake.responder = responder
    llm = LLMClient(AsyncOllamaClient(base_url=url, model="test-model"))

    await llm.generate_sql("Quels cours ?", "TABLE cours: id_cours varchar")
    await llm.generate_sql_with_values("Quels cours ?", "TABLE cours: id_cours varchar", [])

    assert len(seen_options) == 2
    for opts in seen_options:
        assert opts.get("temperature") == 0
        assert opts.get("seed") == config.OLLAMA_SEED
