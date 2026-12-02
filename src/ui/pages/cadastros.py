from datetime import date
from decimal import Decimal

import streamlit as st

from src.core.constants import UNIDADES_PRODUTO
from src.core.enums import TipoCategoria, TipoProduto
from src.domain.models import Usuario
from src.services.cadastro_service import CadastroService
from src.ui.components import (
    cabecalho_pagina,
    executar_acao,
    exibir_tabela,
    filtro_ativos,
    formatar_data,
    formatar_moeda,
    formatar_status_ativo,
)


def _aba_pacientes(service: CadastroService, usuario: Usuario, pode_editar: bool) -> None:
    apenas_ativos = filtro_ativos("cad_pac_ativos")
    pacientes = service.listar_pacientes(usuario, apenas_ativos=apenas_ativos)
    exibir_tabela(
        [
            {
                "ID": p.id,
                "Nome": p.nome,
                "CPF": p.cpf,
                "Convênio": p.convenio_nome,
                "Telefone": p.telefone,
                "E-mail": p.email,
                "Nascimento": formatar_data(p.data_nascimento),
                "Status": formatar_status_ativo(p.ativo),
            }
            for p in pacientes
        ]
    )
    if not pode_editar:
        return

    convenios = service.listar_convenios(usuario, apenas_ativos=True)
    if not convenios:
        st.warning("Cadastre ao menos um convênio ativo antes de cadastrar pacientes.")
        return

    opcoes_conv = {f"{c.nome} ({c.desconto_percentual}%)": c.id for c in convenios}
    with st.expander("Novo paciente"):
        with st.form("form_novo_paciente"):
            nome = st.text_input("Nome completo")
            cpf = st.text_input("CPF")
            telefone = st.text_input("Telefone")
            email = st.text_input("E-mail")
            usar_nascimento = st.checkbox("Informar data de nascimento", value=False)
            data_nasc = st.date_input(
                "Data de nascimento",
                value=date(1990, 1, 1),
                min_value=date(1900, 1, 1),
                max_value=date.today(),
            )
            conv_rotulo = st.selectbox("Convênio", list(opcoes_conv.keys()))
            if st.form_submit_button("Cadastrar paciente", type="primary"):
                executar_acao(
                    lambda: service.criar_paciente(
                        usuario,
                        nome=nome,
                        cpf=cpf,
                        convenio_id=opcoes_conv[conv_rotulo],
                        telefone=telefone,
                        email=email,
                        data_nascimento=data_nasc if usar_nascimento else None,
                    ),
                    "Paciente cadastrado com sucesso.",
                )

    todos = service.listar_pacientes(usuario, apenas_ativos=False)
    if not todos:
        return
    with st.expander("Editar ou inativar paciente"):
        mapa = {f"#{p.id} — {p.nome} ({p.cpf})": p for p in todos}
        selecionado = mapa[st.selectbox("Paciente", list(mapa.keys()), key="ed_pac_sel")]
        rotulos_conv = list(opcoes_conv.keys())
        ids_conv = list(opcoes_conv.values())
        indice_conv = (
            ids_conv.index(selecionado.convenio_id)
            if selecionado.convenio_id in ids_conv
            else 0
        )
        with st.form("form_editar_paciente"):
            nome_ed = st.text_input("Nome completo", value=selecionado.nome)
            cpf_ed = st.text_input("CPF", value=selecionado.cpf)
            tel_ed = st.text_input("Telefone", value=selecionado.telefone)
            email_ed = st.text_input("E-mail", value=selecionado.email)
            conv_ed = st.selectbox("Convênio", rotulos_conv, index=indice_conv)
            if st.form_submit_button("Salvar alterações"):
                executar_acao(
                    lambda: service.atualizar_paciente(
                        usuario,
                        paciente_id=selecionado.id,
                        nome=nome_ed,
                        cpf=cpf_ed,
                        convenio_id=opcoes_conv[conv_ed],
                        telefone=tel_ed,
                        email=email_ed,
                        data_nascimento=selecionado.data_nascimento,
                    ),
                    "Paciente atualizado com sucesso.",
                )
        rotulo_status = "Inativar paciente" if selecionado.ativo else "Reativar paciente"
        if st.button(rotulo_status, key="btn_status_pac"):
            executar_acao(
                lambda: service.alterar_status_paciente(
                    usuario, selecionado.id, not selecionado.ativo
                ),
                "Status do paciente atualizado.",
            )


def _aba_profissionais(
    service: CadastroService,
    usuario: Usuario,
    pode_editar: bool,
) -> None:
    apenas_ativos = filtro_ativos("cad_prof_ativos")
    profissionais = service.listar_profissionais(usuario, apenas_ativos=apenas_ativos)
    exibir_tabela(
        [
            {
                "ID": p.id,
                "Nome": p.nome,
                "CRM / Registro": p.registro_conselho,
                "Especialidade": p.especialidade,
                "Status": formatar_status_ativo(p.ativo),
            }
            for p in profissionais
        ]
    )
    if not pode_editar:
        return

    with st.expander("Novo profissional"):
        with st.form("form_novo_profissional"):
            nome = st.text_input("Nome")
            registro = st.text_input("CRM / Registro")
            especialidade = st.text_input("Especialidade", value="Oftalmologia Geral")
            if st.form_submit_button("Cadastrar profissional", type="primary"):
                executar_acao(
                    lambda: service.criar_profissional(
                        usuario, nome, registro, especialidade
                    ),
                    "Profissional cadastrado com sucesso.",
                )

    todos = service.listar_profissionais(usuario, apenas_ativos=False)
    if not todos:
        return
    with st.expander("Editar ou inativar profissional"):
        mapa = {f"#{p.id} — {p.nome} ({p.registro_conselho})": p for p in todos}
        selecionado = mapa[st.selectbox("Profissional", list(mapa.keys()), key="ed_prof_sel")]
        with st.form("form_editar_profissional"):
            nome_ed = st.text_input("Nome", value=selecionado.nome)
            reg_ed = st.text_input("CRM / Registro", value=selecionado.registro_conselho)
            esp_ed = st.text_input("Especialidade", value=selecionado.especialidade)
            if st.form_submit_button("Salvar alterações"):
                executar_acao(
                    lambda: service.atualizar_profissional(
                        usuario, selecionado.id, nome_ed, reg_ed, esp_ed
                    ),
                    "Profissional atualizado com sucesso.",
                )
        rotulo = "Inativar profissional" if selecionado.ativo else "Reativar profissional"
        if st.button(rotulo, key="btn_status_prof"):
            executar_acao(
                lambda: service.alterar_status_profissional(
                    usuario, selecionado.id, not selecionado.ativo
                ),
                "Status do profissional atualizado.",
            )


def _aba_fornecedores(
    service: CadastroService,
    usuario: Usuario,
    pode_editar: bool,
) -> None:
    apenas_ativos = filtro_ativos("cad_forn_ativos")
    fornecedores = service.listar_fornecedores(usuario, apenas_ativos=apenas_ativos)
    exibir_tabela(
        [
            {
                "ID": f.id,
                "Razão Social": f.razao_social,
                "CNPJ": f.cnpj,
                "Telefone": f.telefone,
                "E-mail": f.email,
                "Status": formatar_status_ativo(f.ativo),
            }
            for f in fornecedores
        ]
    )
    if not pode_editar:
        return

    with st.expander("Novo fornecedor"):
        with st.form("form_novo_fornecedor"):
            razao = st.text_input("Razão social")
            cnpj = st.text_input("CNPJ")
            telefone = st.text_input("Telefone")
            email = st.text_input("E-mail")
            if st.form_submit_button("Cadastrar fornecedor", type="primary"):
                executar_acao(
                    lambda: service.criar_fornecedor(
                        usuario, razao, cnpj, telefone, email
                    ),
                    "Fornecedor cadastrado com sucesso.",
                )

    todos = service.listar_fornecedores(usuario, apenas_ativos=False)
    if not todos:
        return
    with st.expander("Editar ou inativar fornecedor"):
        mapa = {f"#{f.id} — {f.razao_social} ({f.cnpj})": f for f in todos}
        selecionado = mapa[st.selectbox("Fornecedor", list(mapa.keys()), key="ed_forn_sel")]
        with st.form("form_editar_fornecedor"):
            razao_ed = st.text_input("Razão social", value=selecionado.razao_social)
            cnpj_ed = st.text_input("CNPJ", value=selecionado.cnpj)
            tel_ed = st.text_input("Telefone", value=selecionado.telefone)
            email_ed = st.text_input("E-mail", value=selecionado.email)
            if st.form_submit_button("Salvar alterações"):
                executar_acao(
                    lambda: service.atualizar_fornecedor(
                        usuario, selecionado.id, razao_ed, cnpj_ed, tel_ed, email_ed
                    ),
                    "Fornecedor atualizado com sucesso.",
                )
        rotulo = "Inativar fornecedor" if selecionado.ativo else "Reativar fornecedor"
        if st.button(rotulo, key="btn_status_forn"):
            executar_acao(
                lambda: service.alterar_status_fornecedor(
                    usuario, selecionado.id, not selecionado.ativo
                ),
                "Status do fornecedor atualizado.",
            )


def _aba_produtos(service: CadastroService, usuario: Usuario, pode_editar: bool) -> None:
    apenas_ativos = filtro_ativos("cad_prod_ativos")
    produtos = service.listar_produtos(usuario, apenas_ativos=apenas_ativos)
    exibir_tabela(
        [
            {
                "ID": p.id,
                "SKU": p.sku,
                "Nome": p.nome,
                "Tipo": p.tipo.value,
                "Categoria": p.categoria_nome,
                "Un.": p.unidade,
                "Custo": formatar_moeda(p.preco_custo),
                "Venda": formatar_moeda(p.preco_venda),
                "Estoque": p.estoque_atual,
                "Mínimo": p.estoque_minimo,
                "Localização": p.localizacao,
                "Status": formatar_status_ativo(p.ativo),
            }
            for p in produtos
        ]
    )
    if not pode_editar:
        return

    categorias = service.listar_categorias(
        usuario, tipo=TipoCategoria.PRODUTO, apenas_ativos=True
    )
    if not categorias:
        st.warning("Cadastre ao menos uma categoria de produto ativa.")
        return

    opcoes_cat = {c.nome: c.id for c in categorias}
    tipos_produto = [t.value for t in TipoProduto]
    with st.expander("Novo produto ou insumo"):
        with st.form("form_novo_produto"):
            sku = st.text_input("SKU")
            nome = st.text_input("Nome")
            tipo_str = st.selectbox("Tipo", tipos_produto)
            cat_nome = st.selectbox("Categoria", list(opcoes_cat.keys()))
            unidade = st.selectbox("Unidade", list(UNIDADES_PRODUTO))
            custo = st.number_input("Preço de custo (R$)", min_value=0.0, step=1.0)
            venda = st.number_input("Preço de venda (R$)", min_value=0.0, step=1.0)
            minimo = st.number_input("Estoque mínimo", min_value=0, step=1, value=5)
            localizacao = st.text_input("Localização", placeholder="Ex.: Vitrine A1")
            if st.form_submit_button("Cadastrar produto", type="primary"):
                executar_acao(
                    lambda: service.criar_produto(
                        usuario,
                        sku=sku,
                        nome=nome,
                        tipo=TipoProduto(tipo_str),
                        categoria_id=opcoes_cat[cat_nome],
                        unidade=unidade,
                        preco_custo=Decimal(str(custo)),
                        preco_venda=Decimal(str(venda)),
                        estoque_minimo=int(minimo),
                        localizacao=localizacao,
                    ),
                    "Produto cadastrado com sucesso.",
                )

    todos = service.listar_produtos(usuario, apenas_ativos=False)
    if not todos:
        return
    with st.expander("Editar ou inativar produto"):
        mapa = {f"#{p.id} — {p.sku} | {p.nome}": p for p in todos}
        selecionado = mapa[st.selectbox("Produto", list(mapa.keys()), key="ed_prod_sel")]
        nomes_cat = list(opcoes_cat.keys())
        ids_cat = list(opcoes_cat.values())
        idx_cat = (
            ids_cat.index(selecionado.categoria_id)
            if selecionado.categoria_id in ids_cat
            else 0
        )
        idx_un = (
            UNIDADES_PRODUTO.index(selecionado.unidade)
            if selecionado.unidade in UNIDADES_PRODUTO
            else 0
        )
        with st.form("form_editar_produto"):
            sku_ed = st.text_input("SKU", value=selecionado.sku)
            nome_ed = st.text_input("Nome", value=selecionado.nome)
            tipo_ed = st.selectbox(
                "Tipo", tipos_produto, index=tipos_produto.index(selecionado.tipo.value)
            )
            cat_ed = st.selectbox("Categoria", nomes_cat, index=idx_cat)
            un_ed = st.selectbox("Unidade", list(UNIDADES_PRODUTO), index=idx_un)
            custo_ed = st.number_input(
                "Preço de custo (R$)",
                min_value=0.0,
                step=1.0,
                value=float(selecionado.preco_custo),
            )
            venda_ed = st.number_input(
                "Preço de venda (R$)",
                min_value=0.0,
                step=1.0,
                value=float(selecionado.preco_venda),
            )
            min_ed = st.number_input(
                "Estoque mínimo",
                min_value=0,
                step=1,
                value=selecionado.estoque_minimo,
            )
            loc_ed = st.text_input("Localização", value=selecionado.localizacao)
            if st.form_submit_button("Salvar alterações"):
                executar_acao(
                    lambda: service.atualizar_produto(
                        usuario,
                        produto_id=selecionado.id,
                        sku=sku_ed,
                        nome=nome_ed,
                        tipo=TipoProduto(tipo_ed),
                        categoria_id=opcoes_cat[cat_ed],
                        unidade=un_ed,
                        preco_custo=Decimal(str(custo_ed)),
                        preco_venda=Decimal(str(venda_ed)),
                        estoque_minimo=int(min_ed),
                        localizacao=loc_ed,
                    ),
                    "Produto atualizado com sucesso.",
                )
        rotulo = "Inativar produto" if selecionado.ativo else "Reativar produto"
        if st.button(rotulo, key="btn_status_prod"):
            executar_acao(
                lambda: service.alterar_status_produto(
                    usuario, selecionado.id, not selecionado.ativo
                ),
                "Status do produto atualizado.",
            )


def _aba_servicos(service: CadastroService, usuario: Usuario, pode_editar: bool) -> None:
    apenas_ativos = filtro_ativos("cad_serv_ativos")
    servicos = service.listar_servicos(usuario, apenas_ativos=apenas_ativos)
    exibir_tabela(
        [
            {
                "ID": s.id,
                "Nome": s.nome,
                "Categoria": s.categoria_nome,
                "Valor padrão": formatar_moeda(s.valor_padrao),
                "Duração (min)": s.duracao_minutos,
                "Status": formatar_status_ativo(s.ativo),
            }
            for s in servicos
        ]
    )
    if not pode_editar:
        return

    categorias = service.listar_categorias(
        usuario, tipo=TipoCategoria.SERVICO, apenas_ativos=True
    )
    if not categorias:
        st.warning("Cadastre ao menos uma categoria de serviço ativa.")
        return

    opcoes_cat = {c.nome: c.id for c in categorias}
    with st.expander("Novo serviço ou procedimento"):
        with st.form("form_novo_servico"):
            nome = st.text_input("Nome do serviço")
            cat_nome = st.selectbox("Categoria", list(opcoes_cat.keys()))
            valor = st.number_input("Valor padrão (R$)", min_value=0.0, step=10.0)
            duracao = st.number_input("Duração (minutos)", min_value=5, step=5, value=30)
            if st.form_submit_button("Cadastrar serviço", type="primary"):
                executar_acao(
                    lambda: service.criar_servico(
                        usuario,
                        nome=nome,
                        categoria_id=opcoes_cat[cat_nome],
                        valor_padrao=Decimal(str(valor)),
                        duracao_minutos=int(duracao),
                    ),
                    "Serviço cadastrado com sucesso.",
                )

    todos = service.listar_servicos(usuario, apenas_ativos=False)
    if not todos:
        return
    with st.expander("Editar ou inativar serviço"):
        mapa = {f"#{s.id} — {s.nome}": s for s in todos}
        selecionado = mapa[st.selectbox("Serviço", list(mapa.keys()), key="ed_serv_sel")]
        nomes_cat = list(opcoes_cat.keys())
        ids_cat = list(opcoes_cat.values())
        idx_cat = (
            ids_cat.index(selecionado.categoria_id)
            if selecionado.categoria_id in ids_cat
            else 0
        )
        with st.form("form_editar_servico"):
            nome_ed = st.text_input("Nome do serviço", value=selecionado.nome)
            cat_ed = st.selectbox("Categoria", nomes_cat, index=idx_cat)
            valor_ed = st.number_input(
                "Valor padrão (R$)",
                min_value=0.0,
                step=10.0,
                value=float(selecionado.valor_padrao),
            )
            dur_ed = st.number_input(
                "Duração (minutos)",
                min_value=5,
                step=5,
                value=selecionado.duracao_minutos,
            )
            if st.form_submit_button("Salvar alterações"):
                executar_acao(
                    lambda: service.atualizar_servico(
                        usuario,
                        servico_id=selecionado.id,
                        nome=nome_ed,
                        categoria_id=opcoes_cat[cat_ed],
                        valor_padrao=Decimal(str(valor_ed)),
                        duracao_minutos=int(dur_ed),
                    ),
                    "Serviço atualizado com sucesso.",
                )
        rotulo = "Inativar serviço" if selecionado.ativo else "Reativar serviço"
        if st.button(rotulo, key="btn_status_serv"):
            executar_acao(
                lambda: service.alterar_status_servico(
                    usuario, selecionado.id, not selecionado.ativo
                ),
                "Status do serviço atualizado.",
            )


def _aba_convenios(service: CadastroService, usuario: Usuario, pode_editar: bool) -> None:
    apenas_ativos = filtro_ativos("cad_conv_ativos")
    convenios = service.listar_convenios(usuario, apenas_ativos=apenas_ativos)
    exibir_tabela(
        [
            {
                "ID": c.id,
                "Nome": c.nome,
                "Desconto (%)": f"{c.desconto_percentual:.2f}%",
                "Status": formatar_status_ativo(c.ativo),
            }
            for c in convenios
        ]
    )
    if not pode_editar:
        return

    with st.expander("Novo convênio"):
        with st.form("form_novo_convenio"):
            nome = st.text_input("Nome do convênio")
            desconto = st.number_input(
                "Desconto percentual (%)", min_value=0.0, max_value=100.0, step=1.0
            )
            if st.form_submit_button("Cadastrar convênio", type="primary"):
                executar_acao(
                    lambda: service.criar_convenio(
                        usuario, nome, Decimal(str(desconto))
                    ),
                    "Convênio cadastrado com sucesso.",
                )

    todos = service.listar_convenios(usuario, apenas_ativos=False)
    if not todos:
        return
    with st.expander("Editar ou inativar convênio"):
        mapa = {f"#{c.id} — {c.nome}": c for c in todos}
        selecionado = mapa[st.selectbox("Convênio", list(mapa.keys()), key="ed_conv_sel")]
        with st.form("form_editar_convenio"):
            nome_ed = st.text_input("Nome", value=selecionado.nome)
            desc_ed = st.number_input(
                "Desconto percentual (%)",
                min_value=0.0,
                max_value=100.0,
                step=1.0,
                value=float(selecionado.desconto_percentual),
            )
            if st.form_submit_button("Salvar alterações"):
                executar_acao(
                    lambda: service.atualizar_convenio(
                        usuario, selecionado.id, nome_ed, Decimal(str(desc_ed))
                    ),
                    "Convênio atualizado com sucesso.",
                )
        rotulo = "Inativar convênio" if selecionado.ativo else "Reativar convênio"
        if st.button(rotulo, key="btn_status_conv"):
            executar_acao(
                lambda: service.alterar_status_convenio(
                    usuario, selecionado.id, not selecionado.ativo
                ),
                "Status do convênio atualizado.",
            )


def _aba_categorias(
    service: CadastroService,
    usuario: Usuario,
    pode_editar: bool,
) -> None:
    apenas_ativos = filtro_ativos("cad_cat_ativos")
    categorias = service.listar_categorias(usuario, apenas_ativos=apenas_ativos)
    exibir_tabela(
        [
            {
                "ID": c.id,
                "Nome": c.nome,
                "Tipo": c.tipo.value,
                "Status": formatar_status_ativo(c.ativo),
            }
            for c in categorias
        ]
    )
    if not pode_editar:
        return

    tipos = [t.value for t in TipoCategoria]
    with st.expander("Nova categoria"):
        with st.form("form_nova_categoria"):
            nome = st.text_input("Nome da categoria")
            tipo_str = st.selectbox("Tipo", tipos)
            if st.form_submit_button("Cadastrar categoria", type="primary"):
                executar_acao(
                    lambda: service.criar_categoria(
                        usuario, nome, TipoCategoria(tipo_str)
                    ),
                    "Categoria cadastrada com sucesso.",
                )

    todos = service.listar_categorias(usuario, apenas_ativos=False)
    if not todos:
        return
    with st.expander("Editar ou inativar categoria"):
        mapa = {f"#{c.id} — {c.nome} ({c.tipo.value})": c for c in todos}
        selecionada = mapa[st.selectbox("Categoria", list(mapa.keys()), key="ed_cat_sel")]
        with st.form("form_editar_categoria"):
            nome_ed = st.text_input("Nome", value=selecionada.nome)
            tipo_ed = st.selectbox(
                "Tipo", tipos, index=tipos.index(selecionada.tipo.value)
            )
            if st.form_submit_button("Salvar alterações"):
                executar_acao(
                    lambda: service.atualizar_categoria(
                        usuario, selecionada.id, nome_ed, TipoCategoria(tipo_ed)
                    ),
                    "Categoria atualizada com sucesso.",
                )
        rotulo = "Inativar categoria" if selecionada.ativo else "Reativar categoria"
        if st.button(rotulo, key="btn_status_cat"):
            executar_acao(
                lambda: service.alterar_status_categoria(
                    usuario, selecionada.id, not selecionada.ativo
                ),
                "Status da categoria atualizado.",
            )


def renderizar_cadastros(service: CadastroService, usuario: Usuario) -> None:
    cabecalho_pagina(
        "Cadastros",
        "Entidades centrais da clínica oftalmológica (exclusão lógica preservando histórico).",
    )
    pode_editar = service.pode_editar(usuario)
    if not pode_editar:
        st.info("Modo somente leitura para o seu perfil.")

    abas = st.tabs(
        [
            "Pacientes",
            "Profissionais",
            "Fornecedores",
            "Produtos",
            "Serviços",
            "Convênios",
            "Categorias",
        ]
    )
    with abas[0]:
        _aba_pacientes(service, usuario, pode_editar)
    with abas[1]:
        _aba_profissionais(service, usuario, pode_editar)
    with abas[2]:
        _aba_fornecedores(service, usuario, pode_editar)
    with abas[3]:
        _aba_produtos(service, usuario, pode_editar)
    with abas[4]:
        _aba_servicos(service, usuario, pode_editar)
    with abas[5]:
        _aba_convenios(service, usuario, pode_editar)
    with abas[6]:
        _aba_categorias(service, usuario, pode_editar)
