import html

import streamlit as st

from src.core.constants import NOME_APLICACAO
from src.core.exceptions import ErroAcessoNegado, ErroDominio
from src.domain.models import Usuario
from src.services.auth_service import AuthService

CHAVE_SESSAO_USUARIO = "usuario_autenticado"


def _usuario_google_logado() -> bool:
    return bool(getattr(st.user, "is_logged_in", False))


def _extrair_dados_google() -> tuple[str, str]:
    email = str(getattr(st.user, "email", "") or "")
    nome = str(getattr(st.user, "name", "") or "")
    return email, nome


def encerrar_sessao() -> None:
    st.session_state.pop(CHAVE_SESSAO_USUARIO, None)
    st.logout()


def exigir_autenticacao(auth_service: AuthService) -> Usuario:
    if not _usuario_google_logado():
        st.session_state.pop(CHAVE_SESSAO_USUARIO, None)
        _, coluna_central, _ = st.columns([1, 1.35, 1])
        with coluna_central:
            st.markdown(
                f"""
                <div class="login-card">
                    <div class="login-kicker">Acesso Restrito</div>
                    <h1 class="login-titulo">{html.escape(NOME_APLICACAO)}</h1>
                    <p class="login-texto">
                        Entre com sua conta Google institucional ou pessoal para acessar os módulos do sistema.
                    </p>
                </div>
                """,
                unsafe_allow_html=True,
            )
            st.button(
                "Entrar com Google",
                type="primary",
                on_click=st.login,
                use_container_width=True,
            )
        st.stop()

    email, nome = _extrair_dados_google()
    em_sessao = st.session_state.get(CHAVE_SESSAO_USUARIO)
    if isinstance(em_sessao, Usuario) and em_sessao.email == email.strip().lower():
        return em_sessao

    try:
        usuario = auth_service.sincronizar_usuario_google(email=email, nome=nome)
    except ErroAcessoNegado as erro:
        st.error(str(erro))
        st.button("Sair", on_click=encerrar_sessao)
        st.stop()
    except ErroDominio as erro:
        st.error(str(erro))
        st.stop()

    st.session_state[CHAVE_SESSAO_USUARIO] = usuario
    return usuario
