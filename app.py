import streamlit as st

from src.core.auth import exigir_autenticacao
from src.core.constants import NOME_APLICACAO
from src.core.database import obter_gerenciador_banco
from src.core.enums import ModuloSistema
from src.core.exceptions import ErroConfiguracao
from src.ui.layout import (
    ContainerServicos,
    construir_servicos,
    listar_modulos_disponiveis,
    renderizar_barra_lateral,
)
from src.ui.pages.administracao import renderizar_administracao
from src.ui.pages.cadastros import renderizar_cadastros
from src.ui.pages.compras import renderizar_compras
from src.ui.pages.estoque import renderizar_estoque
from src.ui.pages.financeiro import renderizar_financeiro
from src.ui.pages.inicio import renderizar_inicio
from src.ui.pages.operacional import renderizar_operacional
from src.ui.pages.vendas import renderizar_vendas
from src.ui.theme import aplicar_tema

st.set_page_config(page_title=NOME_APLICACAO, layout="wide")


@st.cache_resource
def _obter_servicos() -> ContainerServicos:
    banco = obter_gerenciador_banco()
    return construir_servicos(banco)


def main() -> None:
    aplicar_tema()
    try:
        servicos = _obter_servicos()
    except ErroConfiguracao as erro:
        st.error(str(erro))
        st.stop()

    usuario = exigir_autenticacao(servicos.auth)
    modulos_disponiveis = listar_modulos_disponiveis(usuario, servicos.auth)
    modulo_atual = renderizar_barra_lateral(usuario, modulos_disponiveis)

    if modulo_atual == ModuloSistema.INICIO:
        renderizar_inicio(usuario, modulos_disponiveis)
    elif modulo_atual == ModuloSistema.CADASTROS:
        renderizar_cadastros(servicos.cadastro, usuario)
    elif modulo_atual == ModuloSistema.ESTOQUE:
        renderizar_estoque(servicos.estoque, usuario)
    elif modulo_atual == ModuloSistema.COMPRAS:
        renderizar_compras(servicos.compra, servicos.cadastro, usuario)
    elif modulo_atual == ModuloSistema.VENDAS:
        renderizar_vendas(servicos.venda, servicos.cadastro, usuario)
    elif modulo_atual == ModuloSistema.OPERACIONAL:
        renderizar_operacional(servicos.atendimento, servicos.cadastro, usuario)
    elif modulo_atual == ModuloSistema.FINANCEIRO:
        renderizar_financeiro(servicos.financeiro, usuario)
    elif modulo_atual == ModuloSistema.ADMINISTRACAO:
        renderizar_administracao(servicos.auth, usuario)


if __name__ == "__main__":
    main()
