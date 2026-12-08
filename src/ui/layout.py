import html
from dataclasses import dataclass

import streamlit as st

from src.core.auth import encerrar_sessao
from src.core.constants import ROTULOS_MODULO
from src.core.database import GerenciadorBanco
from src.core.enums import ModuloSistema
from src.domain.models import Usuario
from src.services.atendimento_service import AtendimentoService
from src.services.auth_service import AuthService
from src.services.cadastro_service import CadastroService
from src.services.compra_service import CompraService
from src.services.estoque_service import EstoqueService
from src.services.financeiro_service import FinanceiroService
from src.services.venda_service import VendaService


@dataclass(frozen=True)
class ContainerServicos:
    auth: AuthService
    cadastro: CadastroService
    estoque: EstoqueService
    compra: CompraService
    venda: VendaService
    atendimento: AtendimentoService
    financeiro: FinanceiroService


def construir_servicos(banco: GerenciadorBanco) -> ContainerServicos:
    auth = AuthService(banco)
    cadastro = CadastroService(banco, auth)
    estoque = EstoqueService(banco, auth)
    financeiro = FinanceiroService(banco, auth)
    compra = CompraService(banco, auth, estoque, financeiro)
    venda = VendaService(banco, auth, estoque, financeiro)
    atendimento = AtendimentoService(banco, auth, estoque, financeiro)
    return ContainerServicos(
        auth=auth,
        cadastro=cadastro,
        estoque=estoque,
        compra=compra,
        venda=venda,
        atendimento=atendimento,
        financeiro=financeiro,
    )


def listar_modulos_disponiveis(
    usuario: Usuario,
    auth_service: AuthService,
) -> list[ModuloSistema]:
    return [
        modulo
        for modulo in ModuloSistema
        if auth_service.pode_acessar(usuario, modulo)
    ]


def renderizar_barra_lateral(
    usuario: Usuario,
    modulos_disponiveis: list[ModuloSistema],
) -> ModuloSistema:
    st.sidebar.markdown(
        f"""
        <div class="sidebar-marca">
            <div class="sidebar-marca-sigla">ERP Oftalmologia</div>
            <div class="sidebar-marca-nome">Clínica Oftalmológica</div>
        </div>
        <div class="sidebar-user-card">
            <div class="sidebar-user-nome">{html.escape(usuario.nome)}</div>
            <div class="sidebar-user-email">{html.escape(usuario.email)}</div>
            <span class="perfil-badge">{html.escape(usuario.perfil.value)}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.sidebar.divider()

    mapa_rotulos = {ROTULOS_MODULO[m]: m for m in modulos_disponiveis}
    rotulo_escolhido = st.sidebar.radio(
        "Navegação",
        list(mapa_rotulos.keys()),
        key="menu_navegacao_principal",
    )

    st.sidebar.divider()
    st.sidebar.button("Sair", on_click=encerrar_sessao, use_container_width=True)
    return mapa_rotulos[rotulo_escolhido]
