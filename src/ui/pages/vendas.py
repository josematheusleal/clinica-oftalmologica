from decimal import Decimal
from typing import Any

import streamlit as st

from src.core.constants import FORMAS_PAGAMENTO_VENDA
from src.core.enums import FormaPagamento, StatusVenda
from src.domain.models import ItemVendaEntrada, Usuario
from src.services.cadastro_service import CadastroService
from src.services.venda_service import VendaService
from src.ui.components import (
    cabecalho_pagina,
    executar_acao,
    exibir_tabela,
    formatar_data_hora,
    formatar_moeda,
)

CHAVE_ITENS_VENDA = "itens_nova_venda"


def _aba_vendas(
    venda_service: VendaService,
    usuario: Usuario,
    pode_operar: bool,
) -> None:
    opcoes_status: dict[str, StatusVenda | None] = {"Todos os status": None}
    for status in StatusVenda:
        opcoes_status[status.value] = status
    filtro_rotulo = st.selectbox(
        "Filtrar por status", list(opcoes_status.keys()), key="vend_filtro_status"
    )
    vendas = venda_service.listar_vendas(
        usuario, status=opcoes_status[filtro_rotulo]
    )
    exibir_tabela(
        [
            {
                "ID": v.id,
                "Data": formatar_data_hora(v.criado_em),
                "Paciente": v.paciente_nome,
                "Status": v.status.value,
                "Pagamento": v.forma_pagamento.value,
                "Subtotal": formatar_moeda(v.subtotal),
                "Desconto": formatar_moeda(v.desconto),
                "Total": formatar_moeda(v.valor_total),
                "Confirmada em": formatar_data_hora(v.confirmada_em),
                "Usuário": v.usuario_nome,
            }
            for v in vendas
        ],
        mensagem_vazia="Nenhuma venda ou orçamento registrado.",
    )

    if not vendas:
        return

    st.divider()
    st.subheader("Detalhes, comprovante e ações")
    mapa = {
        f"#{v.id} — {v.paciente_nome} ({v.status.value}) — {formatar_moeda(v.valor_total)}": v.id
        for v in vendas
    }
    venda_id = mapa[
        st.selectbox("Selecione a venda", list(mapa.keys()), key="vend_det_sel")
    ]
    detalhe = venda_service.buscar_venda(usuario, venda_id)
    exibir_tabela(
        [
            {
                "Tipo": "Produto" if item.produto_id is not None else "Serviço",
                "Descrição": item.descricao,
                "Quantidade": item.quantidade,
                "Preço unitário": formatar_moeda(item.preco_unitario),
                "Subtotal": formatar_moeda(item.subtotal),
            }
            for item in detalhe.itens
        ]
    )

    comprovante = venda_service.gerar_comprovante_texto(detalhe)
    with st.expander("Comprovante da venda"):
        st.code(comprovante, language="text")
        st.download_button(
            "Baixar comprovante (.txt)",
            data=comprovante,
            file_name=f"comprovante_venda_{detalhe.id}.txt",
            mime="text/plain",
            key=f"dl_comp_vend_{detalhe.id}",
        )

    if not pode_operar:
        return

    if detalhe.status == StatusVenda.ORCAMENTO:
        col1, col2 = st.columns(2)
        if col1.button(
            "Confirmar venda (baixa estoque + gera conta a receber)",
            type="primary",
            key=f"btn_conf_vend_{detalhe.id}",
        ):
            executar_acao(
                lambda: venda_service.confirmar_venda(usuario, detalhe.id),
                f"Venda #{detalhe.id} confirmada! Estoque baixado e conta a receber gerada.",
            )
        if col2.button(
            "Cancelar orçamento",
            key=f"btn_canc_orc_{detalhe.id}",
        ):
            executar_acao(
                lambda: venda_service.cancelar_ou_estornar_venda(usuario, detalhe.id),
                f"Orçamento #{detalhe.id} cancelado.",
            )
    elif detalhe.status == StatusVenda.CONFIRMADA:
        with st.form(f"form_estorno_venda_{detalhe.id}"):
            motivo = st.text_input(
                "Motivo do estorno",
                placeholder="Ex.: Desistência do paciente / Erro de lançamento",
            )
            if st.form_submit_button("Estornar venda"):
                executar_acao(
                    lambda: venda_service.cancelar_ou_estornar_venda(
                        usuario, detalhe.id, motivo=motivo
                    ),
                    f"Venda #{detalhe.id} estornada! Estoque e financeiro ajustados.",
                )


def _aba_nova_venda(
    venda_service: VendaService,
    cadastro_service: CadastroService,
    usuario: Usuario,
) -> None:
    pacientes = cadastro_service.listar_pacientes(usuario, apenas_ativos=True)
    produtos = cadastro_service.listar_produtos(usuario, apenas_ativos=True)
    servicos = cadastro_service.listar_servicos(usuario, apenas_ativos=True)

    if not pacientes:
        st.warning("Cadastre ao menos um paciente ativo antes de registrar uma venda.")
        return
    if not produtos and not servicos:
        st.warning("Cadastre ao menos um produto ou serviço ativo antes de vender.")
        return

    if CHAVE_ITENS_VENDA not in st.session_state:
        st.session_state[CHAVE_ITENS_VENDA] = []

    st.subheader("1. Adicionar itens")
    tipos_disponiveis: list[str] = []
    if produtos:
        tipos_disponiveis.append("Produto")
    if servicos:
        tipos_disponiveis.append("Serviço")

    tipo_escolhido = st.radio(
        "Tipo de item", tipos_disponiveis, horizontal=True, key="vend_tipo_item"
    )
    col1, col2, col3 = st.columns([3, 1, 1])

    produto_id: int | None = None
    servico_id: int | None = None
    descricao_item = ""
    preco_padrao = 0.0

    if tipo_escolhido == "Produto":
        mapa_produtos = {
            f"{p.sku} — {p.nome} (saldo: {p.estoque_atual} {p.unidade} | {formatar_moeda(p.preco_venda)})": p
            for p in produtos
        }
        prod_sel = mapa_produtos[
            col1.selectbox("Produto", list(mapa_produtos.keys()), key="vend_sel_prod")
        ]
        produto_id = prod_sel.id
        descricao_item = prod_sel.nome
        preco_padrao = float(prod_sel.preco_venda)
        chave_preco = f"vend_preco_p_{prod_sel.id}"
    else:
        mapa_servicos = {
            f"{s.nome} ({formatar_moeda(s.valor_padrao)})": s for s in servicos
        }
        serv_sel = mapa_servicos[
            col1.selectbox("Serviço", list(mapa_servicos.keys()), key="vend_sel_serv")
        ]
        servico_id = serv_sel.id
        descricao_item = serv_sel.nome
        preco_padrao = float(serv_sel.valor_padrao)
        chave_preco = f"vend_preco_s_{serv_sel.id}"

    qtd = col2.number_input("Qtd", min_value=1, step=1, value=1, key="vend_add_qtd")
    preco = col3.number_input(
        "Preço unit. (R$)",
        min_value=0.0,
        step=1.0,
        value=preco_padrao,
        key=chave_preco,
    )

    if st.button("Adicionar item à venda"):
        st.session_state[CHAVE_ITENS_VENDA].append(
            {
                "produto_id": produto_id,
                "servico_id": servico_id,
                "tipo": tipo_escolhido,
                "descricao": descricao_item,
                "quantidade": int(qtd),
                "preco_unitario": Decimal(str(preco)),
            }
        )
        st.rerun()

    itens_atuais: list[dict[str, Any]] = st.session_state[CHAVE_ITENS_VENDA]
    subtotal_previsto = Decimal("0.00")
    if itens_atuais:
        subtotal_previsto = sum(
            (i["preco_unitario"] * i["quantidade"] for i in itens_atuais),
            Decimal("0.00"),
        )
        exibir_tabela(
            [
                {
                    "Tipo": i["tipo"],
                    "Descrição": i["descricao"],
                    "Quantidade": i["quantidade"],
                    "Preço unitário": formatar_moeda(i["preco_unitario"]),
                    "Subtotal": formatar_moeda(i["preco_unitario"] * i["quantidade"]),
                }
                for i in itens_atuais
            ]
        )
        st.metric("Subtotal da venda", formatar_moeda(subtotal_previsto))
        if st.button("Limpar itens", key="vend_limpar_itens"):
            st.session_state[CHAVE_ITENS_VENDA] = []
            st.rerun()

    st.divider()
    st.subheader("2. Finalizar orçamento / venda")
    mapa_pacientes = {
        f"{p.nome} ({p.cpf}) — {p.convenio_nome}": p.id for p in pacientes
    }
    opcoes_pagamento = [fp.value for fp in FORMAS_PAGAMENTO_VENDA]
    with st.form("form_finalizar_venda"):
        pac_rotulo = st.selectbox("Paciente", list(mapa_pacientes.keys()))
        forma_str = st.selectbox("Forma de pagamento", opcoes_pagamento)
        desconto = st.number_input("Desconto (R$)", min_value=0.0, step=5.0, value=0.0)
        confirmar_agora = st.checkbox(
            "Confirmar venda imediatamente (baixa estoque e gera conta a receber)",
            value=True,
        )
        if st.form_submit_button("Registrar venda", type="primary"):
            entradas = [
                ItemVendaEntrada(
                    produto_id=i["produto_id"],
                    servico_id=i["servico_id"],
                    quantidade=i["quantidade"],
                    preco_unitario=i["preco_unitario"],
                )
                for i in st.session_state[CHAVE_ITENS_VENDA]
            ]
            criada = executar_acao(
                lambda: venda_service.criar_venda(
                    usuario,
                    paciente_id=mapa_pacientes[pac_rotulo],
                    forma_pagamento=FormaPagamento(forma_str),
                    itens=entradas,
                    desconto=Decimal(str(desconto)),
                    confirmar_imediatamente=confirmar_agora,
                ),
                (
                    "Venda confirmada com sucesso!"
                    if confirmar_agora
                    else "Orçamento registrado com sucesso!"
                ),
                recarregar=False,
            )
            if criada:
                st.session_state[CHAVE_ITENS_VENDA] = []
                st.rerun()


def renderizar_vendas(
    venda_service: VendaService,
    cadastro_service: CadastroService,
    usuario: Usuario,
) -> None:
    cabecalho_pagina(
        "Vendas",
        "Orçamentos, vendas de produtos ópticos e serviços, comprovantes e estornos.",
    )
    pode_operar = venda_service.pode_operar(usuario)
    if not pode_operar:
        st.info("Modo somente leitura para o seu perfil.")
        _aba_vendas(venda_service, usuario, pode_operar=False)
        return

    abas = st.tabs(["Vendas e Orçamentos", "Nova Venda / Orçamento"])
    with abas[0]:
        _aba_vendas(venda_service, usuario, pode_operar=True)
    with abas[1]:
        _aba_nova_venda(venda_service, cadastro_service, usuario)
