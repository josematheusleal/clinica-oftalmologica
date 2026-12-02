from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

import psycopg

from src.core.constants import (
    FORMAS_PAGAMENTO_VENDA,
    NOME_APLICACAO,
    QUANTIZACAO_MONETARIA,
    ZERO_DECIMAL,
)
from src.core.database import GerenciadorBanco
from src.core.enums import (
    CategoriaFinanceira,
    FormaPagamento,
    ModuloSistema,
    OrigemOperacao,
    PerfilUsuario,
    StatusVenda,
    TipoContaFinanceira,
    TipoMovimentacaoEstoque,
)
from src.core.exceptions import (
    ErroAcessoNegado,
    ErroEntidadeNaoEncontrada,
    ErroRegraNegocio,
    ErroValidacao,
)
from src.domain.models import ItemVendaEntrada, Usuario, Venda
from src.repositories.cadastro_repository import (
    PacienteRepository,
    ProdutoRepository,
    ServicoRepository,
)
from src.repositories.venda_repository import VendaRepository
from src.services.auth_service import AuthService
from src.services.estoque_service import EstoqueService
from src.services.financeiro_service import FinanceiroService

PERFIS_ESCRITA_VENDA: frozenset[PerfilUsuario] = frozenset(
    {PerfilUsuario.ADMIN, PerfilUsuario.OPERACIONAL}
)


def _quantizar(valor: Decimal) -> Decimal:
    return Decimal(valor).quantize(QUANTIZACAO_MONETARIA, rounding=ROUND_HALF_UP)


def _formatar_reais(valor: Decimal) -> str:
    texto = f"{valor:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return f"R$ {texto}"


class VendaService:
    def __init__(
        self,
        banco: GerenciadorBanco,
        auth_service: AuthService,
        estoque_service: EstoqueService,
        financeiro_service: FinanceiroService,
        vendas: VendaRepository | None = None,
        pacientes: PacienteRepository | None = None,
        produtos: ProdutoRepository | None = None,
        servicos: ServicoRepository | None = None,
    ) -> None:
        self._banco = banco
        self._auth = auth_service
        self._estoque = estoque_service
        self._financeiro = financeiro_service
        self._vendas = vendas or VendaRepository()
        self._pacientes = pacientes or PacienteRepository()
        self._produtos = produtos or ProdutoRepository()
        self._servicos = servicos or ServicoRepository()

    def pode_operar(self, usuario: Usuario) -> bool:
        return usuario.ativo and usuario.perfil in PERFIS_ESCRITA_VENDA

    def _exigir_escrita(self, usuario: Usuario) -> None:
        self._auth.verificar_acesso(usuario, ModuloSistema.VENDAS)
        if not self.pode_operar(usuario):
            raise ErroAcessoNegado(
                "Seu perfil possui acesso somente leitura ao módulo de vendas."
            )

    def listar_vendas(
        self,
        usuario: Usuario,
        status: StatusVenda | None = None,
        limite: int = 200,
    ) -> list[Venda]:
        self._auth.verificar_acesso(usuario, ModuloSistema.VENDAS)
        with self._banco.consulta() as conexao:
            return self._vendas.listar(conexao, status=status, limite=limite)

    def buscar_venda(self, usuario: Usuario, venda_id: int) -> Venda:
        self._auth.verificar_acesso(usuario, ModuloSistema.VENDAS)
        with self._banco.consulta() as conexao:
            venda = self._vendas.buscar_por_id(conexao, venda_id)
            if not venda:
                raise ErroEntidadeNaoEncontrada("Venda não encontrada.")
            return venda

    def criar_venda(
        self,
        usuario: Usuario,
        paciente_id: int,
        forma_pagamento: FormaPagamento,
        itens: list[ItemVendaEntrada],
        desconto: Decimal = ZERO_DECIMAL,
        confirmar_imediatamente: bool = False,
        criado_em: datetime | None = None,
    ) -> Venda:
        self._exigir_escrita(usuario)
        if forma_pagamento not in FORMAS_PAGAMENTO_VENDA:
            raise ErroValidacao("Forma de pagamento inválida para vendas.")
        if not itens:
            raise ErroValidacao("Informe ao menos um item para a venda.")

        itens_calculados: list[tuple[int | None, int | None, int, Decimal, Decimal]] = []
        subtotal_geral = ZERO_DECIMAL
        for item in itens:
            tem_produto = item.produto_id is not None
            tem_servico = item.servico_id is not None
            if tem_produto == tem_servico:
                raise ErroValidacao(
                    "Cada item da venda deve informar exatamente um produto ou um serviço."
                )
            if item.quantidade <= 0:
                raise ErroValidacao("A quantidade do item deve ser maior que zero.")
            preco = _quantizar(item.preco_unitario)
            if preco < ZERO_DECIMAL:
                raise ErroValidacao("O preço unitário não pode ser negativo.")
            subtotal_item = _quantizar(preco * item.quantidade)
            itens_calculados.append(
                (item.produto_id, item.servico_id, item.quantidade, preco, subtotal_item)
            )
            subtotal_geral += subtotal_item

        desconto_quantizado = _quantizar(desconto)
        if desconto_quantizado < ZERO_DECIMAL or desconto_quantizado > subtotal_geral:
            raise ErroValidacao(
                "O desconto deve estar entre R$ 0,00 e o subtotal da venda."
            )
        valor_total = _quantizar(subtotal_geral - desconto_quantizado)

        with self._banco.transacao() as conexao:
            paciente = self._pacientes.buscar_por_id(conexao, paciente_id)
            if not paciente or not paciente.ativo:
                raise ErroValidacao("Paciente inválido ou inativo.")

            for produto_id, servico_id, _, _, _ in itens_calculados:
                if produto_id is not None:
                    produto = self._produtos.buscar_por_id(conexao, produto_id)
                    if not produto or not produto.ativo:
                        raise ErroValidacao(
                            "Todos os produtos da venda devem estar ativos."
                        )
                elif servico_id is not None:
                    servico = self._servicos.buscar_por_id(conexao, servico_id)
                    if not servico or not servico.ativo:
                        raise ErroValidacao(
                            "Todos os serviços da venda devem estar ativos."
                        )

            venda_id = self._vendas.criar(
                conexao,
                paciente_id=paciente_id,
                subtotal=subtotal_geral,
                desconto=desconto_quantizado,
                valor_total=valor_total,
                forma_pagamento=forma_pagamento,
                usuario_id=usuario.id,
                criado_em=criado_em,
            )
            for produto_id, servico_id, quantidade, preco, subtotal_item in itens_calculados:
                self._vendas.inserir_item(
                    conexao,
                    venda_id=venda_id,
                    produto_id=produto_id,
                    servico_id=servico_id,
                    quantidade=quantidade,
                    preco_unitario=preco,
                    subtotal=subtotal_item,
                )

            if confirmar_imediatamente:
                return self._confirmar_na_transacao(
                    conexao,
                    venda_id=venda_id,
                    usuario_id=usuario.id,
                    confirmada_em=criado_em,
                )

            return self._vendas.buscar_por_id(conexao, venda_id)

    def _confirmar_na_transacao(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        venda_id: int,
        usuario_id: int,
        confirmada_em: datetime | None = None,
    ) -> Venda:
        venda = self._vendas.buscar_por_id_com_trava(conexao, venda_id)
        if not venda:
            raise ErroEntidadeNaoEncontrada("Venda não encontrada.")
        if venda.status != StatusVenda.ORCAMENTO:
            raise ErroRegraNegocio(
                f"Não é possível confirmar uma venda com status {venda.status.value}."
            )

        for item in venda.itens:
            if item.produto_id is not None:
                self._estoque.registrar_saida_na_transacao(
                    conexao,
                    produto_id=item.produto_id,
                    quantidade=item.quantidade,
                    tipo=TipoMovimentacaoEstoque.SAIDA_VENDA,
                    origem_tipo=OrigemOperacao.VENDA,
                    origem_id=venda.id,
                    motivo=f"Venda #{venda.id}",
                    usuario_id=usuario_id,
                    criado_em=confirmada_em,
                )

        data_vencimento = confirmada_em.date() if confirmada_em else date.today()
        self._financeiro.registrar_conta_na_transacao(
            conexao,
            tipo=TipoContaFinanceira.RECEBER,
            descricao=f"Venda #{venda.id} — {venda.paciente_nome}",
            categoria=CategoriaFinanceira.VENDA_OPTICA,
            valor=venda.valor_total,
            data_vencimento=data_vencimento,
            origem_tipo=OrigemOperacao.VENDA,
            origem_id=venda.id,
            usuario_id=usuario_id,
            criado_em=confirmada_em,
        )

        return self._vendas.atualizar_status(
            conexao,
            venda.id,
            StatusVenda.CONFIRMADA,
            confirmada_em=confirmada_em,
        )

    def confirmar_venda(
        self,
        usuario: Usuario,
        venda_id: int,
        confirmada_em: datetime | None = None,
    ) -> Venda:
        self._exigir_escrita(usuario)
        with self._banco.transacao() as conexao:
            return self._confirmar_na_transacao(
                conexao,
                venda_id=venda_id,
                usuario_id=usuario.id,
                confirmada_em=confirmada_em,
            )

    def cancelar_ou_estornar_venda(
        self,
        usuario: Usuario,
        venda_id: int,
        motivo: str = "",
        estornada_em: datetime | None = None,
    ) -> Venda:
        self._exigir_escrita(usuario)
        with self._banco.transacao() as conexao:
            venda = self._vendas.buscar_por_id_com_trava(conexao, venda_id)
            if not venda:
                raise ErroEntidadeNaoEncontrada("Venda não encontrada.")
            if venda.status == StatusVenda.CANCELADA:
                raise ErroRegraNegocio("Esta venda já está cancelada.")

            if venda.status == StatusVenda.ORCAMENTO:
                return self._vendas.atualizar_status(
                    conexao, venda.id, StatusVenda.CANCELADA
                )

            motivo_limpo = motivo.strip()
            if not motivo_limpo:
                raise ErroValidacao(
                    "Informe o motivo para estornar uma venda confirmada."
                )

            for item in venda.itens:
                if item.produto_id is not None:
                    self._estoque.registrar_entrada_na_transacao(
                        conexao,
                        produto_id=item.produto_id,
                        quantidade=item.quantidade,
                        tipo=TipoMovimentacaoEstoque.ESTORNO,
                        origem_tipo=OrigemOperacao.VENDA,
                        origem_id=venda.id,
                        motivo=f"Estorno venda #{venda.id}: {motivo_limpo}",
                        usuario_id=usuario.id,
                        permitir_inativo=True,
                        criado_em=estornada_em,
                    )

            self._financeiro.cancelar_ou_estornar_por_origem_na_transacao(
                conexao,
                origem_tipo=OrigemOperacao.VENDA,
                origem_id=venda.id,
                motivo=f"Venda #{venda.id}: {motivo_limpo}",
                usuario_id=usuario.id,
                criado_em=estornada_em,
            )

            return self._vendas.atualizar_status(
                conexao, venda.id, StatusVenda.CANCELADA
            )

    @staticmethod
    def gerar_comprovante_texto(venda: Venda) -> str:
        data_referencia = venda.confirmada_em or venda.criado_em
        linhas = [
            f"{NOME_APLICACAO}",
            "=" * 54,
            f"COMPROVANTE DE VENDA #{venda.id}",
            f"Status: {venda.status.value}",
            f"Data/Hora: {data_referencia.strftime('%d/%m/%Y %H:%M')}",
            f"Paciente: {venda.paciente_nome}",
            f"Forma de pagamento: {venda.forma_pagamento.value}",
            f"Operador: {venda.usuario_nome}",
            "-" * 54,
            "ITENS:",
        ]
        for item in venda.itens:
            tipo_item = "Produto" if item.produto_id is not None else "Serviço"
            linhas.append(
                f" - [{tipo_item}] {item.descricao} | "
                f"{item.quantidade} x {_formatar_reais(item.preco_unitario)} = "
                f"{_formatar_reais(item.subtotal)}"
            )
        linhas.extend(
            [
                "-" * 54,
                f"Subtotal: {_formatar_reais(venda.subtotal)}",
                f"Desconto: {_formatar_reais(venda.desconto)}",
                f"TOTAL:    {_formatar_reais(venda.valor_total)}",
                "=" * 54,
            ]
        )
        return "\n".join(linhas)
