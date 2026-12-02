from src.core.constants import PERMISSOES_MODULO
from src.core.database import GerenciadorBanco
from src.core.enums import ModuloSistema, PerfilUsuario
from src.core.exceptions import (
    ErroAcessoNegado,
    ErroEntidadeNaoEncontrada,
    ErroRegraNegocio,
    ErroValidacao,
)
from src.domain.models import Usuario
from src.repositories.usuario_repository import UsuarioRepository


class AuthService:
    def __init__(
        self,
        banco: GerenciadorBanco,
        usuario_repository: UsuarioRepository | None = None,
    ) -> None:
        self._banco = banco
        self._usuarios = usuario_repository or UsuarioRepository()

    def sincronizar_usuario_google(self, email: str, nome: str) -> Usuario:
        email_limpo = email.strip().lower()
        if not email_limpo or "@" not in email_limpo:
            raise ErroValidacao("E-mail da conta Google inválido.")
        nome_limpo = nome.strip() or email_limpo.split("@")[0]

        with self._banco.transacao() as conexao:
            existente = self._usuarios.buscar_por_email(conexao, email_limpo)
            if existente:
                if not existente.ativo:
                    raise ErroAcessoNegado("Usuário inativo. Contate o administrador.")
                if existente.nome != nome_limpo:
                    atualizado = self._usuarios.atualizar_nome(
                        conexao, existente.id, nome_limpo
                    )
                    if atualizado:
                        return atualizado
                return existente
            return self._usuarios.criar(
                conexao,
                email=email_limpo,
                nome=nome_limpo,
                perfil=PerfilUsuario.ADMIN,
            )

    @staticmethod
    def pode_acessar(usuario: Usuario, modulo: ModuloSistema) -> bool:
        if not usuario.ativo:
            return False
        permitidos = PERMISSOES_MODULO.get(usuario.perfil, frozenset())
        return modulo in permitidos

    def verificar_acesso(self, usuario: Usuario, modulo: ModuloSistema) -> None:
        if not self.pode_acessar(usuario, modulo):
            raise ErroAcessoNegado(
                f"Perfil {usuario.perfil.value} não possui acesso ao módulo {modulo.value}."
            )

    def listar_usuarios(self, solicitante: Usuario) -> list[Usuario]:
        self.verificar_acesso(solicitante, ModuloSistema.ADMINISTRACAO)
        with self._banco.consulta() as conexao:
            return self._usuarios.listar_todos(conexao)

    def alterar_perfil(
        self,
        solicitante: Usuario,
        usuario_id: int,
        novo_perfil: PerfilUsuario,
    ) -> Usuario:
        self.verificar_acesso(solicitante, ModuloSistema.ADMINISTRACAO)
        if solicitante.id == usuario_id and novo_perfil != PerfilUsuario.ADMIN:
            raise ErroRegraNegocio(
                "Não é permitido remover o próprio perfil de administrador."
            )
        with self._banco.transacao() as conexao:
            atualizado = self._usuarios.atualizar_perfil(
                conexao, usuario_id, novo_perfil
            )
            if not atualizado:
                raise ErroEntidadeNaoEncontrada("Usuário não encontrado.")
            return atualizado

    def alterar_status(
        self,
        solicitante: Usuario,
        usuario_id: int,
        ativo: bool,
    ) -> Usuario:
        self.verificar_acesso(solicitante, ModuloSistema.ADMINISTRACAO)
        if solicitante.id == usuario_id and not ativo:
            raise ErroRegraNegocio("Não é permitido inativar o próprio usuário.")
        with self._banco.transacao() as conexao:
            atualizado = self._usuarios.atualizar_status(conexao, usuario_id, ativo)
            if not atualizado:
                raise ErroEntidadeNaoEncontrada("Usuário não encontrado.")
            return atualizado
