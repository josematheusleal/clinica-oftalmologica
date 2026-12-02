from typing import Any

import psycopg

from src.core.enums import PerfilUsuario
from src.domain.models import Usuario


class UsuarioRepository:
    @staticmethod
    def _mapear(linha: dict[str, Any]) -> Usuario:
        return Usuario(
            id=int(linha["id"]),
            email=str(linha["email"]),
            nome=str(linha["nome"]),
            perfil=PerfilUsuario(linha["perfil"]),
            ativo=bool(linha["ativo"]),
            criado_em=linha["criado_em"],
        )

    def buscar_por_id(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        usuario_id: int,
    ) -> Usuario | None:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, email, nome, perfil, ativo, criado_em
                FROM usuarios
                WHERE id = %s
                """,
                (usuario_id,),
            )
            linha = cursor.fetchone()
        return self._mapear(linha) if linha else None

    def buscar_por_email(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        email: str,
    ) -> Usuario | None:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, email, nome, perfil, ativo, criado_em
                FROM usuarios
                WHERE LOWER(email) = LOWER(%s)
                """,
                (email.strip(),),
            )
            linha = cursor.fetchone()
        return self._mapear(linha) if linha else None

    def listar_todos(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
    ) -> list[Usuario]:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, email, nome, perfil, ativo, criado_em
                FROM usuarios
                ORDER BY nome ASC
                """
            )
            return [self._mapear(linha) for linha in cursor.fetchall()]

    def criar(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        email: str,
        nome: str,
        perfil: PerfilUsuario,
    ) -> Usuario:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO usuarios (email, nome, perfil)
                VALUES (%s, %s, %s)
                RETURNING id, email, nome, perfil, ativo, criado_em
                """,
                (email.strip().lower(), nome.strip(), perfil.value),
            )
            linha = cursor.fetchone()
        return self._mapear(linha)

    def atualizar_nome(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        usuario_id: int,
        nome: str,
    ) -> Usuario | None:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                UPDATE usuarios
                SET nome = %s
                WHERE id = %s
                RETURNING id, email, nome, perfil, ativo, criado_em
                """,
                (nome.strip(), usuario_id),
            )
            linha = cursor.fetchone()
        return self._mapear(linha) if linha else None

    def atualizar_perfil(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        usuario_id: int,
        perfil: PerfilUsuario,
    ) -> Usuario | None:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                UPDATE usuarios
                SET perfil = %s
                WHERE id = %s
                RETURNING id, email, nome, perfil, ativo, criado_em
                """,
                (perfil.value, usuario_id),
            )
            linha = cursor.fetchone()
        return self._mapear(linha) if linha else None

    def atualizar_status(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        usuario_id: int,
        ativo: bool,
    ) -> Usuario | None:
        with conexao.cursor() as cursor:
            cursor.execute(
                """
                UPDATE usuarios
                SET ativo = %s
                WHERE id = %s
                RETURNING id, email, nome, perfil, ativo, criado_em
                """,
                (ativo, usuario_id),
            )
            linha = cursor.fetchone()
        return self._mapear(linha) if linha else None
