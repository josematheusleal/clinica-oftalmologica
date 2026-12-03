import streamlit as st

from src.core.constants import ROTULOS_MODULO
from src.core.enums import ModuloSistema
from src.domain.models import Usuario
from src.ui.components import cabecalho_pagina


def renderizar_inicio(
    usuario: Usuario,
    modulos_disponiveis: list[ModuloSistema],
) -> None:
    cabecalho_pagina(
        "Clínica Oftalmológica — Sistema de Gestão (ERP)",
        "Plataforma operacional integrada da 1ª VA.",
    )

    col1, col2, col3 = st.columns(3)
    col1.metric("Usuário autenticado", usuario.nome)
    col2.metric("E-mail", usuario.email)
    col3.metric("Perfil de acesso", usuario.perfil.value)

    st.divider()
    st.subheader("Fluxo integrado do ERP")
    st.markdown(
        "1. **Cadastros**: base de pacientes, profissionais, fornecedores, produtos, serviços, convênios e categorias.\n"
        "2. **Compras**: registro de pedidos; ao receber, atualiza o **Estoque** e gera conta a pagar no **Financeiro**.\n"
        "3. **Estoque**: posição atual, alertas de estoque mínimo e razão imutável de movimentações.\n"
        "4. **Vendas**: orçamentos e vendas de produtos ópticos/serviços; ao confirmar, baixa o **Estoque** e gera conta a receber no **Financeiro**.\n"
        "5. **Operacional**: agendamento de atendimentos clínicos sem conflito de horário; ao concluir, consome insumos do **Estoque** e gera conta a receber no **Financeiro**.\n"
        "6. **Financeiro**: contas a pagar/receber, quitação com movimentação no fluxo de caixa e estornos compensatórios."
    )

    st.subheader("Módulos liberados para o seu perfil")
    nomes_modulos = [
        ROTULOS_MODULO[modulo]
        for modulo in modulos_disponiveis
        if modulo != ModuloSistema.INICIO
    ]
    st.write(", ".join(nomes_modulos) if nomes_modulos else "Nenhum módulo adicional.")
