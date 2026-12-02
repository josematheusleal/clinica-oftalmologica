import os
import tomllib
from pathlib import Path

from dotenv import load_dotenv

from src.core.exceptions import ErroConfiguracao

BASE_DIR = Path(__file__).resolve().parent.parent.parent
SECRETS_PATH = BASE_DIR / ".streamlit" / "secrets.toml"


def _ler_database_url_streamlit() -> str | None:
    try:
        import streamlit as st

        valor = st.secrets.get("DATABASE_URL")
        if isinstance(valor, str) and valor.strip():
            return valor.strip()
    except Exception:
        return None
    return None


def _ler_database_url_arquivo() -> str | None:
    if not SECRETS_PATH.exists():
        return None
    with SECRETS_PATH.open("rb") as arquivo:
        segredos = tomllib.load(arquivo)
    valor = segredos.get("DATABASE_URL")
    if isinstance(valor, str) and valor.strip():
        return valor.strip()
    return None


def obter_database_url() -> str:
    load_dotenv(BASE_DIR / ".env")
    url_ambiente = os.getenv("DATABASE_URL")
    if url_ambiente and url_ambiente.strip():
        return url_ambiente.strip()

    url_streamlit = _ler_database_url_streamlit()
    if url_streamlit:
        return url_streamlit

    url_arquivo = _ler_database_url_arquivo()
    if url_arquivo:
        return url_arquivo

    raise ErroConfiguracao(
        "DATABASE_URL não configurada no ambiente nem em .streamlit/secrets.toml."
    )
