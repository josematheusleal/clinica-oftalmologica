from datetime import datetime
from typing import Any

import psycopg

from src.core.enums import OrigemOperacao, TipoMovimentacaoEstoque
from src.domain.models import MovimentacaoEstoque


class MovimentacaoEstoqueRepository:
    @staticmethod
    def _mapear(linha: dict[str, Any]) -> MovimentacaoEstoque:
        return MovimentacaoEstoque(
            id=int(linha["id"]),
            produto_id=int(linha["produto_id"]),
            tipo=TipoMovimentacaoEstoque(linha["tipo"]),
            quantidade=int(linha["quantidade"]),
            saldo_anterior=int(linha["saldo_anterior"]),
            saldo_posterior=int(linha["saldo_posterior"]),
            origem_tipo=OrigemOperacao(linha["origem_tipo"]),
            origem_id=int(linha["origem_id"]) if linha["origem_id"] is not None else None,
            motivo=str(linha["motivo"]),
            usuario_id=int(linha["usuario_id"]),
            criado_em=linha["criado_em"],
            produto_nome=str(linha.get("produto_nome", "")),
            usuario_nome=str(linha.get("usuario_nome", "")),
        )

    def buscar_por_id(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        movimentacao_id: int,
    ) -> MovimentacaoEstoque | None:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    m.id,
                    m.produto_id,
                    m.tipo,
                    m.quantidade,
                    m.saldo_anterior,
                    m.saldo_posterior,
                    m.origem_tipo,
                    m.origem_id,
                    m.motivo,
                    m.usuario_id,
                    m.criado_em,
                    p.nome AS produto_nome,
                    u.nome AS usuario_nome
                FROM movimentacoes_estoque m
                JOIN produtos p ON p.id = m.produto_id
                JOIN usuarios u ON u.id = m.usuario_id
                WHERE m.id = %s
                """,
                (movimentacao_id,),
            )
            linha = cursor.fetchone()
        return self._mapear(linha) if linha else None

    def registrar(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        produto_id: int,
        tipo: TipoMovimentacaoEstoque,
        quantidade: int,
        saldo_anterior: int,
        saldo_posterior: int,
        origem_tipo: OrigemOperacao,
        origem_id: int | None,
        motivo: str,
        usuario_id: int,
        criado_em: datetime | None = None,
    ) -> MovimentacaoEstoque:
        with conexao.cursor() as cursor:
            if criado_em is not None:
                cursor.execute(
                    """
                    INSERT INTO movimentacoes_estoque (
                        produto_id,
                        tipo,
                        quantidade,
                        saldo_anterior,
                        saldo_posterior,
                        origem_tipo,
                        origem_id,
                        motivo,
                        usuario_id,
                        criado_em
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING id
                    """,
                    (
                        produto_id,
                        tipo.value,
                        quantidade,
                        saldo_anterior,
                        saldo_posterior,
                        origem_tipo.value,
                        origem_id,
                        motivo,
                        usuario_id,
                        criado_em,
                    ),
                )
            else:
                cursor.execute(
                    """
                    INSERT INTO movimentacoes_estoque (
                        produto_id,
                        tipo,
                        quantidade,
                        saldo_anterior,
                        saldo_posterior,
                        origem_tipo,
                        origem_id,
                        motivo,
                        usuario_id
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING id
                    """,
                    (
                        produto_id,
                        tipo.value,
                        quantidade,
                        saldo_anterior,
                        saldo_posterior,
                        origem_tipo.value,
                        origem_id,
                        motivo,
                        usuario_id,
                    ),
                )
            novo_id = int(cursor.fetchone()["id"])
        return self.buscar_por_id(conexao, novo_id)

    def listar(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        produto_id: int | None = None,
        tipo: TipoMovimentacaoEstoque | None = None,
        limite: int = 200,
    ) -> list[MovimentacaoEstoque]:
        filtros: list[str] = []
        parametros: list[Any] = []
        if produto_id is not None:
            filtros.append("m.produto_id = %s")
            parametros.append(produto_id)
        if tipo is not None:
            filtros.append("m.tipo = %s")
            parametros.append(tipo.value)
        clausula = f"WHERE {' AND '.join(filtros)}" if filtros else ""
        parametros.append(limite)
        with conexao.cursor() as cursor:
            cursor.execute(
                f"""
                SELECT
                    m.id,
                    m.produto_id,
                    m.tipo,
                    m.quantidade,
                    m.saldo_anterior,
                    m.saldo_posterior,
                    m.origem_tipo,
                    m.origem_id,
                    m.motivo,
                    m.usuario_id,
                    m.criado_em,
                    p.nome AS produto_nome,
                    u.nome AS usuario_nome
                FROM movimentacoes_estoque m
                JOIN produtos p ON p.id = m.produto_id
                JOIN usuarios u ON u.id = m.usuario_id
                {clausula}
                ORDER BY m.criado_em DESC, m.id DESC
                LIMIT %s
                """,
                parametros,
            )
            return [self._mapear(linha) for linha in cursor.fetchall()]
