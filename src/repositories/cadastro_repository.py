from datetime import date
from decimal import Decimal
from typing import Any

import psycopg

from src.core.enums import TipoCategoria, TipoProduto
from src.domain.models import (
    Categoria,
    Convenio,
    Fornecedor,
    Paciente,
    Produto,
    Profissional,
    Servico,
)


class ConvenioRepository:
    @staticmethod
    def _mapear(linha: dict[str, Any]) -> Convenio:
        return Convenio(
            id=int(linha["id"]),
            nome=str(linha["nome"]),
            desconto_percentual=Decimal(linha["desconto_percentual"]),
            ativo=bool(linha["ativo"]),
            criado_em=linha["criado_em"],
        )

    def listar(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        apenas_ativos: bool = False,
    ) -> list[Convenio]:
        clausula = "WHERE ativo = TRUE" if apenas_ativos else ""
        with conexao.cursor() as cursor:
            cursor.execute(
                f"""
                SELECT id, nome, desconto_percentual, ativo, criado_em
                FROM convenios
                {clausula}
                ORDER BY nome ASC
                """
            )
            return [self._mapear(linha) for linha in cursor.fetchall()]

    def buscar_por_id(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        convenio_id: int,
    ) -> Convenio | None:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, nome, desconto_percentual, ativo, criado_em
                FROM convenios
                WHERE id = %s
                """,
                (convenio_id,),
            )
            linha = cursor.fetchone()
        return self._mapear(linha) if linha else None

    def criar(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        nome: str,
        desconto_percentual: Decimal,
    ) -> Convenio:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO convenios (nome, desconto_percentual)
                VALUES (%s, %s)
                RETURNING id, nome, desconto_percentual, ativo, criado_em
                """,
                (nome, desconto_percentual),
            )
            return self._mapear(cursor.fetchone())

    def atualizar(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        convenio_id: int,
        nome: str,
        desconto_percentual: Decimal,
    ) -> Convenio | None:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                UPDATE convenios
                SET nome = %s, desconto_percentual = %s
                WHERE id = %s
                RETURNING id, nome, desconto_percentual, ativo, criado_em
                """,
                (nome, desconto_percentual, convenio_id),
            )
            linha = cursor.fetchone()
        return self._mapear(linha) if linha else None

    def alterar_status(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        convenio_id: int,
        ativo: bool,
    ) -> Convenio | None:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                UPDATE convenios
                SET ativo = %s
                WHERE id = %s
                RETURNING id, nome, desconto_percentual, ativo, criado_em
                """,
                (ativo, convenio_id),
            )
            linha = cursor.fetchone()
        return self._mapear(linha) if linha else None


class CategoriaRepository:
    @staticmethod
    def _mapear(linha: dict[str, Any]) -> Categoria:
        return Categoria(
            id=int(linha["id"]),
            nome=str(linha["nome"]),
            tipo=TipoCategoria(linha["tipo"]),
            ativo=bool(linha["ativo"]),
            criado_em=linha["criado_em"],
        )

    def listar(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        tipo: TipoCategoria | None = None,
        apenas_ativos: bool = False,
    ) -> list[Categoria]:
        filtros: list[str] = []
        parametros: list[Any] = []
        if tipo is not None:
            filtros.append("tipo = %s")
            parametros.append(tipo.value)
        if apenas_ativos:
            filtros.append("ativo = TRUE")
        clausula = f"WHERE {' AND '.join(filtros)}" if filtros else ""
        with conexao.cursor() as cursor:
            cursor.execute(
                f"""
                SELECT id, nome, tipo, ativo, criado_em
                FROM categorias
                {clausula}
                ORDER BY tipo ASC, nome ASC
                """,
                parametros,
            )
            return [self._mapear(linha) for linha in cursor.fetchall()]

    def buscar_por_id(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        categoria_id: int,
    ) -> Categoria | None:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, nome, tipo, ativo, criado_em
                FROM categorias
                WHERE id = %s
                """,
                (categoria_id,),
            )
            linha = cursor.fetchone()
        return self._mapear(linha) if linha else None

    def criar(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        nome: str,
        tipo: TipoCategoria,
    ) -> Categoria:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO categorias (nome, tipo)
                VALUES (%s, %s)
                RETURNING id, nome, tipo, ativo, criado_em
                """,
                (nome, tipo.value),
            )
            return self._mapear(cursor.fetchone())

    def atualizar(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        categoria_id: int,
        nome: str,
        tipo: TipoCategoria,
    ) -> Categoria | None:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                UPDATE categorias
                SET nome = %s, tipo = %s
                WHERE id = %s
                RETURNING id, nome, tipo, ativo, criado_em
                """,
                (nome, tipo.value, categoria_id),
            )
            linha = cursor.fetchone()
        return self._mapear(linha) if linha else None

    def alterar_status(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        categoria_id: int,
        ativo: bool,
    ) -> Categoria | None:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                UPDATE categorias
                SET ativo = %s
                WHERE id = %s
                RETURNING id, nome, tipo, ativo, criado_em
                """,
                (ativo, categoria_id),
            )
            linha = cursor.fetchone()
        return self._mapear(linha) if linha else None


class PacienteRepository:
    @staticmethod
    def _mapear(linha: dict[str, Any]) -> Paciente:
        return Paciente(
            id=int(linha["id"]),
            nome=str(linha["nome"]),
            cpf=str(linha["cpf"]),
            telefone=str(linha["telefone"]),
            email=str(linha["email"]),
            data_nascimento=linha["data_nascimento"],
            convenio_id=int(linha["convenio_id"]),
            ativo=bool(linha["ativo"]),
            criado_em=linha["criado_em"],
            convenio_nome=str(linha.get("convenio_nome", "")),
        )

    def listar(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        apenas_ativos: bool = False,
    ) -> list[Paciente]:
        clausula = "WHERE p.ativo = TRUE" if apenas_ativos else ""
        with conexao.cursor() as cursor:
            cursor.execute(
                f"""
                SELECT
                    p.id,
                    p.nome,
                    p.cpf,
                    p.telefone,
                    p.email,
                    p.data_nascimento,
                    p.convenio_id,
                    p.ativo,
                    p.criado_em,
                    c.nome AS convenio_nome
                FROM pacientes p
                JOIN convenios c ON c.id = p.convenio_id
                {clausula}
                ORDER BY p.nome ASC
                """
            )
            return [self._mapear(linha) for linha in cursor.fetchall()]

    def buscar_por_id(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        paciente_id: int,
    ) -> Paciente | None:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    p.id,
                    p.nome,
                    p.cpf,
                    p.telefone,
                    p.email,
                    p.data_nascimento,
                    p.convenio_id,
                    p.ativo,
                    p.criado_em,
                    c.nome AS convenio_nome
                FROM pacientes p
                JOIN convenios c ON c.id = p.convenio_id
                WHERE p.id = %s
                """,
                (paciente_id,),
            )
            linha = cursor.fetchone()
        return self._mapear(linha) if linha else None

    def criar(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        nome: str,
        cpf: str,
        telefone: str,
        email: str,
        data_nascimento: date | None,
        convenio_id: int,
    ) -> Paciente:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO pacientes (nome, cpf, telefone, email, data_nascimento, convenio_id)
                VALUES (%s, %s, %s, %s, %s, %s)
                RETURNING id
                """,
                (nome, cpf, telefone, email, data_nascimento, convenio_id),
            )
            novo_id = int(cursor.fetchone()["id"])
        paciente = self.buscar_por_id(conexao, novo_id)
        return paciente

    def atualizar(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        paciente_id: int,
        nome: str,
        cpf: str,
        telefone: str,
        email: str,
        data_nascimento: date | None,
        convenio_id: int,
    ) -> Paciente | None:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                UPDATE pacientes
                SET nome = %s,
                    cpf = %s,
                    telefone = %s,
                    email = %s,
                    data_nascimento = %s,
                    convenio_id = %s
                WHERE id = %s
                RETURNING id
                """,
                (nome, cpf, telefone, email, data_nascimento, convenio_id, paciente_id),
            )
            linha = cursor.fetchone()
        return self.buscar_por_id(conexao, int(linha["id"])) if linha else None

    def alterar_status(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        paciente_id: int,
        ativo: bool,
    ) -> Paciente | None:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                UPDATE pacientes
                SET ativo = %s
                WHERE id = %s
                RETURNING id
                """,
                (ativo, paciente_id),
            )
            linha = cursor.fetchone()
        return self.buscar_por_id(conexao, int(linha["id"])) if linha else None


class ProfissionalRepository:
    @staticmethod
    def _mapear(linha: dict[str, Any]) -> Profissional:
        return Profissional(
            id=int(linha["id"]),
            nome=str(linha["nome"]),
            registro_conselho=str(linha["registro_conselho"]),
            especialidade=str(linha["especialidade"]),
            ativo=bool(linha["ativo"]),
            criado_em=linha["criado_em"],
        )

    def listar(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        apenas_ativos: bool = False,
    ) -> list[Profissional]:
        clausula = "WHERE ativo = TRUE" if apenas_ativos else ""
        with conexao.cursor() as cursor:
            cursor.execute(
                f"""
                SELECT id, nome, registro_conselho, especialidade, ativo, criado_em
                FROM profissionais
                {clausula}
                ORDER BY nome ASC
                """
            )
            return [self._mapear(linha) for linha in cursor.fetchall()]

    def buscar_por_id(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        profissional_id: int,
    ) -> Profissional | None:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, nome, registro_conselho, especialidade, ativo, criado_em
                FROM profissionais
                WHERE id = %s
                """,
                (profissional_id,),
            )
            linha = cursor.fetchone()
        return self._mapear(linha) if linha else None

    def criar(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        nome: str,
        registro_conselho: str,
        especialidade: str,
    ) -> Profissional:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO profissionais (nome, registro_conselho, especialidade)
                VALUES (%s, %s, %s)
                RETURNING id, nome, registro_conselho, especialidade, ativo, criado_em
                """,
                (nome, registro_conselho, especialidade),
            )
            return self._mapear(cursor.fetchone())

    def atualizar(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        profissional_id: int,
        nome: str,
        registro_conselho: str,
        especialidade: str,
    ) -> Profissional | None:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                UPDATE profissionais
                SET nome = %s, registro_conselho = %s, especialidade = %s
                WHERE id = %s
                RETURNING id, nome, registro_conselho, especialidade, ativo, criado_em
                """,
                (nome, registro_conselho, especialidade, profissional_id),
            )
            linha = cursor.fetchone()
        return self._mapear(linha) if linha else None

    def alterar_status(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        profissional_id: int,
        ativo: bool,
    ) -> Profissional | None:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                UPDATE profissionais
                SET ativo = %s
                WHERE id = %s
                RETURNING id, nome, registro_conselho, especialidade, ativo, criado_em
                """,
                (ativo, profissional_id),
            )
            linha = cursor.fetchone()
        return self._mapear(linha) if linha else None


class FornecedorRepository:
    @staticmethod
    def _mapear(linha: dict[str, Any]) -> Fornecedor:
        return Fornecedor(
            id=int(linha["id"]),
            razao_social=str(linha["razao_social"]),
            cnpj=str(linha["cnpj"]),
            telefone=str(linha["telefone"]),
            email=str(linha["email"]),
            ativo=bool(linha["ativo"]),
            criado_em=linha["criado_em"],
        )

    def listar(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        apenas_ativos: bool = False,
    ) -> list[Fornecedor]:
        clausula = "WHERE ativo = TRUE" if apenas_ativos else ""
        with conexao.cursor() as cursor:
            cursor.execute(
                f"""
                SELECT id, razao_social, cnpj, telefone, email, ativo, criado_em
                FROM fornecedores
                {clausula}
                ORDER BY razao_social ASC
                """
            )
            return [self._mapear(linha) for linha in cursor.fetchall()]

    def buscar_por_id(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        fornecedor_id: int,
    ) -> Fornecedor | None:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, razao_social, cnpj, telefone, email, ativo, criado_em
                FROM fornecedores
                WHERE id = %s
                """,
                (fornecedor_id,),
            )
            linha = cursor.fetchone()
        return self._mapear(linha) if linha else None

    def criar(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        razao_social: str,
        cnpj: str,
        telefone: str,
        email: str,
    ) -> Fornecedor:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO fornecedores (razao_social, cnpj, telefone, email)
                VALUES (%s, %s, %s, %s)
                RETURNING id, razao_social, cnpj, telefone, email, ativo, criado_em
                """,
                (razao_social, cnpj, telefone, email),
            )
            return self._mapear(cursor.fetchone())

    def atualizar(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        fornecedor_id: int,
        razao_social: str,
        cnpj: str,
        telefone: str,
        email: str,
    ) -> Fornecedor | None:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                UPDATE fornecedores
                SET razao_social = %s, cnpj = %s, telefone = %s, email = %s
                WHERE id = %s
                RETURNING id, razao_social, cnpj, telefone, email, ativo, criado_em
                """,
                (razao_social, cnpj, telefone, email, fornecedor_id),
            )
            linha = cursor.fetchone()
        return self._mapear(linha) if linha else None

    def alterar_status(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        fornecedor_id: int,
        ativo: bool,
    ) -> Fornecedor | None:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                UPDATE fornecedores
                SET ativo = %s
                WHERE id = %s
                RETURNING id, razao_social, cnpj, telefone, email, ativo, criado_em
                """,
                (ativo, fornecedor_id),
            )
            linha = cursor.fetchone()
        return self._mapear(linha) if linha else None


class ProdutoRepository:
    @staticmethod
    def _mapear(linha: dict[str, Any]) -> Produto:
        return Produto(
            id=int(linha["id"]),
            sku=str(linha["sku"]),
            nome=str(linha["nome"]),
            tipo=TipoProduto(linha["tipo"]),
            categoria_id=int(linha["categoria_id"]),
            unidade=str(linha["unidade"]),
            preco_custo=Decimal(linha["preco_custo"]),
            preco_venda=Decimal(linha["preco_venda"]),
            estoque_atual=int(linha["estoque_atual"]),
            estoque_minimo=int(linha["estoque_minimo"]),
            localizacao=str(linha["localizacao"]),
            ativo=bool(linha["ativo"]),
            criado_em=linha["criado_em"],
            categoria_nome=str(linha.get("categoria_nome", "")),
        )

    def listar(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        tipo: TipoProduto | None = None,
        apenas_ativos: bool = False,
    ) -> list[Produto]:
        filtros: list[str] = []
        parametros: list[Any] = []
        if tipo is not None:
            filtros.append("p.tipo = %s")
            parametros.append(tipo.value)
        if apenas_ativos:
            filtros.append("p.ativo = TRUE")
        clausula = f"WHERE {' AND '.join(filtros)}" if filtros else ""
        with conexao.cursor() as cursor:
            cursor.execute(
                f"""
                SELECT
                    p.id,
                    p.sku,
                    p.nome,
                    p.tipo,
                    p.categoria_id,
                    p.unidade,
                    p.preco_custo,
                    p.preco_venda,
                    p.estoque_atual,
                    p.estoque_minimo,
                    p.localizacao,
                    p.ativo,
                    p.criado_em,
                    c.nome AS categoria_nome
                FROM produtos p
                JOIN categorias c ON c.id = p.categoria_id
                {clausula}
                ORDER BY p.nome ASC
                """,
                parametros,
            )
            return [self._mapear(linha) for linha in cursor.fetchall()]

    def listar_abaixo_do_minimo(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
    ) -> list[Produto]:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    p.id,
                    p.sku,
                    p.nome,
                    p.tipo,
                    p.categoria_id,
                    p.unidade,
                    p.preco_custo,
                    p.preco_venda,
                    p.estoque_atual,
                    p.estoque_minimo,
                    p.localizacao,
                    p.ativo,
                    p.criado_em,
                    c.nome AS categoria_nome
                FROM produtos p
                JOIN categorias c ON c.id = p.categoria_id
                WHERE p.ativo = TRUE AND p.estoque_atual <= p.estoque_minimo
                ORDER BY p.estoque_atual ASC, p.nome ASC
                """
            )
            return [self._mapear(linha) for linha in cursor.fetchall()]

    def buscar_por_id(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        produto_id: int,
    ) -> Produto | None:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    p.id,
                    p.sku,
                    p.nome,
                    p.tipo,
                    p.categoria_id,
                    p.unidade,
                    p.preco_custo,
                    p.preco_venda,
                    p.estoque_atual,
                    p.estoque_minimo,
                    p.localizacao,
                    p.ativo,
                    p.criado_em,
                    c.nome AS categoria_nome
                FROM produtos p
                JOIN categorias c ON c.id = p.categoria_id
                WHERE p.id = %s
                """,
                (produto_id,),
            )
            linha = cursor.fetchone()
        return self._mapear(linha) if linha else None

    def buscar_por_id_com_trava(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        produto_id: int,
    ) -> Produto | None:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    p.id,
                    p.sku,
                    p.nome,
                    p.tipo,
                    p.categoria_id,
                    p.unidade,
                    p.preco_custo,
                    p.preco_venda,
                    p.estoque_atual,
                    p.estoque_minimo,
                    p.localizacao,
                    p.ativo,
                    p.criado_em,
                    c.nome AS categoria_nome
                FROM produtos p
                JOIN categorias c ON c.id = p.categoria_id
                WHERE p.id = %s
                FOR UPDATE OF p
                """,
                (produto_id,),
            )
            linha = cursor.fetchone()
        return self._mapear(linha) if linha else None

    def criar(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        sku: str,
        nome: str,
        tipo: TipoProduto,
        categoria_id: int,
        unidade: str,
        preco_custo: Decimal,
        preco_venda: Decimal,
        estoque_minimo: int,
        localizacao: str,
    ) -> Produto:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO produtos (
                    sku,
                    nome,
                    tipo,
                    categoria_id,
                    unidade,
                    preco_custo,
                    preco_venda,
                    estoque_minimo,
                    localizacao
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
                """,
                (
                    sku,
                    nome,
                    tipo.value,
                    categoria_id,
                    unidade,
                    preco_custo,
                    preco_venda,
                    estoque_minimo,
                    localizacao,
                ),
            )
            novo_id = int(cursor.fetchone()["id"])
        return self.buscar_por_id(conexao, novo_id)

    def atualizar(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        produto_id: int,
        sku: str,
        nome: str,
        tipo: TipoProduto,
        categoria_id: int,
        unidade: str,
        preco_custo: Decimal,
        preco_venda: Decimal,
        estoque_minimo: int,
        localizacao: str,
    ) -> Produto | None:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                UPDATE produtos
                SET sku = %s,
                    nome = %s,
                    tipo = %s,
                    categoria_id = %s,
                    unidade = %s,
                    preco_custo = %s,
                    preco_venda = %s,
                    estoque_minimo = %s,
                    localizacao = %s
                WHERE id = %s
                RETURNING id
                """,
                (
                    sku,
                    nome,
                    tipo.value,
                    categoria_id,
                    unidade,
                    preco_custo,
                    preco_venda,
                    estoque_minimo,
                    localizacao,
                    produto_id,
                ),
            )
            linha = cursor.fetchone()
        return self.buscar_por_id(conexao, int(linha["id"])) if linha else None

    def atualizar_estoque(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        produto_id: int,
        novo_estoque: int,
        novo_preco_custo: Decimal | None = None,
    ) -> None:
        with conexao.cursor() as cursor:
            if novo_preco_custo is not None:
                cursor.execute(
                    """
                    UPDATE produtos
                    SET estoque_atual = %s, preco_custo = %s
                    WHERE id = %s
                    """,
                    (novo_estoque, novo_preco_custo, produto_id),
                )
            else:
                cursor.execute(
                    """
                    UPDATE produtos
                    SET estoque_atual = %s
                    WHERE id = %s
                    """,
                    (novo_estoque, produto_id),
                )

    def alterar_status(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        produto_id: int,
        ativo: bool,
    ) -> Produto | None:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                UPDATE produtos
                SET ativo = %s
                WHERE id = %s
                RETURNING id
                """,
                (ativo, produto_id),
            )
            linha = cursor.fetchone()
        return self.buscar_por_id(conexao, int(linha["id"])) if linha else None


class ServicoRepository:
    @staticmethod
    def _mapear(linha: dict[str, Any]) -> Servico:
        return Servico(
            id=int(linha["id"]),
            nome=str(linha["nome"]),
            categoria_id=int(linha["categoria_id"]),
            valor_padrao=Decimal(linha["valor_padrao"]),
            duracao_minutos=int(linha["duracao_minutos"]),
            ativo=bool(linha["ativo"]),
            criado_em=linha["criado_em"],
            categoria_nome=str(linha.get("categoria_nome", "")),
        )

    def listar(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        apenas_ativos: bool = False,
    ) -> list[Servico]:
        clausula = "WHERE s.ativo = TRUE" if apenas_ativos else ""
        with conexao.cursor() as cursor:
            cursor.execute(
                f"""
                SELECT
                    s.id,
                    s.nome,
                    s.categoria_id,
                    s.valor_padrao,
                    s.duracao_minutos,
                    s.ativo,
                    s.criado_em,
                    c.nome AS categoria_nome
                FROM servicos s
                JOIN categorias c ON c.id = s.categoria_id
                {clausula}
                ORDER BY s.nome ASC
                """
            )
            return [self._mapear(linha) for linha in cursor.fetchall()]

    def buscar_por_id(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        servico_id: int,
    ) -> Servico | None:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    s.id,
                    s.nome,
                    s.categoria_id,
                    s.valor_padrao,
                    s.duracao_minutos,
                    s.ativo,
                    s.criado_em,
                    c.nome AS categoria_nome
                FROM servicos s
                JOIN categorias c ON c.id = s.categoria_id
                WHERE s.id = %s
                """,
                (servico_id,),
            )
            linha = cursor.fetchone()
        return self._mapear(linha) if linha else None

    def criar(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        nome: str,
        categoria_id: int,
        valor_padrao: Decimal,
        duracao_minutos: int,
    ) -> Servico:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO servicos (nome, categoria_id, valor_padrao, duracao_minutos)
                VALUES (%s, %s, %s, %s)
                RETURNING id
                """,
                (nome, categoria_id, valor_padrao, duracao_minutos),
            )
            novo_id = int(cursor.fetchone()["id"])
        return self.buscar_por_id(conexao, novo_id)

    def atualizar(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        servico_id: int,
        nome: str,
        categoria_id: int,
        valor_padrao: Decimal,
        duracao_minutos: int,
    ) -> Servico | None:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                UPDATE servicos
                SET nome = %s,
                    categoria_id = %s,
                    valor_padrao = %s,
                    duracao_minutos = %s
                WHERE id = %s
                RETURNING id
                """,
                (nome, categoria_id, valor_padrao, duracao_minutos, servico_id),
            )
            linha = cursor.fetchone()
        return self.buscar_por_id(conexao, int(linha["id"])) if linha else None

    def alterar_status(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        servico_id: int,
        ativo: bool,
    ) -> Servico | None:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                UPDATE servicos
                SET ativo = %s
                WHERE id = %s
                RETURNING id
                """,
                (ativo, servico_id),
            )
            linha = cursor.fetchone()
        return self.buscar_por_id(conexao, int(linha["id"])) if linha else None
