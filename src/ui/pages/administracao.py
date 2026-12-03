import streamlit as st

from src.core.enums import PerfilUsuario
from src.domain.models import Usuario
from src.services.auth_service import AuthService
from src.ui.components import (
    cabecalho_pagina,
    executar_acao,
    exibir_tabela,
    formatar_data_hora,
    formatar_status_ativo,
)


def renderizar_administracao(auth_service: AuthService, usuario: Usuario) -> None:
    cabecalho_pagina(
        "Administração de Acesso",
        "Gestão de perfis e situação de usuários autenticados via conta Google.",
    )
    usuarios = auth_service.listar_usuarios(usuario)
    exibir_tabela(
        [
            {
                "ID": u.id,
                "Nome": u.nome,
                "E-mail": u.email,
                "Perfil": u.perfil.value,
                "Status": formatar_status_ativo(u.ativo),
                "Criado em": formatar_data_hora(u.criado_em),
            }
            for u in usuarios
        ],
        mensagem_vazia="Nenhum usuário cadastrado.",
    )

    if not usuarios:
        return

    st.divider()
    st.subheader("Alterar perfil ou status")
    mapa = {f"#{u.id} — {u.nome} ({u.email})": u for u in usuarios}
    selecionado = mapa[
        st.selectbox("Usuário", list(mapa.keys()), key="adm_usuario_sel")
    ]
    perfis = [p.value for p in PerfilUsuario]
    with st.form("form_alterar_perfil_usuario"):
        novo_perfil_str = st.selectbox(
            "Perfil de acesso",
            perfis,
            index=perfis.index(selecionado.perfil.value),
        )
        if st.form_submit_button("Salvar perfil", type="primary"):
            executar_acao(
                lambda: auth_service.alterar_perfil(
                    usuario, selecionado.id, PerfilUsuario(novo_perfil_str)
                ),
                f"Perfil de {selecionado.nome} atualizado com sucesso.",
            )

    rotulo_status = "Inativar usuário" if selecionado.ativo else "Reativar usuário"
    if st.button(rotulo_status, key=f"btn_status_usr_{selecionado.id}"):
        executar_acao(
            lambda: auth_service.alterar_status(
                usuario, selecionado.id, not selecionado.ativo
            ),
            f"Status de {selecionado.nome} atualizado com sucesso.",
        )
