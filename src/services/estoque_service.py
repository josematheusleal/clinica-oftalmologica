from datetime import datetime
from decimal import Decimal
from typing import Any

import psycopg

from src.core.database import GerenciadorBanco
from src.core.enums import (
    ModuloSistema,
    OrigemOperacao,
    TipoMovimentacaoEstoque,
)
from src.core.exceptions import (
    ErroEntidadeNaoEncontrada,
    ErroEstoqueInsuficiente,
    ErroRegraNegocio,
    ErroValidacao,
)
from src.domain.models import MovimentacaoEstoque, Produto, Usuario
from src.repositories.cadastro_repository import ProdutoRepository
from src.repositories.estoque_repository import MovimentacaoEstoqueRepository
from src.services.auth_service import AuthService

TIPOS_AJUSTE_VALIDOS: frozenset[TipoMovimentacaoEstoque] = frozenset(
    {
        TipoMovimentacaoEstoque.AJUSTE_ENTRADA,
        TipoMovimentacaoEstoque.AJUSTE_SAIDA,
    }
)


class EstoqueService:
    def __init__(
        self,
        banco: GerenciadorBanco,
        auth_service: AuthService,
        produtos: ProdutoRepository | None = None,
        movimentacoes: MovimentacaoEstoqueRepository | None = None,
    ) -> None:
        self._banco = banco
        self._auth = auth_service
        self._produtos = produtos or ProdutoRepository()
        self._movimentacoes = movimentacoes or MovimentacaoEstoqueRepository()

    def registrar_entrada_na_transacao(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        produto_id: int,
        quantidade: int,
        tipo: TipoMovimentacaoEstoque,
        origem_tipo: OrigemOperacao,
        origem_id: int | None,
        motivo: str,
        usuario_id: int,
        novo_preco_custo: Decimal | None = None,
        permitir_inativo: bool = False,
        criado_em: datetime | None = None,
    ) -> MovimentacaoEstoque:
        if quantidade <= 0:
            raise ErroValidacao("A quantidade de entrada deve ser maior que zero.")
        produto = self._produtos.buscar_por_id_com_trava(conexao, produto_id)
        if not produto:
            raise ErroEntidadeNaoEncontrada("Produto não encontrado.")
        if not produto.ativo and not permitir_inativo:
            raise ErroRegraNegocio(f"O produto '{produto.nome}' está inativo.")

        saldo_anterior = produto.estoque_atual
        saldo_posterior = saldo_anterior + quantidade
        self._produtos.atualizar_estoque(
            conexao,
            produto_id=produto.id,
            novo_estoque=saldo_posterior,
            novo_preco_custo=novo_preco_custo,
        )
        return self._movimentacoes.registrar(
            conexao,
            produto_id=produto.id,
            tipo=tipo,
            quantidade=quantidade,
            saldo_anterior=saldo_anterior,
            saldo_posterior=saldo_posterior,
            origem_tipo=origem_tipo,
            origem_id=origem_id,
            motivo=motivo.strip(),
            usuario_id=usuario_id,
            criado_em=criado_em,
        )

    def registrar_saida_na_transacao(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        produto_id: int,
        quantidade: int,
        tipo: TipoMovimentacaoEstoque,
        origem_tipo: OrigemOperacao,
        origem_id: int | None,
        motivo: str,
        usuario_id: int,
        criado_em: datetime | None = None,
    ) -> MovimentacaoEstoque:
        if quantidade <= 0:
            raise ErroValidacao("A quantidade de saída deve ser maior que zero.")
        produto = self._produtos.buscar_por_id_com_trava(conexao, produto_id)
        if not produto:
            raise ErroEntidadeNaoEncontrada("Produto não encontrado.")
        if not produto.ativo:
            raise ErroRegraNegocio(f"O produto '{produto.nome}' está inativo.")
        if produto.estoque_atual < quantidade:
            raise ErroEstoqueInsuficiente(
                f"Estoque insuficiente para '{produto.nome}': "
                f"disponível {produto.estoque_atual}, solicitado {quantidade}."
            )

        saldo_anterior = produto.estoque_atual
        saldo_posterior = saldo_anterior - quantidade
        self._produtos.atualizar_estoque(
            conexao,
            produto_id=produto.id,
            novo_estoque=saldo_posterior,
        )
        return self._movimentacoes.registrar(
            conexao,
            produto_id=produto.id,
            tipo=tipo,
            quantidade=quantidade,
            saldo_anterior=saldo_anterior,
            saldo_posterior=saldo_posterior,
            origem_tipo=origem_tipo,
            origem_id=origem_id,
            motivo=motivo.strip(),
            usuario_id=usuario_id,
            criado_em=criado_em,
        )

    def listar_posicao(
        self,
        usuario: Usuario,
        apenas_ativos: bool = True,
    ) -> list[Produto]:
        self._auth.verificar_acesso(usuario, ModuloSistema.ESTOQUE)
        with self._banco.consulta() as conexao:
            return self._produtos.listar(conexao, apenas_ativos=apenas_ativos)

    def listar_abaixo_do_minimo(self, usuario: Usuario) -> list[Produto]:
        self._auth.verificar_acesso(usuario, ModuloSistema.ESTOQUE)
        with self._banco.consulta() as conexao:
            return self._produtos.listar_abaixo_do_minimo(conexao)

    def listar_movimentacoes(
        self,
        usuario: Usuario,
        produto_id: int | None = None,
        tipo: TipoMovimentacaoEstoque | None = None,
        limite: int = 200,
    ) -> list[MovimentacaoEstoque]:
        self._auth.verificar_acesso(usuario, ModuloSistema.ESTOQUE)
        with self._banco.consulta() as conexao:
            return self._movimentacoes.listar(
                conexao, produto_id=produto_id, tipo=tipo, limite=limite
            )

    def registrar_ajuste(
        self,
        usuario: Usuario,
        produto_id: int,
        tipo_ajuste: TipoMovimentacaoEstoque,
        quantidade: int,
        motivo: str,
    ) -> MovimentacaoEstoque:
        self._auth.verificar_acesso(usuario, ModuloSistema.ESTOQUE)
        if tipo_ajuste not in TIPOS_AJUSTE_VALIDOS:
            raise ErroValidacao("Tipo de ajuste inválido.")
        motivo_limpo = motivo.strip()
        if not motivo_limpo:
            raise ErroValidacao("O motivo do ajuste de inventário é obrigatório.")

        with self._banco.transacao() as conexao:
            if tipo_ajuste == TipoMovimentacaoEstoque.AJUSTE_ENTRADA:
                return self.registrar_entrada_na_transacao(
                    conexao,
                    produto_id=produto_id,
                    quantidade=quantidade,
                    tipo=tipo_ajuste,
                    origem_tipo=OrigemOperacao.AJUSTE,
                    origem_id=None,
                    motivo=motivo_limpo,
                    usuario_id=usuario.id,
                )
            return self.registrar_saida_na_transacao(
                conexao,
                produto_id=produto_id,
                quantidade=quantidade,
                tipo=tipo_ajuste,
                origem_tipo=OrigemOperacao.AJUSTE,
                origem_id=None,
                motivo=motivo_limpo,
                usuario_id=usuario.id,
            )
