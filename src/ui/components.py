import html
from collections.abc import Callable
from datetime import date, datetime
from decimal import Decimal
from typing import Any, TypeVar

import streamlit as st

from src.core.exceptions import ErroDominio

T = TypeVar("T")


def formatar_moeda(valor: Decimal | float | int) -> str:
    quantia = Decimal(str(valor))
    texto = f"{quantia:,.2f}"
    texto = texto.replace(",", "_").replace(".", ",").replace("_", ".")
    return f"R$ {texto}"


def formatar_data(valor: date | None) -> str:
    if valor is None:
        return "-"
    return valor.strftime("%d/%m/%Y")


def formatar_data_hora(valor: datetime | None) -> str:
    if valor is None:
        return "-"
    return valor.strftime("%d/%m/%Y %H:%M")


def formatar_status_ativo(ativo: bool) -> str:
    return "Ativo" if ativo else "Inativo"


def cabecalho_pagina(
    titulo: str,
    subtitulo: str,
    secao: str = "Gestão Clínica Integrada",
) -> None:
    st.markdown(
        f"""
        <div class="pagina-cabecalho">
            <div class="pagina-kicker">{html.escape(secao)}</div>
            <h1 class="pagina-titulo">{html.escape(titulo)}</h1>
            <p class="pagina-subtitulo">{html.escape(subtitulo)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def filtro_ativos(chave: str) -> bool:
    return st.checkbox("Mostrar apenas ativos", value=True, key=chave)


def exibir_tabela(
    linhas: list[dict[str, Any]],
    mensagem_vazia: str = "Nenhum registro encontrado.",
) -> None:
    if not linhas:
        st.info(mensagem_vazia)
        return
    st.dataframe(linhas, use_container_width=True, hide_index=True)


def executar_acao(
    acao: Callable[[], T],
    mensagem_sucesso: str,
    recarregar: bool = True,
) -> T | None:
    try:
        resultado = acao()
    except ErroDominio as erro:
        st.error(str(erro))
        return None
    st.success(mensagem_sucesso)
    if recarregar:
        st.rerun()
    return resultado
