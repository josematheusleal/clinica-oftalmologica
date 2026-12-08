from datetime import date, timedelta
from decimal import Decimal
from typing import Any

import streamlit as st

from src.core.enums import StatusCompra
from src.domain.models import ItemCompraEntrada, Usuario
from src.services.cadastro_service import CadastroService
from src.services.compra_service import CompraService
from src.ui.components import (
    cabecalho_pagina,
    executar_acao,
    exibir_tabela,
    formatar_data,
    formatar_data_hora,
    formatar_moeda,
)

CHAVE_ITENS_COMPRA = "itens_nova_compra"


def _aba_pedidos(
    compra_service: CompraService,
    usuario: Usuario,
    pode_operar: bool,
) -> None:
    opcoes_status: dict[str, StatusCompra | None] = {"Todos os status": None}
    for status in StatusCompra:
        opcoes_status[status.value] = status
    filtro_rotulo = st.selectbox(
        "Filtrar por status", list(opcoes_status.keys()), key="comp_filtro_status"
    )
    compras = compra_service.listar_compras(
        usuario, status=opcoes_status[filtro_rotulo]
    )
    exibir_tabela(
        [
            {
                "ID": c.id,
                "Data": formatar_data_hora(c.criado_em),
                "Fornecedor": c.fornecedor_nome,
                "Status": c.status.value,
                "Vencimento": formatar_data(c.data_vencimento),
                "Valor total": formatar_moeda(c.valor_total),
                "Recebida em": formatar_data_hora(c.recebida_em),
                "Usuário": c.usuario_nome,
            }
            for c in compras
        ],
        mensagem_vazia="Nenhum pedido de compra registrado.",
    )

    if not compras:
        return

    st.divider()
    st.subheader("Detalhes e ações do pedido")
    mapa = {
        f"#{c.id} - {c.fornecedor_nome} ({c.status.value}) - {formatar_moeda(c.valor_total)}": c.id
        for c in compras
    }
    compra_id = mapa[
        st.selectbox("Selecione o pedido", list(mapa.keys()), key="comp_det_sel")
    ]
    detalhe = compra_service.buscar_compra(usuario, compra_id)
    exibir_tabela(
        [
            {
                "Produto": item.produto_nome,
                "Quantidade": item.quantidade,
                "Custo unitário": formatar_moeda(item.custo_unitario),
                "Subtotal": formatar_moeda(item.subtotal),
            }
            for item in detalhe.itens
        ]
    )
    if detalhe.observacao:
        st.caption(f"Observação: {detalhe.observacao}")

    if pode_operar and detalhe.status == StatusCompra.PENDENTE:
        col1, col2 = st.columns(2)
        if col1.button(
            "Receber compra (entra no estoque + gera conta a pagar)",
            type="primary",
            key=f"btn_rec_comp_{detalhe.id}",
        ):
            executar_acao(
                lambda: compra_service.receber_compra(usuario, detalhe.id),
                f"Compra #{detalhe.id} recebida! Estoque atualizado e conta a pagar gerada.",
            )
        if col2.button(
            "Cancelar compra",
            key=f"btn_canc_comp_{detalhe.id}",
        ):
            executar_acao(
                lambda: compra_service.cancelar_compra(usuario, detalhe.id),
                f"Compra #{detalhe.id} cancelada.",
            )


def _aba_nova_compra(
    compra_service: CompraService,
    cadastro_service: CadastroService,
    usuario: Usuario,
) -> None:
    fornecedores = cadastro_service.listar_fornecedores(usuario, apenas_ativos=True)
    produtos = cadastro_service.listar_produtos(usuario, apenas_ativos=True)
    if not fornecedores or not produtos:
        st.warning(
            "Cadastre ao menos um fornecedor ativo e um produto ativo antes de criar uma compra."
        )
        return

    if CHAVE_ITENS_COMPRA not in st.session_state:
        st.session_state[CHAVE_ITENS_COMPRA] = []

    mapa_produtos = {
        f"{p.sku} - {p.nome} (custo atual: {formatar_moeda(p.preco_custo)})": p
        for p in produtos
    }
    st.subheader("1. Adicionar itens")
    col1, col2, col3 = st.columns([3, 1, 1])
    prod_selecionado = mapa_produtos[
        col1.selectbox("Produto", list(mapa_produtos.keys()), key="comp_add_prod")
    ]
    qtd = col2.number_input("Qtd", min_value=1, step=1, value=1, key="comp_add_qtd")
    custo = col3.number_input(
        "Custo unit. (R$)",
        min_value=0.0,
        step=1.0,
        value=float(prod_selecionado.preco_custo),
        key=f"comp_add_custo_{prod_selecionado.id}",
    )
    if st.button("Adicionar item ao pedido"):
        st.session_state[CHAVE_ITENS_COMPRA].append(
            {
                "produto_id": prod_selecionado.id,
                "produto_nome": prod_selecionado.nome,
                "quantidade": int(qtd),
                "custo_unitario": Decimal(str(custo)),
            }
        )
        st.rerun()

    itens_atuais: list[dict[str, Any]] = st.session_state[CHAVE_ITENS_COMPRA]
    if itens_atuais:
        total = sum(
            (i["custo_unitario"] * i["quantidade"] for i in itens_atuais),
            Decimal("0.00"),
        )
        exibir_tabela(
            [
                {
                    "Produto": i["produto_nome"],
                    "Quantidade": i["quantidade"],
                    "Custo unitário": formatar_moeda(i["custo_unitario"]),
                    "Subtotal": formatar_moeda(i["custo_unitario"] * i["quantidade"]),
                }
                for i in itens_atuais
            ]
        )
        st.metric("Total previsto da compra", formatar_moeda(total))
        if st.button("Limpar itens"):
            st.session_state[CHAVE_ITENS_COMPRA] = []
            st.rerun()

    st.divider()
    st.subheader("2. Finalizar pedido")
    mapa_forn = {f"{f.razao_social} ({f.cnpj})": f.id for f in fornecedores}
    with st.form("form_finalizar_compra"):
        forn_rotulo = st.selectbox("Fornecedor", list(mapa_forn.keys()))
        vencimento = st.date_input(
            "Vencimento da conta a pagar",
            value=date.today() + timedelta(days=30),
        )
        observacao = st.text_input("Observação")
        if st.form_submit_button("Registrar pedido de compra", type="primary"):
            entradas = [
                ItemCompraEntrada(
                    produto_id=i["produto_id"],
                    quantidade=i["quantidade"],
                    custo_unitario=i["custo_unitario"],
                )
                for i in st.session_state[CHAVE_ITENS_COMPRA]
            ]
            criada = executar_acao(
                lambda: compra_service.criar_compra(
                    usuario,
                    fornecedor_id=mapa_forn[forn_rotulo],
                    data_vencimento=vencimento,
                    itens=entradas,
                    observacao=observacao,
                ),
                "Pedido de compra registrado com sucesso.",
                recarregar=False,
            )
            if criada:
                st.session_state[CHAVE_ITENS_COMPRA] = []
                st.rerun()


def renderizar_compras(
    compra_service: CompraService,
    cadastro_service: CadastroService,
    usuario: Usuario,
) -> None:
    cabecalho_pagina(
        "Compras",
        "Aquisições de produtos ópticos e insumos junto a fornecedores.",
    )
    pode_operar = compra_service.pode_operar(usuario)
    if not pode_operar:
        st.info("Modo somente leitura para o seu perfil.")
        _aba_pedidos(compra_service, usuario, pode_operar=False)
        return

    abas = st.tabs(["Pedidos de Compra", "Nova Compra"])
    with abas[0]:
        _aba_pedidos(compra_service, usuario, pode_operar=True)
    with abas[1]:
        _aba_nova_compra(compra_service, cadastro_service, usuario)
