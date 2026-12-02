from datetime import date, datetime
from decimal import Decimal
from typing import Any

import psycopg

from src.core.constants import ZERO_DECIMAL
from src.core.enums import (
    CategoriaFinanceira,
    FormaPagamento,
    OrigemOperacao,
    StatusContaFinanceira,
    TipoContaFinanceira,
    TipoLancamentoCaixa,
)
from src.domain.models import ContaFinanceira, LancamentoCaixa


class ContaFinanceiraRepository:
    @staticmethod
    def _mapear(linha: dict[str, Any]) -> ContaFinanceira:
        return ContaFinanceira(
            id=int(linha["id"]),
            tipo=TipoContaFinanceira(linha["tipo"]),
            descricao=str(linha["descricao"]),
            categoria=CategoriaFinanceira(linha["categoria"]),
            valor=Decimal(linha["valor"]),
            data_vencimento=linha["data_vencimento"],
            status=StatusContaFinanceira(linha["status"]),
            origem_tipo=OrigemOperacao(linha["origem_tipo"]),
            origem_id=int(linha["origem_id"]) if linha["origem_id"] is not None else None,
            usuario_id=int(linha["usuario_id"]),
            criado_em=linha["criado_em"],
            quitada_em=linha["quitada_em"],
            usuario_nome=str(linha.get("usuario_nome", "")),
        )

    def buscar_por_id(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        conta_id: int,
    ) -> ContaFinanceira | None:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    c.id,
                    c.tipo,
                    c.descricao,
                    c.categoria,
                    c.valor,
                    c.data_vencimento,
                    c.status,
                    c.origem_tipo,
                    c.origem_id,
                    c.usuario_id,
                    c.criado_em,
                    c.quitada_em,
                    u.nome AS usuario_nome
                FROM contas_financeiras c
                JOIN usuarios u ON u.id = c.usuario_id
                WHERE c.id = %s
                """,
                (conta_id,),
            )
            linha = cursor.fetchone()
        return self._mapear(linha) if linha else None

    def buscar_por_id_com_trava(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        conta_id: int,
    ) -> ContaFinanceira | None:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    c.id,
                    c.tipo,
                    c.descricao,
                    c.categoria,
                    c.valor,
                    c.data_vencimento,
                    c.status,
                    c.origem_tipo,
                    c.origem_id,
                    c.usuario_id,
                    c.criado_em,
                    c.quitada_em,
                    u.nome AS usuario_nome
                FROM contas_financeiras c
                JOIN usuarios u ON u.id = c.usuario_id
                WHERE c.id = %s
                FOR UPDATE OF c
                """,
                (conta_id,),
            )
            linha = cursor.fetchone()
        return self._mapear(linha) if linha else None

    def buscar_por_origem(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        origem_tipo: OrigemOperacao,
        origem_id: int,
    ) -> list[ContaFinanceira]:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    c.id,
                    c.tipo,
                    c.descricao,
                    c.categoria,
                    c.valor,
                    c.data_vencimento,
                    c.status,
                    c.origem_tipo,
                    c.origem_id,
                    c.usuario_id,
                    c.criado_em,
                    c.quitada_em,
                    u.nome AS usuario_nome
                FROM contas_financeiras c
                JOIN usuarios u ON u.id = c.usuario_id
                WHERE c.origem_tipo = %s AND c.origem_id = %s
                FOR UPDATE OF c
                """,
                (origem_tipo.value, origem_id),
            )
            return [self._mapear(linha) for linha in cursor.fetchall()]

    def criar(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        tipo: TipoContaFinanceira,
        descricao: str,
        categoria: CategoriaFinanceira,
        valor: Decimal,
        data_vencimento: date,
        origem_tipo: OrigemOperacao,
        origem_id: int | None,
        usuario_id: int,
        criado_em: datetime | None = None,
    ) -> ContaFinanceira:
        with conexao.cursor() as cursor:
            if criado_em is not None:
                cursor.execute(
                    """
                    INSERT INTO contas_financeiras (
                        tipo,
                        descricao,
                        categoria,
                        valor,
                        data_vencimento,
                        origem_tipo,
                        origem_id,
                        usuario_id,
                        criado_em
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING id
                    """,
                    (
                        tipo.value,
                        descricao,
                        categoria.value,
                        valor,
                        data_vencimento,
                        origem_tipo.value,
                        origem_id,
                        usuario_id,
                        criado_em,
                    ),
                )
            else:
                cursor.execute(
                    """
                    INSERT INTO contas_financeiras (
                        tipo,
                        descricao,
                        categoria,
                        valor,
                        data_vencimento,
                        origem_tipo,
                        origem_id,
                        usuario_id
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING id
                    """,
                    (
                        tipo.value,
                        descricao,
                        categoria.value,
                        valor,
                        data_vencimento,
                        origem_tipo.value,
                        origem_id,
                        usuario_id,
                    ),
                )
            novo_id = int(cursor.fetchone()["id"])
        return self.buscar_por_id(conexao, novo_id)

    def listar(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        tipo: TipoContaFinanceira | None = None,
        status: StatusContaFinanceira | None = None,
        limite: int = 200,
    ) -> list[ContaFinanceira]:
        filtros: list[str] = []
        parametros: list[Any] = []
        if tipo is not None:
            filtros.append("c.tipo = %s")
            parametros.append(tipo.value)
        if status is not None:
            filtros.append("c.status = %s")
            parametros.append(status.value)
        clausula = f"WHERE {' AND '.join(filtros)}" if filtros else ""
        parametros.append(limite)
        with conexao.cursor() as cursor:
            cursor.execute(
                f"""
                SELECT
                    c.id,
                    c.tipo,
                    c.descricao,
                    c.categoria,
                    c.valor,
                    c.data_vencimento,
                    c.status,
                    c.origem_tipo,
                    c.origem_id,
                    c.usuario_id,
                    c.criado_em,
                    c.quitada_em,
                    u.nome AS usuario_nome
                FROM contas_financeiras c
                JOIN usuarios u ON u.id = c.usuario_id
                {clausula}
                ORDER BY c.data_vencimento ASC, c.id DESC
                LIMIT %s
                """,
                parametros,
            )
            return [self._mapear(linha) for linha in cursor.fetchall()]

    def marcar_como_paga(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        conta_id: int,
        quitada_em: datetime | None = None,
    ) -> ContaFinanceira | None:
        with conexao.cursor() as cursor:
            if quitada_em is not None:
                cursor.execute(
                    """
                    UPDATE contas_financeiras
                    SET status = %s, quitada_em = %s
                    WHERE id = %s
                    RETURNING id
                    """,
                    (StatusContaFinanceira.PAGA.value, quitada_em, conta_id),
                )
            else:
                cursor.execute(
                    """
                    UPDATE contas_financeiras
                    SET status = %s, quitada_em = NOW()
                    WHERE id = %s
                    RETURNING id
                    """,
                    (StatusContaFinanceira.PAGA.value, conta_id),
                )
            linha = cursor.fetchone()
        return self.buscar_por_id(conexao, int(linha["id"])) if linha else None

    def cancelar(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        conta_id: int,
    ) -> ContaFinanceira | None:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                UPDATE contas_financeiras
                SET status = %s
                WHERE id = %s
                RETURNING id
                """,
                (StatusContaFinanceira.CANCELADA.value, conta_id),
            )
            linha = cursor.fetchone()
        return self.buscar_por_id(conexao, int(linha["id"])) if linha else None

    def somar_abertas_por_tipo(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
    ) -> tuple[Decimal, Decimal]:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    COALESCE(SUM(CASE WHEN tipo = 'RECEBER' THEN valor ELSE 0 END), 0) AS receber,
                    COALESCE(SUM(CASE WHEN tipo = 'PAGAR' THEN valor ELSE 0 END), 0) AS pagar
                FROM contas_financeiras
                WHERE status = 'ABERTA'
                """
            )
            linha = cursor.fetchone()
        return Decimal(linha["receber"]), Decimal(linha["pagar"])


class LancamentoCaixaRepository:
    @staticmethod
    def _mapear(linha: dict[str, Any]) -> LancamentoCaixa:
        return LancamentoCaixa(
            id=int(linha["id"]),
            conta_id=int(linha["conta_id"]) if linha["conta_id"] is not None else None,
            lancamento_estornado_id=(
                int(linha["lancamento_estornado_id"])
                if linha["lancamento_estornado_id"] is not None
                else None
            ),
            tipo=TipoLancamentoCaixa(linha["tipo"]),
            valor=Decimal(linha["valor"]),
            forma_pagamento=FormaPagamento(linha["forma_pagamento"]),
            descricao=str(linha["descricao"]),
            usuario_id=int(linha["usuario_id"]),
            criado_em=linha["criado_em"],
            usuario_nome=str(linha.get("usuario_nome", "")),
        )

    def buscar_por_id(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        lancamento_id: int,
    ) -> LancamentoCaixa | None:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    l.id,
                    l.conta_id,
                    l.lancamento_estornado_id,
                    l.tipo,
                    l.valor,
                    l.forma_pagamento,
                    l.descricao,
                    l.usuario_id,
                    l.criado_em,
                    u.nome AS usuario_nome
                FROM lancamentos_caixa l
                JOIN usuarios u ON u.id = l.usuario_id
                WHERE l.id = %s
                """,
                (lancamento_id,),
            )
            linha = cursor.fetchone()
        return self._mapear(linha) if linha else None

    def buscar_por_conta(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        conta_id: int,
    ) -> list[LancamentoCaixa]:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    l.id,
                    l.conta_id,
                    l.lancamento_estornado_id,
                    l.tipo,
                    l.valor,
                    l.forma_pagamento,
                    l.descricao,
                    l.usuario_id,
                    l.criado_em,
                    u.nome AS usuario_nome
                FROM lancamentos_caixa l
                JOIN usuarios u ON u.id = l.usuario_id
                WHERE l.conta_id = %s
                ORDER BY l.id ASC
                """,
                (conta_id,),
            )
            return [self._mapear(linha) for linha in cursor.fetchall()]

    def possui_estorno(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        lancamento_id: int,
    ) -> bool:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                SELECT 1
                FROM lancamentos_caixa
                WHERE lancamento_estornado_id = %s
                LIMIT 1
                """,
                (lancamento_id,),
            )
            return cursor.fetchone() is not None

    def criar(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        tipo: TipoLancamentoCaixa,
        valor: Decimal,
        forma_pagamento: FormaPagamento,
        descricao: str,
        usuario_id: int,
        conta_id: int | None = None,
        lancamento_estornado_id: int | None = None,
        criado_em: datetime | None = None,
    ) -> LancamentoCaixa:
        with conexao.cursor() as cursor:
            if criado_em is not None:
                cursor.execute(
                    """
                    INSERT INTO lancamentos_caixa (
                        conta_id,
                        lancamento_estornado_id,
                        tipo,
                        valor,
                        forma_pagamento,
                        descricao,
                        usuario_id,
                        criado_em
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING id
                    """,
                    (
                        conta_id,
                        lancamento_estornado_id,
                        tipo.value,
                        valor,
                        forma_pagamento.value,
                        descricao,
                        usuario_id,
                        criado_em,
                    ),
                )
            else:
                cursor.execute(
                    """
                    INSERT INTO lancamentos_caixa (
                        conta_id,
                        lancamento_estornado_id,
                        tipo,
                        valor,
                        forma_pagamento,
                        descricao,
                        usuario_id
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    RETURNING id
                    """,
                    (
                        conta_id,
                        lancamento_estornado_id,
                        tipo.value,
                        valor,
                        forma_pagamento.value,
                        descricao,
                        usuario_id,
                    ),
                )
            novo_id = int(cursor.fetchone()["id"])
        return self.buscar_por_id(conexao, novo_id)

    def listar(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        tipo: TipoLancamentoCaixa | None = None,
        limite: int = 200,
    ) -> list[LancamentoCaixa]:
        clausula = "WHERE l.tipo = %s" if tipo is not None else ""
        parametros: list[Any] = [tipo.value] if tipo is not None else []
        parametros.append(limite)
        with conexao.cursor() as cursor:
            cursor.execute(
                f"""
                SELECT
                    l.id,
                    l.conta_id,
                    l.lancamento_estornado_id,
                    l.tipo,
                    l.valor,
                    l.forma_pagamento,
                    l.descricao,
                    l.usuario_id,
                    l.criado_em,
                    u.nome AS usuario_nome
                FROM lancamentos_caixa l
                JOIN usuarios u ON u.id = l.usuario_id
                {clausula}
                ORDER BY l.criado_em DESC, l.id DESC
                LIMIT %s
                """,
                parametros,
            )
            return [self._mapear(linha) for linha in cursor.fetchall()]

    def calcular_totais(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
    ) -> tuple[Decimal, Decimal]:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    COALESCE(
                        SUM(
                            CASE
                                WHEN tipo = 'ENTRADA' THEN valor
                                WHEN tipo = 'ESTORNO_ENTRADA' THEN -valor
                                ELSE 0
                            END
                        ),
                        0
                    ) AS entradas_liquidas,
                    COALESCE(
                        SUM(
                            CASE
                                WHEN tipo = 'SAIDA' THEN valor
                                WHEN tipo = 'ESTORNO_SAIDA' THEN -valor
                                ELSE 0
                            END
                        ),
                        0
                    ) AS saidas_liquidas
                FROM lancamentos_caixa
                """
            )
            linha = cursor.fetchone()
        if not linha:
            return ZERO_DECIMAL, ZERO_DECIMAL
        return Decimal(linha["entradas_liquidas"]), Decimal(linha["saidas_liquidas"])
