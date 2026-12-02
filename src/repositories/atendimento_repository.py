from datetime import datetime
from decimal import Decimal
from typing import Any

import psycopg

from src.core.enums import StatusAtendimento
from src.domain.models import Atendimento, InsumoAtendimento


class AtendimentoRepository:
    @staticmethod
    def _mapear_insumo(linha: dict[str, Any]) -> InsumoAtendimento:
        return InsumoAtendimento(
            id=int(linha["id"]),
            atendimento_id=int(linha["atendimento_id"]),
            produto_id=int(linha["produto_id"]),
            quantidade=int(linha["quantidade"]),
            produto_nome=str(linha.get("produto_nome", "")),
        )

    @staticmethod
    def _mapear_atendimento(
        linha: dict[str, Any],
        insumos: tuple[InsumoAtendimento, ...] = (),
    ) -> Atendimento:
        return Atendimento(
            id=int(linha["id"]),
            paciente_id=int(linha["paciente_id"]),
            profissional_id=int(linha["profissional_id"]),
            servico_id=int(linha["servico_id"]),
            convenio_id=int(linha["convenio_id"]),
            data_hora_inicio=linha["data_hora_inicio"],
            data_hora_fim=linha["data_hora_fim"],
            status=StatusAtendimento(linha["status"]),
            valor_cobrado=Decimal(linha["valor_cobrado"]),
            observacoes=str(linha["observacoes"]),
            usuario_id=int(linha["usuario_id"]),
            criado_em=linha["criado_em"],
            concluido_em=linha["concluido_em"],
            paciente_nome=str(linha.get("paciente_nome", "")),
            profissional_nome=str(linha.get("profissional_nome", "")),
            servico_nome=str(linha.get("servico_nome", "")),
            convenio_nome=str(linha.get("convenio_nome", "")),
            usuario_nome=str(linha.get("usuario_nome", "")),
            insumos=insumos,
        )

    def _buscar_insumos(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        atendimento_id: int,
    ) -> tuple[InsumoAtendimento, ...]:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    ia.id,
                    ia.atendimento_id,
                    ia.produto_id,
                    ia.quantidade,
                    p.nome AS produto_nome
                FROM insumos_atendimento ia
                JOIN produtos p ON p.id = ia.produto_id
                WHERE ia.atendimento_id = %s
                ORDER BY ia.id ASC
                """,
                (atendimento_id,),
            )
            return tuple(self._mapear_insumo(linha) for linha in cursor.fetchall())

    def buscar_por_id(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        atendimento_id: int,
    ) -> Atendimento | None:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    a.id,
                    a.paciente_id,
                    a.profissional_id,
                    a.servico_id,
                    a.convenio_id,
                    a.data_hora_inicio,
                    a.data_hora_fim,
                    a.status,
                    a.valor_cobrado,
                    a.observacoes,
                    a.usuario_id,
                    a.criado_em,
                    a.concluido_em,
                    pac.nome AS paciente_nome,
                    prof.nome AS profissional_nome,
                    s.nome AS servico_nome,
                    c.nome AS convenio_nome,
                    u.nome AS usuario_nome
                FROM atendimentos a
                JOIN pacientes pac ON pac.id = a.paciente_id
                JOIN profissionais prof ON prof.id = a.profissional_id
                JOIN servicos s ON s.id = a.servico_id
                JOIN convenios c ON c.id = a.convenio_id
                JOIN usuarios u ON u.id = a.usuario_id
                WHERE a.id = %s
                """,
                (atendimento_id,),
            )
            linha = cursor.fetchone()
        if not linha:
            return None
        insumos = self._buscar_insumos(conexao, atendimento_id)
        return self._mapear_atendimento(linha, insumos)

    def buscar_por_id_com_trava(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        atendimento_id: int,
    ) -> Atendimento | None:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    a.id,
                    a.paciente_id,
                    a.profissional_id,
                    a.servico_id,
                    a.convenio_id,
                    a.data_hora_inicio,
                    a.data_hora_fim,
                    a.status,
                    a.valor_cobrado,
                    a.observacoes,
                    a.usuario_id,
                    a.criado_em,
                    a.concluido_em,
                    pac.nome AS paciente_nome,
                    prof.nome AS profissional_nome,
                    s.nome AS servico_nome,
                    c.nome AS convenio_nome,
                    u.nome AS usuario_nome
                FROM atendimentos a
                JOIN pacientes pac ON pac.id = a.paciente_id
                JOIN profissionais prof ON prof.id = a.profissional_id
                JOIN servicos s ON s.id = a.servico_id
                JOIN convenios c ON c.id = a.convenio_id
                JOIN usuarios u ON u.id = a.usuario_id
                WHERE a.id = %s
                FOR UPDATE OF a
                """,
                (atendimento_id,),
            )
            linha = cursor.fetchone()
        if not linha:
            return None
        insumos = self._buscar_insumos(conexao, atendimento_id)
        return self._mapear_atendimento(linha, insumos)

    def existe_conflito_agenda(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        profissional_id: int,
        data_hora_inicio: datetime,
        data_hora_fim: datetime,
        ignorar_atendimento_id: int | None = None,
    ) -> bool:
        parametros: list[Any] = [profissional_id, data_hora_fim, data_hora_inicio]
        filtro_ignorar = ""
        if ignorar_atendimento_id is not None:
            filtro_ignorar = "AND id <> %s"
            parametros.append(ignorar_atendimento_id)
        with conexao.cursor() as cursor:
            cursor.execute(
                f"""
                SELECT 1
                FROM atendimentos
                WHERE profissional_id = %s
                  AND status = 'AGENDADO'
                  AND data_hora_inicio < %s
                  AND data_hora_fim > %s
                  {filtro_ignorar}
                LIMIT 1
                """,
                parametros,
            )
            return cursor.fetchone() is not None

    def criar(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        paciente_id: int,
        profissional_id: int,
        servico_id: int,
        convenio_id: int,
        data_hora_inicio: datetime,
        data_hora_fim: datetime,
        valor_cobrado: Decimal,
        observacoes: str,
        usuario_id: int,
        criado_em: datetime | None = None,
    ) -> int:
        with conexao.cursor() as cursor:
            if criado_em is not None:
                cursor.execute(
                    """
                    INSERT INTO atendimentos (
                        paciente_id,
                        profissional_id,
                        servico_id,
                        convenio_id,
                        data_hora_inicio,
                        data_hora_fim,
                        valor_cobrado,
                        observacoes,
                        usuario_id,
                        criado_em
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING id
                    """,
                    (
                        paciente_id,
                        profissional_id,
                        servico_id,
                        convenio_id,
                        data_hora_inicio,
                        data_hora_fim,
                        valor_cobrado,
                        observacoes,
                        usuario_id,
                        criado_em,
                    ),
                )
            else:
                cursor.execute(
                    """
                    INSERT INTO atendimentos (
                        paciente_id,
                        profissional_id,
                        servico_id,
                        convenio_id,
                        data_hora_inicio,
                        data_hora_fim,
                        valor_cobrado,
                        observacoes,
                        usuario_id
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING id
                    """,
                    (
                        paciente_id,
                        profissional_id,
                        servico_id,
                        convenio_id,
                        data_hora_inicio,
                        data_hora_fim,
                        valor_cobrado,
                        observacoes,
                        usuario_id,
                    ),
                )
            return int(cursor.fetchone()["id"])

    def inserir_insumo(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        atendimento_id: int,
        produto_id: int,
        quantidade: int,
    ) -> None:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO insumos_atendimento (
                    atendimento_id,
                    produto_id,
                    quantidade
                )
                VALUES (%s, %s, %s)
                """,
                (atendimento_id, produto_id, quantidade),
            )

    def listar(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        status: StatusAtendimento | None = None,
        profissional_id: int | None = None,
        limite: int = 200,
    ) -> list[Atendimento]:
        filtros: list[str] = []
        parametros: list[Any] = []
        if status is not None:
            filtros.append("a.status = %s")
            parametros.append(status.value)
        if profissional_id is not None:
            filtros.append("a.profissional_id = %s")
            parametros.append(profissional_id)
        clausula = f"WHERE {' AND '.join(filtros)}" if filtros else ""
        parametros.append(limite)
        with conexao.cursor() as cursor:
            cursor.execute(
                f"""
                SELECT
                    a.id,
                    a.paciente_id,
                    a.profissional_id,
                    a.servico_id,
                    a.convenio_id,
                    a.data_hora_inicio,
                    a.data_hora_fim,
                    a.status,
                    a.valor_cobrado,
                    a.observacoes,
                    a.usuario_id,
                    a.criado_em,
                    a.concluido_em,
                    pac.nome AS paciente_nome,
                    prof.nome AS profissional_nome,
                    s.nome AS servico_nome,
                    c.nome AS convenio_nome,
                    u.nome AS usuario_nome
                FROM atendimentos a
                JOIN pacientes pac ON pac.id = a.paciente_id
                JOIN profissionais prof ON prof.id = a.profissional_id
                JOIN servicos s ON s.id = a.servico_id
                JOIN convenios c ON c.id = a.convenio_id
                JOIN usuarios u ON u.id = a.usuario_id
                {clausula}
                ORDER BY a.data_hora_inicio DESC, a.id DESC
                LIMIT %s
                """,
                parametros,
            )
            return [self._mapear_atendimento(linha) for linha in cursor.fetchall()]

    def atualizar_status(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        atendimento_id: int,
        novo_status: StatusAtendimento,
        observacoes: str | None = None,
        concluido_em: datetime | None = None,
    ) -> Atendimento | None:
        campos: list[str] = ["status = %s"]
        parametros: list[Any] = [novo_status.value]
        if observacoes is not None:
            campos.append("observacoes = %s")
            parametros.append(observacoes)
        if novo_status == StatusAtendimento.CONCLUIDO:
            if concluido_em is not None:
                campos.append("concluido_em = %s")
                parametros.append(concluido_em)
            else:
                campos.append("concluido_em = NOW()")
        parametros.append(atendimento_id)
        with conexao.cursor() as cursor:
            cursor.execute(
                f"""
                UPDATE atendimentos
                SET {', '.join(campos)}
                WHERE id = %s
                """,
                parametros,
            )
        return self.buscar_por_id(conexao, atendimento_id)
