from datetime import date, timedelta
from decimal import Decimal

import streamlit as st

from src.core.enums import (
    CategoriaFinanceira,
    FormaPagamento,
    OrigemOperacao,
    StatusContaFinanceira,
    TipoContaFinanceira,
    TipoLancamentoCaixa,
)
from src.domain.models import Usuario
from src.services.financeiro_service import FinanceiroService
from src.ui.components import (
    cabecalho_pagina,
    executar_acao,
    exibir_tabela,
    formatar_data,
    formatar_data_hora,
    formatar_moeda,
)


def _aba_contas(service: FinanceiroService, usuario: Usuario) -> None:
    opcoes_tipo: dict[str, TipoContaFinanceira | None] = {"Todos os tipos": None}
    for tipo in TipoContaFinanceira:
        opcoes_tipo[tipo.value] = tipo

    opcoes_status: dict[str, StatusContaFinanceira | None] = {"Todos os status": None}
    for status in StatusContaFinanceira:
        opcoes_status[status.value] = status

    col1, col2 = st.columns(2)
    tipo_rotulo = col1.selectbox(
        "Filtrar por tipo", list(opcoes_tipo.keys()), key="fin_filtro_tipo"
    )
    status_rotulo = col2.selectbox(
        "Filtrar por status", list(opcoes_status.keys()), key="fin_filtro_status"
    )

    contas = service.listar_contas(
        usuario,
        tipo=opcoes_tipo[tipo_rotulo],
        status=opcoes_status[status_rotulo],
    )
    exibir_tabela(
        [
            {
                "ID": c.id,
                "Tipo": c.tipo.value,
                "Descrição": c.descricao,
                "Categoria": c.categoria.value,
                "Valor": formatar_moeda(c.valor),
                "Vencimento": formatar_data(c.data_vencimento),
                "Status": c.status.value,
                "Origem": (
                    f"{c.origem_tipo.value} #{c.origem_id}"
                    if c.origem_id is not None
                    else c.origem_tipo.value
                ),
                "Quitada em": formatar_data_hora(c.quitada_em),
                "Usuário": c.usuario_nome,
            }
            for c in contas
        ],
        mensagem_vazia="Nenhuma conta financeira encontrada.",
    )

    abertas = [c for c in contas if c.status == StatusContaFinanceira.ABERTA]
    if not abertas:
        return

    st.divider()
    st.subheader("Quitar ou cancelar conta em aberto")
    mapa_abertas = {
        f"#{c.id} — [{c.tipo.value}] {c.descricao} ({formatar_moeda(c.valor)})": c
        for c in abertas
    }
    selecionada = mapa_abertas[
        st.selectbox("Conta em aberto", list(mapa_abertas.keys()), key="fin_conta_sel")
    ]
    formas = [fp.value for fp in FormaPagamento]
    forma_str = st.selectbox(
        "Forma de pagamento/recebimento", formas, key=f"fin_fp_{selecionada.id}"
    )

    col_a1, col_a2 = st.columns(2)
    if col_a1.button(
        "Quitar conta (gera lançamento no caixa)",
        type="primary",
        key=f"btn_quitar_conta_{selecionada.id}",
    ):
        executar_acao(
            lambda: service.quitar_conta(
                usuario,
                conta_id=selecionada.id,
                forma_pagamento=FormaPagamento(forma_str),
            ),
            f"Conta #{selecionada.id} quitada e lançada no fluxo de caixa!",
        )

    if selecionada.origem_tipo == OrigemOperacao.MANUAL:
        if col_a2.button(
            "Cancelar conta manual",
            key=f"btn_canc_conta_{selecionada.id}",
        ):
            executar_acao(
                lambda: service.cancelar_conta_manual(usuario, selecionada.id),
                f"Conta manual #{selecionada.id} cancelada.",
            )


def _aba_fluxo_caixa(service: FinanceiroService, usuario: Usuario) -> None:
    opcoes_tipo: dict[str, TipoLancamentoCaixa | None] = {"Todos os tipos": None}
    for tipo in TipoLancamentoCaixa:
        opcoes_tipo[tipo.value] = tipo

    tipo_rotulo = st.selectbox(
        "Filtrar por tipo de lançamento",
        list(opcoes_tipo.keys()),
        key="fin_caixa_filtro",
    )
    lancamentos = service.listar_lancamentos_caixa(
        usuario, tipo=opcoes_tipo[tipo_rotulo]
    )
    exibir_tabela(
        [
            {
                "ID": l.id,
                "Data/Hora": formatar_data_hora(l.criado_em),
                "Tipo": l.tipo.value,
                "Valor": formatar_moeda(l.valor),
                "Pagamento": l.forma_pagamento.value,
                "Descrição": l.descricao,
                "Conta": f"#{l.conta_id}" if l.conta_id is not None else "—",
                "Estorno de": (
                    f"#{l.lancamento_estornado_id}"
                    if l.lancamento_estornado_id is not None
                    else "—"
                ),
                "Usuário": l.usuario_nome,
            }
            for l in lancamentos
        ],
        mensagem_vazia="Nenhum lançamento de caixa registrado.",
    )

    originais = [
        l
        for l in lancamentos
        if l.tipo in (TipoLancamentoCaixa.ENTRADA, TipoLancamentoCaixa.SAIDA)
    ]
    if not originais:
        return

    with st.expander("Estornar lançamento"):
        mapa = {
            f"#{l.id} — {l.tipo.value} {formatar_moeda(l.valor)} | {l.descricao}": l.id
            for l in originais
        }
        with st.form("form_estornar_lancamento"):
            lanc_rotulo = st.selectbox("Lançamento", list(mapa.keys()))
            motivo = st.text_input(
                "Motivo do estorno",
                placeholder="Ex.: Lançamento em duplicidade / Divergência de valor",
            )
            if st.form_submit_button("Registrar estorno compensatório"):
                executar_acao(
                    lambda: service.estornar_lancamento(
                        usuario,
                        lancamento_id=mapa[lanc_rotulo],
                        motivo=motivo,
                    ),
                    "Estorno compensatório registrado no fluxo de caixa.",
                )


def _aba_novo_lancamento(service: FinanceiroService, usuario: Usuario) -> None:
    tipos = [t.value for t in TipoContaFinanceira]
    categorias = [c.value for c in CategoriaFinanceira]
    with st.form("form_nova_conta_manual"):
        tipo_str = st.selectbox("Tipo de conta", tipos)
        categoria_str = st.selectbox("Categoria", categorias, index=3)
        descricao = st.text_input(
            "Descrição",
            placeholder="Ex.: Energia elétrica / Aluguel / Receita diversa",
        )
        valor = st.number_input("Valor (R$)", min_value=0.01, step=10.0, value=100.0)
        vencimento = st.date_input(
            "Data de vencimento",
            value=date.today() + timedelta(days=7),
        )
        if st.form_submit_button("Registrar conta financeira", type="primary"):
            executar_acao(
                lambda: service.criar_conta_manual(
                    usuario,
                    tipo=TipoContaFinanceira(tipo_str),
                    descricao=descricao,
                    categoria=CategoriaFinanceira(categoria_str),
                    valor=Decimal(str(valor)),
                    data_vencimento=vencimento,
                ),
                "Conta financeira registrada com sucesso.",
            )


def renderizar_financeiro(service: FinanceiroService, usuario: Usuario) -> None:
    cabecalho_pagina(
        "Financeiro",
        "Contas a pagar e receber integradas, quitação e razão imutável do fluxo de caixa.",
    )
    resumo = service.obter_resumo(usuario)
    col1, col2, col3, col4, col5 = st.columns(5)
    col1.metric("Saldo em caixa", formatar_moeda(resumo.saldo_caixa))
    col2.metric("Entradas líquidas", formatar_moeda(resumo.entradas_liquidas))
    col3.metric("Saídas líquidas", formatar_moeda(resumo.saidas_liquidas))
    col4.metric("A receber (aberto)", formatar_moeda(resumo.total_a_receber_aberto))
    col5.metric("A pagar (aberto)", formatar_moeda(resumo.total_a_pagar_aberto))

    abas = st.tabs(
        [
            "Contas a Pagar e Receber",
            "Fluxo de Caixa (Razão)",
            "Novo Lançamento Manual",
        ]
    )
    with abas[0]:
        _aba_contas(service, usuario)
    with abas[1]:
        _aba_fluxo_caixa(service, usuario)
    with abas[2]:
        _aba_novo_lancamento(service, usuario)
