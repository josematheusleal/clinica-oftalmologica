from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import psycopg
from psycopg.rows import dict_row

from src.core.config import obter_database_url
from src.core.exceptions import ErroRegistroDuplicado, ErroValidacao


class GerenciadorBanco:
    def __init__(self, database_url: str) -> None:
        self._database_url = database_url

    def _abrir_conexao(self) -> psycopg.Connection[dict[str, Any]]:
        return psycopg.connect(
            self._database_url,
            row_factory=dict_row,
            prepare_threshold=None,
        )

    @contextmanager
    def consulta(self) -> Iterator[psycopg.Connection[dict[str, Any]]]:
        with self._abrir_conexao() as conexao:
            yield conexao

    @contextmanager
    def transacao(self) -> Iterator[psycopg.Connection[dict[str, Any]]]:
        try:
            with self._abrir_conexao() as conexao:
                with conexao.transaction():
                    yield conexao
        except psycopg.errors.UniqueViolation as erro:
            raise ErroRegistroDuplicado(
                "Já existe um registro cadastrado com este identificador único."
            ) from erro
        except (
            psycopg.errors.ForeignKeyViolation,
            psycopg.errors.CheckViolation,
            psycopg.errors.NotNullViolation,
        ) as erro:
            raise ErroValidacao(
                "Os dados informados violam uma restrição de integridade do banco."
            ) from erro


def obter_gerenciador_banco(database_url: str | None = None) -> GerenciadorBanco:
    url = database_url or obter_database_url()
    return GerenciadorBanco(url)
