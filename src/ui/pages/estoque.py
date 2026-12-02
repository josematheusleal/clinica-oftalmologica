from decimal import Decimal

import streamlit as st

from src.core.enums import TipoMovimentacaoEstoque
from src.domain.models import Usuario
from src.services.estoque_service import EstoqueService
from src.ui.components import (
    cabecalho_pagina,
    executar_acao,
    exibir_tabela,
    filtro_ativos,
    formatar_data_hora,
    formatar_moeda,
)


def _aba_posicao(service: EstoqueService, usuario: Usuario) -> None:
    apenas_ativos = filtro_ativos("est_pos_ativos")
    produtos = service.listar_posicao(usuario, apenas_ativos=apenas_ativos)
    alertas = service.listar_abaixo_do_minimo(usuario)

    valor_total = sum(
        (p.preco_custo * p.estoque_atual for p in produtos),
        Decimal("0.00"),
    )
    col1, col2, col3 = st.columns(3)
    col1.metric("Produtos listados", len(produtos))
    col2.metric("Abaixo ou no mínimo", len(alertas))
    col3.metric("Valor em estoque (custo)", formatar_moeda(valor_total))

    if alertas:
        st.warning(
            f"{len(alertas)} produto(s) ativo(s) atingiram ou ficaram abaixo do estoque mínimo."
        )

    exibir_tabela(
        [
            {
                "SKU": p.sku,
                "Produto": p.nome,
                "Tipo": p.tipo.value,
                "Categoria": p.categoria_nome,
                "Localização": p.localizacao or "—",
                "Saldo": f"{p.estoque_atual} {p.unidade}",
                "Mínimo": p.estoque_minimo,
                "Situação": (
                    "Repor" if p.estoque_atual <= p.estoque_minimo else "Normal"
                ),
                "Valor em estoque": formatar_moeda(p.preco_custo * p.estoque_atual),
            }
            for p in produtos
        ],
        mensagem_vazia="Nenhum produto cadastrado.",
    )


def _aba_movimentacoes(service: EstoqueService, usuario: Usuario) -> None:
    produtos = service.listar_posicao(usuario, apenas_ativos=False)
    opcoes_produto: dict[str, int | None] = {"Todos os produtos": None}
    for produto in produtos:
        opcoes_produto[f"{produto.sku} — {produto.nome}"] = produto.id

    opcoes_tipo: dict[str, TipoMovimentacaoEstoque | None] = {"Todos os tipos": None}
    for tipo in TipoMovimentacaoEstoque:
        opcoes_tipo[tipo.value] = tipo

    col1, col2 = st.columns(2)
    prod_rotulo = col1.selectbox(
        "Filtrar por produto", list(opcoes_produto.keys()), key="est_mov_prod"
    )
    tipo_rotulo = col2.selectbox(
        "Filtrar por tipo", list(opcoes_tipo.keys()), key="est_mov_tipo"
    )

    movimentacoes = service.listar_movimentacoes(
        usuario,
        produto_id=opcoes_produto[prod_rotulo],
        tipo=opcoes_tipo[tipo_rotulo],
    )
    exibir_tabela(
        [
            {
                "ID": m.id,
                "Data/Hora": formatar_data_hora(m.criado_em),
                "Produto": m.produto_nome,
                "Tipo": m.tipo.value,
                "Qtd": m.quantidade,
                "Saldo Ant.": m.saldo_anterior,
                "Saldo Post.": m.saldo_posterior,
                "Origem": (
                    f"{m.origem_tipo.value} #{m.origem_id}"
                    if m.origem_id
                    else m.origem_tipo.value
                ),
                "Motivo": m.motivo,
                "Usuário": m.usuario_nome,
            }
            for m in movimentacoes
        ],
        mensagem_vazia="Nenhuma movimentação registrada.",
    )


def _aba_ajuste(service: EstoqueService, usuario: Usuario) -> None:
    produtos = service.listar_posicao(usuario, apenas_ativos=True)
    if not produtos:
        st.info("Cadastre produtos ativos antes de realizar ajustes de inventário.")
        return

    mapa_produtos = {
        f"{p.sku} — {p.nome} (saldo atual: {p.estoque_atual} {p.unidade})": p.id
        for p in produtos
    }
    opcoes_ajuste = {
        "Entrada de inventário": TipoMovimentacaoEstoque.AJUSTE_ENTRADA,
        "Saída de inventário": TipoMovimentacaoEstoque.AJUSTE_SAIDA,
    }
    with st.form("form_ajuste_estoque"):
        produto_rotulo = st.selectbox("Produto", list(mapa_produtos.keys()))
        tipo_rotulo = st.selectbox("Tipo de ajuste", list(opcoes_ajuste.keys()))
        quantidade = st.number_input("Quantidade", min_value=1, step=1, value=1)
        motivo = st.text_input(
            "Motivo do ajuste",
            placeholder="Ex.: Contagem de inventário / Avaria / Saldo inicial",
        )
        if st.form_submit_button("Registrar ajuste", type="primary"):
            executar_acao(
                lambda: service.registrar_ajuste(
                    usuario,
                    produto_id=mapa_produtos[produto_rotulo],
                    tipo_ajuste=opcoes_ajuste[tipo_rotulo],
                    quantidade=int(quantidade),
                    motivo=motivo,
                ),
                "Ajuste de estoque registrado com sucesso.",
            )


def renderizar_estoque(service: EstoqueService, usuario: Usuario) -> None:
    cabecalho_pagina(
        "Estoque",
        "Posição de produtos e insumos, alertas de mínimo e razão imutável de movimentações.",
    )
    abas = st.tabs(["Posição Atual", "Movimentações (Razão)", "Ajuste de Inventário"])
    with abas[0]:
        _aba_posicao(service, usuario)
    with abas[1]:
        _aba_movimentacoes(service, usuario)
    with abas[2]:
        _aba_ajuste(service, usuario)
