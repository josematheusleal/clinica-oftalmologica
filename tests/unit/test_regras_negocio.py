from datetime import date, datetime, timezone
from decimal import Decimal

import pytest

from src.core.enums import (
    CategoriaFinanceira,
    FormaPagamento,
    ModuloSistema,
    TipoContaFinanceira,
)
from src.core.exceptions import (
    ErroAcessoNegado,
    ErroConflitoAgenda,
    ErroEstoqueInsuficiente,
    ErroRegraNegocio,
)
from src.domain.models import ItemCompraEntrada, ItemVendaEntrada
from src.services.atendimento_service import AtendimentoService
from tests.conftest import CenarioTeste


def test_controle_acesso_por_perfil(cenario: CenarioTeste) -> None:
    assert cenario.auth.pode_acessar(cenario.admin, ModuloSistema.ADMINISTRACAO)
    assert cenario.auth.pode_acessar(cenario.operacional, ModuloSistema.OPERACIONAL)
    assert not cenario.auth.pode_acessar(cenario.operacional, ModuloSistema.FINANCEIRO)
    assert not cenario.auth.pode_acessar(
        cenario.operacional, ModuloSistema.ADMINISTRACAO
    )
    assert cenario.auth.pode_acessar(
        cenario.financeiro_usuario, ModuloSistema.FINANCEIRO
    )
    assert not cenario.auth.pode_acessar(
        cenario.financeiro_usuario, ModuloSistema.OPERACIONAL
    )
    assert not cenario.auth.pode_acessar(
        cenario.financeiro_usuario, ModuloSistema.ESTOQUE
    )

    with pytest.raises(ErroAcessoNegado):
        cenario.compra.criar_compra(
            cenario.financeiro_usuario,
            fornecedor_id=cenario.fornecedor.id,
            data_vencimento=date.today(),
            itens=[
                ItemCompraEntrada(
                    produto_id=cenario.produto_optico.id,
                    quantidade=1,
                    custo_unitario=Decimal("100.00"),
                )
            ],
        )

    with pytest.raises(ErroAcessoNegado):
        cenario.venda.criar_venda(
            cenario.financeiro_usuario,
            paciente_id=cenario.paciente.id,
            forma_pagamento=FormaPagamento.PIX,
            itens=[
                ItemVendaEntrada(
                    produto_id=cenario.produto_optico.id,
                    quantidade=1,
                    preco_unitario=Decimal("300.00"),
                )
            ],
        )


def test_calculo_valor_cobrado_com_desconto_convenio() -> None:
    valor = AtendimentoService.calcular_valor_cobrado(
        Decimal("200.00"), Decimal("15.00")
    )
    assert valor == Decimal("170.00")


def test_nao_permite_vender_sem_estoque(cenario: CenarioTeste) -> None:
    with pytest.raises(ErroEstoqueInsuficiente):
        cenario.venda.criar_venda(
            cenario.operacional,
            paciente_id=cenario.paciente.id,
            forma_pagamento=FormaPagamento.PIX,
            itens=[
                ItemVendaEntrada(
                    produto_id=cenario.produto_optico.id,
                    quantidade=1,
                    preco_unitario=Decimal("300.00"),
                )
            ],
            confirmar_imediatamente=True,
        )


def test_nao_permite_receber_compra_cancelada(cenario: CenarioTeste) -> None:
    compra = cenario.compra.criar_compra(
        cenario.operacional,
        fornecedor_id=cenario.fornecedor.id,
        data_vencimento=date.today(),
        itens=[
            ItemCompraEntrada(
                produto_id=cenario.produto_optico.id,
                quantidade=3,
                custo_unitario=Decimal("100.00"),
            )
        ],
    )
    cenario.compra.cancelar_compra(cenario.operacional, compra.id)

    with pytest.raises(ErroRegraNegocio):
        cenario.compra.receber_compra(cenario.operacional, compra.id)


def test_nao_permite_agendar_profissional_em_horario_ocupado(
    cenario: CenarioTeste,
) -> None:
    inicio_1 = datetime(2026, 12, 10, 9, 0, tzinfo=timezone.utc)
    cenario.atendimento.agendar_atendimento(
        cenario.operacional,
        paciente_id=cenario.paciente.id,
        profissional_id=cenario.profissional.id,
        servico_id=cenario.servico.id,
        data_hora_inicio=inicio_1,
    )

    inicio_conflito = datetime(2026, 12, 10, 9, 15, tzinfo=timezone.utc)
    with pytest.raises(ErroConflitoAgenda):
        cenario.atendimento.agendar_atendimento(
            cenario.operacional,
            paciente_id=cenario.paciente.id,
            profissional_id=cenario.profissional.id,
            servico_id=cenario.servico.id,
            data_hora_inicio=inicio_conflito,
        )

    inicio_livre = datetime(2026, 12, 10, 9, 30, tzinfo=timezone.utc)
    atendimento_2 = cenario.atendimento.agendar_atendimento(
        cenario.operacional,
        paciente_id=cenario.paciente.id,
        profissional_id=cenario.profissional.id,
        servico_id=cenario.servico.id,
        data_hora_inicio=inicio_livre,
    )
    assert atendimento_2.id == 2


def test_nao_permite_estornar_lancamento_duas_vezes(cenario: CenarioTeste) -> None:
    conta = cenario.financeiro.criar_conta_manual(
        cenario.financeiro_usuario,
        tipo=TipoContaFinanceira.PAGAR,
        descricao="Despesa teste",
        categoria=CategoriaFinanceira.DESPESA_OPERACIONAL,
        valor=Decimal("150.00"),
        data_vencimento=date.today(),
    )
    _, lancamento = cenario.financeiro.quitar_conta(
        cenario.financeiro_usuario,
        conta_id=conta.id,
        forma_pagamento=FormaPagamento.PIX,
    )
    cenario.financeiro.estornar_lancamento(
        cenario.financeiro_usuario,
        lancamento_id=lancamento.id,
        motivo="Lançamento duplicado",
    )

    with pytest.raises(ErroRegraNegocio):
        cenario.financeiro.estornar_lancamento(
            cenario.financeiro_usuario,
            lancamento_id=lancamento.id,
            motivo="Tentativa repetida",
        )
