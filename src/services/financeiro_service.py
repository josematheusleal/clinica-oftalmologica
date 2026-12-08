from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

import psycopg

from src.core.constants import QUANTIZACAO_MONETARIA, ZERO_DECIMAL
from src.core.database import GerenciadorBanco
from src.core.enums import (
    CategoriaFinanceira,
    FormaPagamento,
    ModuloSistema,
    OrigemOperacao,
    StatusContaFinanceira,
    TipoContaFinanceira,
    TipoLancamentoCaixa,
)
from src.core.exceptions import (
    ErroEntidadeNaoEncontrada,
    ErroRegraNegocio,
    ErroValidacao,
)
from src.domain.models import ContaFinanceira, LancamentoCaixa, Usuario
from src.repositories.financeiro_repository import (
    ContaFinanceiraRepository,
    LancamentoCaixaRepository,
)
from src.services.auth_service import AuthService


@dataclass(frozen=True)
class ResumoFinanceiro:
    entradas_liquidas: Decimal
    saidas_liquidas: Decimal
    saldo_caixa: Decimal
    total_a_receber_aberto: Decimal
    total_a_pagar_aberto: Decimal


def _quantizar(valor: Decimal) -> Decimal:
    return Decimal(valor).quantize(QUANTIZACAO_MONETARIA, rounding=ROUND_HALF_UP)


class FinanceiroService:
    def __init__(
        self,
        banco: GerenciadorBanco,
        auth_service: AuthService,
        contas: ContaFinanceiraRepository | None = None,
        lancamentos: LancamentoCaixaRepository | None = None,
    ) -> None:
        self._banco = banco
        self._auth = auth_service
        self._contas = contas or ContaFinanceiraRepository()
        self._lancamentos = lancamentos or LancamentoCaixaRepository()

    def registrar_conta_na_transacao(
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
    ) -> ContaFinanceira | None:
        valor_quantizado = _quantizar(valor)
        if valor_quantizado <= ZERO_DECIMAL:
            return None
        descricao_limpa = descricao.strip()
        if not descricao_limpa:
            raise ErroValidacao("A descrição da conta financeira é obrigatória.")
        return self._contas.criar(
            conexao,
            tipo=tipo,
            descricao=descricao_limpa,
            categoria=categoria,
            valor=valor_quantizado,
            data_vencimento=data_vencimento,
            origem_tipo=origem_tipo,
            origem_id=origem_id,
            usuario_id=usuario_id,
            criado_em=criado_em,
        )

    def cancelar_ou_estornar_por_origem_na_transacao(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        origem_tipo: OrigemOperacao,
        origem_id: int,
        motivo: str,
        usuario_id: int,
        criado_em: datetime | None = None,
    ) -> None:
        contas = self._contas.buscar_por_origem(conexao, origem_tipo, origem_id)
        for conta in contas:
            if conta.status == StatusContaFinanceira.ABERTA:
                self._contas.cancelar(conexao, conta.id)
                continue
            if conta.status == StatusContaFinanceira.PAGA:
                lancamentos = self._lancamentos.buscar_por_conta(conexao, conta.id)
                for lancamento in lancamentos:
                    if lancamento.tipo not in (
                        TipoLancamentoCaixa.ENTRADA,
                        TipoLancamentoCaixa.SAIDA,
                    ):
                        continue
                    if self._lancamentos.possui_estorno(conexao, lancamento.id):
                        continue
                    tipo_estorno = (
                        TipoLancamentoCaixa.ESTORNO_ENTRADA
                        if lancamento.tipo == TipoLancamentoCaixa.ENTRADA
                        else TipoLancamentoCaixa.ESTORNO_SAIDA
                    )
                    self._lancamentos.criar(
                        conexao,
                        tipo=tipo_estorno,
                        valor=lancamento.valor,
                        forma_pagamento=lancamento.forma_pagamento,
                        descricao=f"Estorno: {motivo}",
                        usuario_id=usuario_id,
                        conta_id=conta.id,
                        lancamento_estornado_id=lancamento.id,
                        criado_em=criado_em,
                    )

    def listar_contas(
        self,
        usuario: Usuario,
        tipo: TipoContaFinanceira | None = None,
        status: StatusContaFinanceira | None = None,
        limite: int = 200,
    ) -> list[ContaFinanceira]:
        self._auth.verificar_acesso(usuario, ModuloSistema.FINANCEIRO)
        with self._banco.consulta() as conexao:
            return self._contas.listar(conexao, tipo=tipo, status=status, limite=limite)

    def criar_conta_manual(
        self,
        usuario: Usuario,
        tipo: TipoContaFinanceira,
        descricao: str,
        categoria: CategoriaFinanceira,
        valor: Decimal,
        data_vencimento: date,
        criado_em: datetime | None = None,
    ) -> ContaFinanceira:
        self._auth.verificar_acesso(usuario, ModuloSistema.FINANCEIRO)
        valor_quantizado = _quantizar(valor)
        if valor_quantizado <= ZERO_DECIMAL:
            raise ErroValidacao("O valor da conta financeira deve ser maior que zero.")
        with self._banco.transacao() as conexao:
            conta = self.registrar_conta_na_transacao(
                conexao,
                tipo=tipo,
                descricao=descricao,
                categoria=categoria,
                valor=valor_quantizado,
                data_vencimento=data_vencimento,
                origem_tipo=OrigemOperacao.MANUAL,
                origem_id=None,
                usuario_id=usuario.id,
                criado_em=criado_em,
            )
            return conta

    def quitar_conta(
        self,
        usuario: Usuario,
        conta_id: int,
        forma_pagamento: FormaPagamento,
        quitada_em: datetime | None = None,
    ) -> tuple[ContaFinanceira, LancamentoCaixa]:
        self._auth.verificar_acesso(usuario, ModuloSistema.FINANCEIRO)
        with self._banco.transacao() as conexao:
            conta = self._contas.buscar_por_id_com_trava(conexao, conta_id)
            if not conta:
                raise ErroEntidadeNaoEncontrada("Conta financeira não encontrada.")
            if conta.status != StatusContaFinanceira.ABERTA:
                raise ErroRegraNegocio(
                    f"Não é possível quitar uma conta com status {conta.status.value}."
                )
            conta_paga = self._contas.marcar_como_paga(
                conexao, conta.id, quitada_em=quitada_em
            )
            tipo_lancamento = (
                TipoLancamentoCaixa.ENTRADA
                if conta.tipo == TipoContaFinanceira.RECEBER
                else TipoLancamentoCaixa.SAIDA
            )
            lancamento = self._lancamentos.criar(
                conexao,
                tipo=tipo_lancamento,
                valor=conta.valor,
                forma_pagamento=forma_pagamento,
                descricao=f"Quitação conta #{conta.id} - {conta.descricao}",
                usuario_id=usuario.id,
                conta_id=conta.id,
                criado_em=quitada_em,
            )
            return conta_paga, lancamento

    def cancelar_conta_manual(
        self,
        usuario: Usuario,
        conta_id: int,
    ) -> ContaFinanceira:
        self._auth.verificar_acesso(usuario, ModuloSistema.FINANCEIRO)
        with self._banco.transacao() as conexao:
            conta = self._contas.buscar_por_id_com_trava(conexao, conta_id)
            if not conta:
                raise ErroEntidadeNaoEncontrada("Conta financeira não encontrada.")
            if conta.origem_tipo != OrigemOperacao.MANUAL:
                raise ErroRegraNegocio(
                    "Contas geradas por outros módulos devem ser estornadas no módulo de origem."
                )
            if conta.status != StatusContaFinanceira.ABERTA:
                raise ErroRegraNegocio("Somente contas em aberto podem ser canceladas.")
            return self._contas.cancelar(conexao, conta.id)

    def listar_lancamentos_caixa(
        self,
        usuario: Usuario,
        tipo: TipoLancamentoCaixa | None = None,
        limite: int = 200,
    ) -> list[LancamentoCaixa]:
        self._auth.verificar_acesso(usuario, ModuloSistema.FINANCEIRO)
        with self._banco.consulta() as conexao:
            return self._lancamentos.listar(conexao, tipo=tipo, limite=limite)

    def estornar_lancamento(
        self,
        usuario: Usuario,
        lancamento_id: int,
        motivo: str,
    ) -> LancamentoCaixa:
        self._auth.verificar_acesso(usuario, ModuloSistema.FINANCEIRO)
        motivo_limpo = motivo.strip()
        if not motivo_limpo:
            raise ErroValidacao("O motivo do estorno é obrigatório.")
        with self._banco.transacao() as conexao:
            original = self._lancamentos.buscar_por_id(conexao, lancamento_id)
            if not original:
                raise ErroEntidadeNaoEncontrada("Lançamento de caixa não encontrado.")
            if original.tipo not in (
                TipoLancamentoCaixa.ENTRADA,
                TipoLancamentoCaixa.SAIDA,
            ):
                raise ErroRegraNegocio("Não é possível estornar um lançamento de estorno.")
            if self._lancamentos.possui_estorno(conexao, original.id):
                raise ErroRegraNegocio("Este lançamento já foi estornado.")
            tipo_estorno = (
                TipoLancamentoCaixa.ESTORNO_ENTRADA
                if original.tipo == TipoLancamentoCaixa.ENTRADA
                else TipoLancamentoCaixa.ESTORNO_SAIDA
            )
            return self._lancamentos.criar(
                conexao,
                tipo=tipo_estorno,
                valor=original.valor,
                forma_pagamento=original.forma_pagamento,
                descricao=f"Estorno lançamento #{original.id} - {motivo_limpo}",
                usuario_id=usuario.id,
                conta_id=original.conta_id,
                lancamento_estornado_id=original.id,
            )

    def obter_resumo(self, usuario: Usuario) -> ResumoFinanceiro:
        self._auth.verificar_acesso(usuario, ModuloSistema.FINANCEIRO)
        with self._banco.consulta() as conexao:
            entradas, saidas = self._lancamentos.calcular_totais(conexao)
            receber_aberto, pagar_aberto = self._contas.somar_abertas_por_tipo(conexao)
        return ResumoFinanceiro(
            entradas_liquidas=entradas,
            saidas_liquidas=saidas,
            saldo_caixa=entradas - saidas,
            total_a_receber_aberto=receber_aberto,
            total_a_pagar_aberto=pagar_aberto,
        )
