from datetime import date, datetime
from decimal import Decimal
from typing import Any

import psycopg

from src.core.enums import StatusCompra
from src.domain.models import Compra, ItemCompra


class CompraRepository:
    @staticmethod
    def _mapear_item(linha: dict[str, Any]) -> ItemCompra:
        return ItemCompra(
            id=int(linha["id"]),
            compra_id=int(linha["compra_id"]),
            produto_id=int(linha["produto_id"]),
            quantidade=int(linha["quantidade"]),
            custo_unitario=Decimal(linha["custo_unitario"]),
            subtotal=Decimal(linha["subtotal"]),
            produto_nome=str(linha.get("produto_nome", "")),
        )

    @staticmethod
    def _mapear_compra(
        linha: dict[str, Any],
        itens: tuple[ItemCompra, ...] = (),
    ) -> Compra:
        return Compra(
            id=int(linha["id"]),
            fornecedor_id=int(linha["fornecedor_id"]),
            status=StatusCompra(linha["status"]),
            valor_total=Decimal(linha["valor_total"]),
            data_vencimento=linha["data_vencimento"],
            observacao=str(linha["observacao"]),
            usuario_id=int(linha["usuario_id"]),
            criado_em=linha["criado_em"],
            recebida_em=linha["recebida_em"],
            fornecedor_nome=str(linha.get("fornecedor_nome", "")),
            usuario_nome=str(linha.get("usuario_nome", "")),
            itens=itens,
        )

    def _buscar_itens(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        compra_id: int,
    ) -> tuple[ItemCompra, ...]:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    ic.id,
                    ic.compra_id,
                    ic.produto_id,
                    ic.quantidade,
                    ic.custo_unitario,
                    ic.subtotal,
                    p.nome AS produto_nome
                FROM itens_compra ic
                JOIN produtos p ON p.id = ic.produto_id
                WHERE ic.compra_id = %s
                ORDER BY ic.id ASC
                """,
                (compra_id,),
            )
            return tuple(self._mapear_item(linha) for linha in cursor.fetchall())

    def buscar_por_id(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        compra_id: int,
    ) -> Compra | None:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    c.id,
                    c.fornecedor_id,
                    c.status,
                    c.valor_total,
                    c.data_vencimento,
                    c.observacao,
                    c.usuario_id,
                    c.criado_em,
                    c.recebida_em,
                    f.razao_social AS fornecedor_nome,
                    u.nome AS usuario_nome
                FROM compras c
                JOIN fornecedores f ON f.id = c.fornecedor_id
                JOIN usuarios u ON u.id = c.usuario_id
                WHERE c.id = %s
                """,
                (compra_id,),
            )
            linha = cursor.fetchone()
        if not linha:
            return None
        itens = self._buscar_itens(conexao, compra_id)
        return self._mapear_compra(linha, itens)

    def buscar_por_id_com_trava(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        compra_id: int,
    ) -> Compra | None:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    c.id,
                    c.fornecedor_id,
                    c.status,
                    c.valor_total,
                    c.data_vencimento,
                    c.observacao,
                    c.usuario_id,
                    c.criado_em,
                    c.recebida_em,
                    f.razao_social AS fornecedor_nome,
                    u.nome AS usuario_nome
                FROM compras c
                JOIN fornecedores f ON f.id = c.fornecedor_id
                JOIN usuarios u ON u.id = c.usuario_id
                WHERE c.id = %s
                FOR UPDATE OF c
                """,
                (compra_id,),
            )
            linha = cursor.fetchone()
        if not linha:
            return None
        itens = self._buscar_itens(conexao, compra_id)
        return self._mapear_compra(linha, itens)

    def criar(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        fornecedor_id: int,
        valor_total: Decimal,
        data_vencimento: date,
        observacao: str,
        usuario_id: int,
        criado_em: datetime | None = None,
    ) -> int:
        with conexao.cursor() as cursor:
            if criado_em is not None:
                cursor.execute(
                    """
                    INSERT INTO compras (
                        fornecedor_id,
                        valor_total,
                        data_vencimento,
                        observacao,
                        usuario_id,
                        criado_em
                    )
                    VALUES (%s, %s, %s, %s, %s, %s)
                    RETURNING id
                    """,
                    (
                        fornecedor_id,
                        valor_total,
                        data_vencimento,
                        observacao,
                        usuario_id,
                        criado_em,
                    ),
                )
            else:
                cursor.execute(
                    """
                    INSERT INTO compras (
                        fornecedor_id,
                        valor_total,
                        data_vencimento,
                        observacao,
                        usuario_id
                    )
                    VALUES (%s, %s, %s, %s, %s)
                    RETURNING id
                    """,
                    (
                        fornecedor_id,
                        valor_total,
                        data_vencimento,
                        observacao,
                        usuario_id,
                    ),
                )
            return int(cursor.fetchone()["id"])

    def inserir_item(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        compra_id: int,
        produto_id: int,
        quantidade: int,
        custo_unitario: Decimal,
        subtotal: Decimal,
    ) -> None:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO itens_compra (
                    compra_id,
                    produto_id,
                    quantidade,
                    custo_unitario,
                    subtotal
                )
                VALUES (%s, %s, %s, %s, %s)
                """,
                (compra_id, produto_id, quantidade, custo_unitario, subtotal),
            )

    def listar(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        status: StatusCompra | None = None,
        limite: int = 200,
    ) -> list[Compra]:
        clausula = "WHERE c.status = %s" if status is not None else ""
        parametros: list[Any] = [status.value] if status is not None else []
        parametros.append(limite)
        with conexao.cursor() as cursor:
            cursor.execute(
                f"""
                SELECT
                    c.id,
                    c.fornecedor_id,
                    c.status,
                    c.valor_total,
                    c.data_vencimento,
                    c.observacao,
                    c.usuario_id,
                    c.criado_em,
                    c.recebida_em,
                    f.razao_social AS fornecedor_nome,
                    u.nome AS usuario_nome
                FROM compras c
                JOIN fornecedores f ON f.id = c.fornecedor_id
                JOIN usuarios u ON u.id = c.usuario_id
                {clausula}
                ORDER BY c.criado_em DESC, c.id DESC
                LIMIT %s
                """,
                parametros,
            )
            return [self._mapear_compra(linha) for linha in cursor.fetchall()]

    def atualizar_status(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        compra_id: int,
        novo_status: StatusCompra,
        recebida_em: datetime | None = None,
    ) -> Compra | None:
        with conexao.cursor() as cursor:
            if novo_status == StatusCompra.RECEBIDA:
                if recebida_em is not None:
                    cursor.execute(
                        """
                        UPDATE compras
                        SET status = %s, recebida_em = %s
                        WHERE id = %s
                        """,
                        (novo_status.value, recebida_em, compra_id),
                    )
                else:
                    cursor.execute(
                        """
                        UPDATE compras
                        SET status = %s, recebida_em = NOW()
                        WHERE id = %s
                        """,
                        (novo_status.value, compra_id),
                    )
            else:
                cursor.execute(
                    """
                    UPDATE compras
                    SET status = %s
                    WHERE id = %s
                    """,
                    (novo_status.value, compra_id),
                )
        return self.buscar_por_id(conexao, compra_id)
