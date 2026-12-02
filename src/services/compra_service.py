from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP

from src.core.constants import QUANTIZACAO_MONETARIA, ZERO_DECIMAL
from src.core.database import GerenciadorBanco
from src.core.enums import (
    CategoriaFinanceira,
    ModuloSistema,
    OrigemOperacao,
    PerfilUsuario,
    StatusCompra,
    TipoContaFinanceira,
    TipoMovimentacaoEstoque,
)
from src.core.exceptions import (
    ErroAcessoNegado,
    ErroEntidadeNaoEncontrada,
    ErroRegraNegocio,
    ErroValidacao,
)
from src.domain.models import Compra, ItemCompraEntrada, Usuario
from src.repositories.cadastro_repository import FornecedorRepository, ProdutoRepository
from src.repositories.compra_repository import CompraRepository
from src.services.auth_service import AuthService
from src.services.estoque_service import EstoqueService
from src.services.financeiro_service import FinanceiroService

PERFIS_ESCRITA_COMPRA: frozenset[PerfilUsuario] = frozenset(
    {PerfilUsuario.ADMIN, PerfilUsuario.OPERACIONAL}
)


def _quantizar(valor: Decimal) -> Decimal:
    return Decimal(valor).quantize(QUANTIZACAO_MONETARIA, rounding=ROUND_HALF_UP)


class CompraService:
    def __init__(
        self,
        banco: GerenciadorBanco,
        auth_service: AuthService,
        estoque_service: EstoqueService,
        financeiro_service: FinanceiroService,
        compras: CompraRepository | None = None,
        fornecedores: FornecedorRepository | None = None,
        produtos: ProdutoRepository | None = None,
    ) -> None:
        self._banco = banco
        self._auth = auth_service
        self._estoque = estoque_service
        self._financeiro = financeiro_service
        self._compras = compras or CompraRepository()
        self._fornecedores = fornecedores or FornecedorRepository()
        self._produtos = produtos or ProdutoRepository()

    def pode_operar(self, usuario: Usuario) -> bool:
        return usuario.ativo and usuario.perfil in PERFIS_ESCRITA_COMPRA

    def _exigir_escrita(self, usuario: Usuario) -> None:
        self._auth.verificar_acesso(usuario, ModuloSistema.COMPRAS)
        if not self.pode_operar(usuario):
            raise ErroAcessoNegado(
                "Seu perfil possui acesso somente leitura ao módulo de compras."
            )

    def listar_compras(
        self,
        usuario: Usuario,
        status: StatusCompra | None = None,
        limite: int = 200,
    ) -> list[Compra]:
        self._auth.verificar_acesso(usuario, ModuloSistema.COMPRAS)
        with self._banco.consulta() as conexao:
            return self._compras.listar(conexao, status=status, limite=limite)

    def buscar_compra(self, usuario: Usuario, compra_id: int) -> Compra:
        self._auth.verificar_acesso(usuario, ModuloSistema.COMPRAS)
        with self._banco.consulta() as conexao:
            compra = self._compras.buscar_por_id(conexao, compra_id)
            if not compra:
                raise ErroEntidadeNaoEncontrada("Compra não encontrada.")
            return compra

    def criar_compra(
        self,
        usuario: Usuario,
        fornecedor_id: int,
        data_vencimento: date,
        itens: list[ItemCompraEntrada],
        observacao: str = "",
        criado_em: datetime | None = None,
    ) -> Compra:
        self._exigir_escrita(usuario)
        if not itens:
            raise ErroValidacao("Informe ao menos um item para o pedido de compra.")

        itens_calculados: list[tuple[int, int, Decimal, Decimal]] = []
        valor_total = ZERO_DECIMAL
        for item in itens:
            if item.quantidade <= 0:
                raise ErroValidacao("A quantidade do item deve ser maior que zero.")
            custo = _quantizar(item.custo_unitario)
            if custo < ZERO_DECIMAL:
                raise ErroValidacao("O custo unitário não pode ser negativo.")
            subtotal = _quantizar(custo * item.quantidade)
            itens_calculados.append((item.produto_id, item.quantidade, custo, subtotal))
            valor_total += subtotal

        with self._banco.transacao() as conexao:
            fornecedor = self._fornecedores.buscar_por_id(conexao, fornecedor_id)
            if not fornecedor or not fornecedor.ativo:
                raise ErroValidacao("Fornecedor inválido ou inativo.")

            for produto_id, _, _, _ in itens_calculados:
                produto = self._produtos.buscar_por_id(conexao, produto_id)
                if not produto or not produto.ativo:
                    raise ErroValidacao("Todos os produtos da compra devem estar ativos.")

            compra_id = self._compras.criar(
                conexao,
                fornecedor_id=fornecedor_id,
                valor_total=valor_total,
                data_vencimento=data_vencimento,
                observacao=observacao.strip(),
                usuario_id=usuario.id,
                criado_em=criado_em,
            )
            for produto_id, quantidade, custo, subtotal in itens_calculados:
                self._compras.inserir_item(
                    conexao, compra_id, produto_id, quantidade, custo, subtotal
                )
            return self._compras.buscar_por_id(conexao, compra_id)

    def receber_compra(
        self,
        usuario: Usuario,
        compra_id: int,
        recebida_em: datetime | None = None,
    ) -> Compra:
        self._exigir_escrita(usuario)
        with self._banco.transacao() as conexao:
            compra = self._compras.buscar_por_id_com_trava(conexao, compra_id)
            if not compra:
                raise ErroEntidadeNaoEncontrada("Compra não encontrada.")
            if compra.status != StatusCompra.PENDENTE:
                raise ErroRegraNegocio(
                    f"Não é possível receber uma compra com status {compra.status.value}."
                )

            for item in compra.itens:
                self._estoque.registrar_entrada_na_transacao(
                    conexao,
                    produto_id=item.produto_id,
                    quantidade=item.quantidade,
                    tipo=TipoMovimentacaoEstoque.ENTRADA_COMPRA,
                    origem_tipo=OrigemOperacao.COMPRA,
                    origem_id=compra.id,
                    motivo=f"Recebimento compra #{compra.id}",
                    usuario_id=usuario.id,
                    novo_preco_custo=item.custo_unitario,
                    criado_em=recebida_em,
                )

            self._financeiro.registrar_conta_na_transacao(
                conexao,
                tipo=TipoContaFinanceira.PAGAR,
                descricao=f"Compra #{compra.id} — {compra.fornecedor_nome}",
                categoria=CategoriaFinanceira.COMPRA_ESTOQUE,
                valor=compra.valor_total,
                data_vencimento=compra.data_vencimento,
                origem_tipo=OrigemOperacao.COMPRA,
                origem_id=compra.id,
                usuario_id=usuario.id,
                criado_em=recebida_em,
            )

            return self._compras.atualizar_status(
                conexao,
                compra.id,
                StatusCompra.RECEBIDA,
                recebida_em=recebida_em,
            )

    def cancelar_compra(self, usuario: Usuario, compra_id: int) -> Compra:
        self._exigir_escrita(usuario)
        with self._banco.transacao() as conexao:
            compra = self._compras.buscar_por_id_com_trava(conexao, compra_id)
            if not compra:
                raise ErroEntidadeNaoEncontrada("Compra não encontrada.")
            if compra.status != StatusCompra.PENDENTE:
                raise ErroRegraNegocio(
                    f"Não é possível cancelar uma compra com status {compra.status.value}."
                )
            return self._compras.atualizar_status(
                conexao, compra.id, StatusCompra.CANCELADA
            )
