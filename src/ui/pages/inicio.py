import html

import streamlit as st

from src.core.constants import ROTULOS_MODULO
from src.core.enums import ModuloSistema
from src.domain.models import Usuario
from src.ui.components import cabecalho_pagina

ETAPAS_FLUXO: tuple[tuple[str, str, str], ...] = (
    (
        "01",
        "Cadastros",
        "Base de pacientes, profissionais, fornecedores, produtos, serviços, convênios e categorias.",
    ),
    (
        "02",
        "Compras",
        "Registro de pedidos a fornecedores. O recebimento atualiza o estoque e gera conta a pagar.",
    ),
    (
        "03",
        "Estoque",
        "Posição atual, alertas de estoque mínimo e razão imutável de entradas, saídas e ajustes.",
    ),
    (
        "04",
        "Vendas",
        "Orçamentos e vendas de produtos ópticos e serviços, com baixa no estoque e conta a receber.",
    ),
    (
        "05",
        "Operacional",
        "Agendamento clínico sem conflito de horário, consumo de insumos e geração de cobrança.",
    ),
    (
        "06",
        "Financeiro",
        "Contas a pagar e receber, quitação no fluxo de caixa e estornos compensatórios.",
    ),
)


def renderizar_inicio(
    usuario: Usuario,
    modulos_disponiveis: list[ModuloSistema],
) -> None:
    cabecalho_pagina(
        "Clínica Oftalmológica",
        "Sistema de Gestão Integrado (ERP) para operação clínica, óptica, estoque e financeiro.",
        secao="Visão Geral",
    )

    col1, col2, col3 = st.columns(3)
    col1.metric("Usuário autenticado", usuario.nome)
    col2.metric("E-mail", usuario.email)
    col3.metric("Perfil de acesso", usuario.perfil.value)

    st.subheader("Fluxo integrado do ERP")
    cards_html = "".join(
        f"""
        <div class="fluxo-card">
            <span class="fluxo-numero">{numero}</span>
            <div class="fluxo-titulo">{html.escape(titulo)}</div>
            <p class="fluxo-texto">{html.escape(descricao)}</p>
        </div>
        """
        for numero, titulo, descricao in ETAPAS_FLUXO
    )
    st.markdown(f'<div class="fluxo-grid">{cards_html}</div>', unsafe_allow_html=True)

    st.subheader("Módulos liberados para o seu perfil")
    nomes_modulos = [
        ROTULOS_MODULO[modulo]
        for modulo in modulos_disponiveis
        if modulo != ModuloSistema.INICIO
    ]
    if nomes_modulos:
        pills_html = "".join(
            f'<span class="modulo-pill">{html.escape(nome)}</span>'
            for nome in nomes_modulos
        )
        st.markdown(
            f'<div class="modulos-lista">{pills_html}</div>',
            unsafe_allow_html=True,
        )
    else:
        st.info("Nenhum módulo adicional liberado.")
