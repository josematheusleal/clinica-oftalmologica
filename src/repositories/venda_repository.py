from datetime import datetime
from decimal import Decimal
from typing import Any

import psycopg

from src.core.enums import FormaPagamento, StatusVenda
from src.domain.models import ItemVenda, Venda


class VendaRepository:
    @staticmethod
    def _mapear_item(linha: dict[str, Any]) -> ItemVenda:
        return ItemVenda(
            id=int(linha["id"]),
            venda_id=int(linha["venda_id"]),
            produto_id=(
                int(linha["produto_id"]) if linha["produto_id"] is not None else None
            ),
            servico_id=(
                int(linha["servico_id"]) if linha["servico_id"] is not None else None
            ),
            quantidade=int(linha["quantidade"]),
            preco_unitario=Decimal(linha["preco_unitario"]),
            subtotal=Decimal(linha["subtotal"]),
            descricao=str(linha.get("descricao", "")),
        )

    @staticmethod
    def _mapear_venda(
        linha: dict[str, Any],
        itens: tuple[ItemVenda, ...] = (),
    ) -> Venda:
        return Venda(
            id=int(linha["id"]),
            paciente_id=int(linha["paciente_id"]),
            status=StatusVenda(linha["status"]),
            subtotal=Decimal(linha["subtotal"]),
            desconto=Decimal(linha["desconto"]),
            valor_total=Decimal(linha["valor_total"]),
            forma_pagamento=FormaPagamento(linha["forma_pagamento"]),
            usuario_id=int(linha["usuario_id"]),
            criado_em=linha["criado_em"],
            confirmada_em=linha["confirmada_em"],
            paciente_nome=str(linha.get("paciente_nome", "")),
            usuario_nome=str(linha.get("usuario_nome", "")),
            itens=itens,
        )

    def _buscar_itens(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        venda_id: int,
    ) -> tuple[ItemVenda, ...]:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    iv.id,
                    iv.venda_id,
                    iv.produto_id,
                    iv.servico_id,
                    iv.quantidade,
                    iv.preco_unitario,
                    iv.subtotal,
                    COALESCE(p.nome, s.nome, '') AS descricao
                FROM itens_venda iv
                LEFT JOIN produtos p ON p.id = iv.produto_id
                LEFT JOIN servicos s ON s.id = iv.servico_id
                WHERE iv.venda_id = %s
                ORDER BY iv.id ASC
                """,
                (venda_id,),
            )
            return tuple(self._mapear_item(linha) for linha in cursor.fetchall())

    def buscar_por_id(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        venda_id: int,
    ) -> Venda | None:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    v.id,
                    v.paciente_id,
                    v.status,
                    v.subtotal,
                    v.desconto,
                    v.valor_total,
                    v.forma_pagamento,
                    v.usuario_id,
                    v.criado_em,
                    v.confirmada_em,
                    pac.nome AS paciente_nome,
                    u.nome AS usuario_nome
                FROM vendas v
                JOIN pacientes pac ON pac.id = v.paciente_id
                JOIN usuarios u ON u.id = v.usuario_id
                WHERE v.id = %s
                """,
                (venda_id,),
            )
            linha = cursor.fetchone()
        if not linha:
            return None
        itens = self._buscar_itens(conexao, venda_id)
        return self._mapear_venda(linha, itens)

    def buscar_por_id_com_trava(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        venda_id: int,
    ) -> Venda | None:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    v.id,
                    v.paciente_id,
                    v.status,
                    v.subtotal,
                    v.desconto,
                    v.valor_total,
                    v.forma_pagamento,
                    v.usuario_id,
                    v.criado_em,
                    v.confirmada_em,
                    pac.nome AS paciente_nome,
                    u.nome AS usuario_nome
                FROM vendas v
                JOIN pacientes pac ON pac.id = v.paciente_id
                JOIN usuarios u ON u.id = v.usuario_id
                WHERE v.id = %s
                FOR UPDATE OF v
                """,
                (venda_id,),
            )
            linha = cursor.fetchone()
        if not linha:
            return None
        itens = self._buscar_itens(conexao, venda_id)
        return self._mapear_venda(linha, itens)

    def criar(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        paciente_id: int,
        subtotal: Decimal,
        desconto: Decimal,
        valor_total: Decimal,
        forma_pagamento: FormaPagamento,
        usuario_id: int,
        criado_em: datetime | None = None,
    ) -> int:
        with conexao.cursor() as cursor:
            if criado_em is not None:
                cursor.execute(
                    """
                    INSERT INTO vendas (
                        paciente_id,
                        subtotal,
                        desconto,
                        valor_total,
                        forma_pagamento,
                        usuario_id,
                        criado_em
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    RETURNING id
                    """,
                    (
                        paciente_id,
                        subtotal,
                        desconto,
                        valor_total,
                        forma_pagamento.value,
                        usuario_id,
                        criado_em,
                    ),
                )
            else:
                cursor.execute(
                    """
                    INSERT INTO vendas (
                        paciente_id,
                        subtotal,
                        desconto,
                        valor_total,
                        forma_pagamento,
                        usuario_id
                    )
                    VALUES (%s, %s, %s, %s, %s, %s)
                    RETURNING id
                    """,
                    (
                        paciente_id,
                        subtotal,
                        desconto,
                        valor_total,
                        forma_pagamento.value,
                        usuario_id,
                    ),
                )
            return int(cursor.fetchone()["id"])

    def inserir_item(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        venda_id: int,
        produto_id: int | None,
        servico_id: int | None,
        quantidade: int,
        preco_unitario: Decimal,
        subtotal: Decimal,
    ) -> None:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO itens_venda (
                    venda_id,
                    produto_id,
                    servico_id,
                    quantidade,
                    preco_unitario,
                    subtotal
                )
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (
                    venda_id,
                    produto_id,
                    servico_id,
                    quantidade,
                    preco_unitario,
                    subtotal,
                ),
            )

    def listar(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        status: StatusVenda | None = None,
        limite: int = 200,
    ) -> list[Venda]:
        clausula = "WHERE v.status = %s" if status is not None else ""
        parametros: list[Any] = [status.value] if status is not None else []
        parametros.append(limite)
        with conexao.cursor() as cursor:
            cursor.execute(
                f"""
                SELECT
                    v.id,
                    v.paciente_id,
                    v.status,
                    v.subtotal,
                    v.desconto,
                    v.valor_total,
                    v.forma_pagamento,
                    v.usuario_id,
                    v.criado_em,
                    v.confirmada_em,
                    pac.nome AS paciente_nome,
                    u.nome AS usuario_nome
                FROM vendas v
                JOIN pacientes pac ON pac.id = v.paciente_id
                JOIN usuarios u ON u.id = v.usuario_id
                {clausula}
                ORDER BY v.criado_em DESC, v.id DESC
                LIMIT %s
                """,
                parametros,
            )
            return [self._mapear_venda(linha) for linha in cursor.fetchall()]

    def atualizar_status(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        venda_id: int,
        novo_status: StatusVenda,
        confirmada_em: datetime | None = None,
    ) -> Venda | None:
        with conexao.cursor() as cursor:
            if novo_status == StatusVenda.CONFIRMADA:
                if confirmada_em is not None:
                    cursor.execute(
                        """
                        UPDATE vendas
                        SET status = %s, confirmada_em = %s
                        WHERE id = %s
                        """,
                        (novo_status.value, confirmada_em, venda_id),
                    )
                else:
                    cursor.execute(
                        """
                        UPDATE vendas
                        SET status = %s, confirmada_em = NOW()
                        WHERE id = %s
                        """,
                        (novo_status.value, venda_id),
                    )
            else:
                cursor.execute(
                    """
                    UPDATE vendas
                    SET status = %s
                    WHERE id = %s
                    """,
                    (novo_status.value, venda_id),
                )
        return self.buscar_por_id(conexao, venda_id)
