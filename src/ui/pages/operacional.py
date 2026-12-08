from datetime import date, datetime, time
from typing import Any

import streamlit as st

from src.core.enums import StatusAtendimento, TipoProduto
from src.domain.models import InsumoAtendimentoEntrada, Usuario
from src.services.atendimento_service import AtendimentoService
from src.services.cadastro_service import CadastroService
from src.ui.components import (
    cabecalho_pagina,
    executar_acao,
    exibir_tabela,
    formatar_data_hora,
    formatar_moeda,
)

CHAVE_INSUMOS_ATENDIMENTO = "insumos_atendimento_atual"
CHAVE_ATENDIMENTO_SELECIONADO = "atendimento_selecionado_id"


def _aba_agenda(
    atendimento_service: AtendimentoService,
    cadastro_service: CadastroService,
    usuario: Usuario,
) -> None:
    profissionais = cadastro_service.listar_profissionais(usuario, apenas_ativos=False)
    opcoes_status: dict[str, StatusAtendimento | None] = {"Todos os status": None}
    for status in StatusAtendimento:
        opcoes_status[status.value] = status

    opcoes_prof: dict[str, int | None] = {"Todos os profissionais": None}
    for prof in profissionais:
        opcoes_prof[f"{prof.nome} ({prof.registro_conselho})"] = prof.id

    col1, col2 = st.columns(2)
    status_rotulo = col1.selectbox(
        "Filtrar por status", list(opcoes_status.keys()), key="op_filtro_status"
    )
    prof_rotulo = col2.selectbox(
        "Filtrar por profissional", list(opcoes_prof.keys()), key="op_filtro_prof"
    )

    atendimentos = atendimento_service.listar_atendimentos(
        usuario,
        status=opcoes_status[status_rotulo],
        profissional_id=opcoes_prof[prof_rotulo],
    )
    exibir_tabela(
        [
            {
                "ID": a.id,
                "Início": formatar_data_hora(a.data_hora_inicio),
                "Fim": formatar_data_hora(a.data_hora_fim),
                "Paciente": a.paciente_nome,
                "Profissional": a.profissional_nome,
                "Serviço": a.servico_nome,
                "Convênio": a.convenio_nome,
                "Valor": formatar_moeda(a.valor_cobrado),
                "Status": a.status.value,
                "Concluído em": formatar_data_hora(a.concluido_em),
            }
            for a in atendimentos
        ],
        mensagem_vazia="Nenhum atendimento encontrado.",
    )

    if not atendimentos:
        return

    st.divider()
    st.subheader("Detalhes e execução do atendimento")
    mapa = {
        f"#{a.id} - {formatar_data_hora(a.data_hora_inicio)} | {a.paciente_nome} | {a.servico_nome} ({a.status.value})": a.id
        for a in atendimentos
    }
    atendimento_id = mapa[
        st.selectbox("Selecione o atendimento", list(mapa.keys()), key="op_det_sel")
    ]
    if st.session_state.get(CHAVE_ATENDIMENTO_SELECIONADO) != atendimento_id:
        st.session_state[CHAVE_ATENDIMENTO_SELECIONADO] = atendimento_id
        st.session_state[CHAVE_INSUMOS_ATENDIMENTO] = []

    detalhe = atendimento_service.buscar_atendimento(usuario, atendimento_id)
    col_d1, col_d2, col_d3 = st.columns(3)
    col_d1.write(f"**Paciente:** {detalhe.paciente_nome}")
    col_d1.write(f"**Convênio:** {detalhe.convenio_nome}")
    col_d2.write(f"**Profissional:** {detalhe.profissional_nome}")
    col_d2.write(f"**Serviço:** {detalhe.servico_nome}")
    col_d3.write(f"**Valor:** {formatar_moeda(detalhe.valor_cobrado)}")
    col_d3.write(f"**Status:** {detalhe.status.value}")
    if detalhe.observacoes:
        st.caption(f"Observações: {detalhe.observacoes}")

    if detalhe.insumos:
        st.write("**Insumos consumidos:**")
        exibir_tabela(
            [
                {"Produto": ins.produto_nome, "Quantidade": ins.quantidade}
                for ins in detalhe.insumos
            ]
        )

    if detalhe.status != StatusAtendimento.AGENDADO:
        return

    if CHAVE_INSUMOS_ATENDIMENTO not in st.session_state:
        st.session_state[CHAVE_INSUMOS_ATENDIMENTO] = []

    produtos_insumo = cadastro_service.listar_produtos(
        usuario, tipo=TipoProduto.INSUMO, apenas_ativos=True
    )
    if not produtos_insumo:
        produtos_insumo = cadastro_service.listar_produtos(usuario, apenas_ativos=True)

    st.markdown("**Consumo de insumos na conclusão (opcional)**")
    if produtos_insumo:
        mapa_insumos = {
            f"{p.sku} - {p.nome} (saldo: {p.estoque_atual} {p.unidade})": p
            for p in produtos_insumo
        }
        col_i1, col_i2 = st.columns([3, 1])
        insumo_sel = mapa_insumos[
            col_i1.selectbox(
                "Insumo", list(mapa_insumos.keys()), key=f"op_ins_prod_{detalhe.id}"
            )
        ]
        qtd_insumo = col_i2.number_input(
            "Qtd",
            min_value=1,
            step=1,
            value=1,
            key=f"op_ins_qtd_{detalhe.id}",
        )
        if st.button("Adicionar insumo", key=f"op_add_ins_{detalhe.id}"):
            st.session_state[CHAVE_INSUMOS_ATENDIMENTO].append(
                {
                    "produto_id": insumo_sel.id,
                    "produto_nome": insumo_sel.nome,
                    "quantidade": int(qtd_insumo),
                }
            )
            st.rerun()

    insumos_atuais: list[dict[str, Any]] = st.session_state[CHAVE_INSUMOS_ATENDIMENTO]
    if insumos_atuais:
        exibir_tabela(
            [
                {"Insumo": i["produto_nome"], "Quantidade": i["quantidade"]}
                for i in insumos_atuais
            ]
        )
        if st.button("Limpar insumos", key=f"op_limpar_ins_{detalhe.id}"):
            st.session_state[CHAVE_INSUMOS_ATENDIMENTO] = []
            st.rerun()

    observacoes_conclusao = st.text_area(
        "Observações clínicas",
        value=detalhe.observacoes,
        key=f"op_obs_conc_{detalhe.id}",
    )

    col_a1, col_a2 = st.columns(2)
    if col_a1.button(
        "Concluir atendimento (baixa insumos + gera conta a receber)",
        type="primary",
        key=f"btn_conc_atend_{detalhe.id}",
    ):
        entradas_insumos = [
            InsumoAtendimentoEntrada(
                produto_id=i["produto_id"],
                quantidade=i["quantidade"],
            )
            for i in st.session_state[CHAVE_INSUMOS_ATENDIMENTO]
        ]
        concluido = executar_acao(
            lambda: atendimento_service.concluir_atendimento(
                usuario,
                atendimento_id=detalhe.id,
                insumos=entradas_insumos,
                observacoes=observacoes_conclusao,
            ),
            f"Atendimento #{detalhe.id} concluído! Estoque e financeiro atualizados.",
            recarregar=False,
        )
        if concluido:
            st.session_state[CHAVE_INSUMOS_ATENDIMENTO] = []
            st.rerun()

    if col_a2.button(
        "Cancelar agendamento",
        key=f"btn_canc_atend_{detalhe.id}",
    ):
        cancelado = executar_acao(
            lambda: atendimento_service.cancelar_atendimento(usuario, detalhe.id),
            f"Atendimento #{detalhe.id} cancelado.",
            recarregar=False,
        )
        if cancelado:
            st.session_state[CHAVE_INSUMOS_ATENDIMENTO] = []
            st.rerun()


def _aba_novo_agendamento(
    atendimento_service: AtendimentoService,
    cadastro_service: CadastroService,
    usuario: Usuario,
) -> None:
    pacientes = cadastro_service.listar_pacientes(usuario, apenas_ativos=True)
    profissionais = cadastro_service.listar_profissionais(usuario, apenas_ativos=True)
    servicos = cadastro_service.listar_servicos(usuario, apenas_ativos=True)

    if not pacientes or not profissionais or not servicos:
        st.warning(
            "Cadastre ao menos um paciente, um profissional e um serviço ativos antes de agendar."
        )
        return

    mapa_pac = {f"{p.nome} ({p.cpf}) - {p.convenio_nome}": p.id for p in pacientes}
    mapa_prof = {
        f"{p.nome} - {p.especialidade} ({p.registro_conselho})": p.id
        for p in profissionais
    }
    mapa_serv = {
        f"{s.nome} - {formatar_moeda(s.valor_padrao)} ({s.duracao_minutos} min)": s.id
        for s in servicos
    }

    with st.form("form_novo_agendamento"):
        pac_rotulo = st.selectbox("Paciente", list(mapa_pac.keys()))
        prof_rotulo = st.selectbox("Profissional", list(mapa_prof.keys()))
        serv_rotulo = st.selectbox("Serviço / Procedimento", list(mapa_serv.keys()))
        col1, col2 = st.columns(2)
        data_ag = col1.date_input("Data", value=date.today())
        hora_ag = col2.time_input("Horário de início", value=time(9, 0), step=900)
        observacoes = st.text_area("Observações iniciais")
        if st.form_submit_button("Agendar atendimento", type="primary"):
            inicio = datetime.combine(data_ag, hora_ag).astimezone()
            executar_acao(
                lambda: atendimento_service.agendar_atendimento(
                    usuario,
                    paciente_id=mapa_pac[pac_rotulo],
                    profissional_id=mapa_prof[prof_rotulo],
                    servico_id=mapa_serv[serv_rotulo],
                    data_hora_inicio=inicio,
                    observacoes=observacoes,
                ),
                "Atendimento agendado com sucesso.",
            )


def renderizar_operacional(
    atendimento_service: AtendimentoService,
    cadastro_service: CadastroService,
    usuario: Usuario,
) -> None:
    cabecalho_pagina(
        "Operacional - Atendimentos",
        "Agendamento, execução clínica de consultas/exames/procedimentos e consumo de insumos.",
    )
    abas = st.tabs(["Agenda e Atendimentos", "Novo Agendamento"])
    with abas[0]:
        _aba_agenda(atendimento_service, cadastro_service, usuario)
    with abas[1]:
        _aba_novo_agendamento(atendimento_service, cadastro_service, usuario)
