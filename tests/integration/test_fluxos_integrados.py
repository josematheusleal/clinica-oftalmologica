from datetime import date, datetime, timezone
from decimal import Decimal

from src.core.enums import (
    CategoriaFinanceira,
    FormaPagamento,
    OrigemOperacao,
    StatusAtendimento,
    StatusCompra,
    StatusContaFinanceira,
    StatusVenda,
    TipoContaFinanceira,
    TipoLancamentoCaixa,
    TipoMovimentacaoEstoque,
)
from src.domain.models import (
    InsumoAtendimentoEntrada,
    ItemCompraEntrada,
    ItemVendaEntrada,
)
from tests.conftest import CenarioTeste


def test_fluxo_compra_recebida_atualiza_estoque_e_gera_conta_a_pagar(
    cenario: CenarioTeste,
) -> None:
    compra = cenario.compra.criar_compra(
        cenario.operacional,
        fornecedor_id=cenario.fornecedor.id,
        data_vencimento=date(2026, 12, 20),
        itens=[
            ItemCompraEntrada(
                produto_id=cenario.produto_optico.id,
                quantidade=5,
                custo_unitario=Decimal("110.00"),
            )
        ],
    )
    recebida = cenario.compra.receber_compra(cenario.operacional, compra.id)

    assert recebida.status == StatusCompra.RECEBIDA
    assert recebida.recebida_em is not None

    produtos = cenario.estoque.listar_posicao(cenario.operacional)
    optico = next(p for p in produtos if p.id == cenario.produto_optico.id)
    assert optico.estoque_atual == 5
    assert optico.preco_custo == Decimal("110.00")

    movs = cenario.estoque.listar_movimentacoes(
        cenario.operacional, produto_id=cenario.produto_optico.id
    )
    assert len(movs) == 1
    assert movs[0].tipo == TipoMovimentacaoEstoque.ENTRADA_COMPRA
    assert movs[0].saldo_anterior == 0
    assert movs[0].saldo_posterior == 5

    contas = cenario.financeiro.listar_contas(cenario.financeiro_usuario)
    assert len(contas) == 1
    assert contas[0].tipo == TipoContaFinanceira.PAGAR
    assert contas[0].valor == Decimal("550.00")
    assert contas[0].origem_tipo == OrigemOperacao.COMPRA
    assert contas[0].origem_id == compra.id


def test_fluxo_venda_confirmada_e_estorno_completo(cenario: CenarioTeste) -> None:
    compra = cenario.compra.criar_compra(
        cenario.operacional,
        fornecedor_id=cenario.fornecedor.id,
        data_vencimento=date.today(),
        itens=[
            ItemCompraEntrada(
                produto_id=cenario.produto_optico.id,
                quantidade=4,
                custo_unitario=Decimal("100.00"),
            )
        ],
    )
    cenario.compra.receber_compra(cenario.operacional, compra.id)

    venda = cenario.venda.criar_venda(
        cenario.operacional,
        paciente_id=cenario.paciente.id,
        forma_pagamento=FormaPagamento.PIX,
        itens=[
            ItemVendaEntrada(
                produto_id=cenario.produto_optico.id,
                quantidade=2,
                preco_unitario=Decimal("300.00"),
            )
        ],
        desconto=Decimal("50.00"),
        confirmar_imediatamente=True,
    )
    assert venda.status == StatusVenda.CONFIRMADA
    assert venda.valor_total == Decimal("550.00")

    produtos_pos_venda = cenario.estoque.listar_posicao(cenario.operacional)
    optico_pos_venda = next(
        p for p in produtos_pos_venda if p.id == cenario.produto_optico.id
    )
    assert optico_pos_venda.estoque_atual == 2

    contas_receber = cenario.financeiro.listar_contas(
        cenario.financeiro_usuario, tipo=TipoContaFinanceira.RECEBER
    )
    assert len(contas_receber) == 1
    assert contas_receber[0].valor == Decimal("550.00")

    cenario.financeiro.quitar_conta(
        cenario.financeiro_usuario,
        conta_id=contas_receber[0].id,
        forma_pagamento=FormaPagamento.PIX,
    )

    estornada = cenario.venda.cancelar_ou_estornar_venda(
        cenario.operacional,
        venda_id=venda.id,
        motivo="Desistência do paciente",
    )
    assert estornada.status == StatusVenda.CANCELADA

    produtos_pos_estorno = cenario.estoque.listar_posicao(cenario.operacional)
    optico_pos_estorno = next(
        p for p in produtos_pos_estorno if p.id == cenario.produto_optico.id
    )
    assert optico_pos_estorno.estoque_atual == 4

    movs = cenario.estoque.listar_movimentacoes(
        cenario.operacional, produto_id=cenario.produto_optico.id
    )
    assert movs[0].tipo == TipoMovimentacaoEstoque.ESTORNO
    assert movs[1].tipo == TipoMovimentacaoEstoque.SAIDA_VENDA

    lancamentos = cenario.financeiro.listar_lancamentos_caixa(
        cenario.financeiro_usuario
    )
    assert lancamentos[0].tipo == TipoLancamentoCaixa.ESTORNO_ENTRADA
    assert lancamentos[0].valor == Decimal("550.00")

    resumo = cenario.financeiro.obter_resumo(cenario.financeiro_usuario)
    assert resumo.entradas_liquidas == Decimal("0.00")


def test_fluxo_atendimento_concluido_consome_insumo_e_gera_cobranca(
    cenario: CenarioTeste,
) -> None:
    compra = cenario.compra.criar_compra(
        cenario.operacional,
        fornecedor_id=cenario.fornecedor.id,
        data_vencimento=date.today(),
        itens=[
            ItemCompraEntrada(
                produto_id=cenario.produto_insumo.id,
                quantidade=6,
                custo_unitario=Decimal("20.00"),
            )
        ],
    )
    cenario.compra.receber_compra(cenario.operacional, compra.id)

    inicio = datetime(2026, 12, 10, 14, 0, tzinfo=timezone.utc)
    agendado = cenario.atendimento.agendar_atendimento(
        cenario.operacional,
        paciente_id=cenario.paciente.id,
        profissional_id=cenario.profissional.id,
        servico_id=cenario.servico.id,
        data_hora_inicio=inicio,
    )
    assert agendado.valor_cobrado == Decimal("170.00")

    concluido = cenario.atendimento.concluir_atendimento(
        cenario.operacional,
        atendimento_id=agendado.id,
        insumos=[
            InsumoAtendimentoEntrada(
                produto_id=cenario.produto_insumo.id, quantidade=2
            )
        ],
        observacoes="Fundo de olho normal",
    )
    assert concluido.status == StatusAtendimento.CONCLUIDO
    assert len(concluido.insumos) == 1
    assert concluido.insumos[0].quantidade == 2

    produtos = cenario.estoque.listar_posicao(cenario.operacional)
    insumo = next(p for p in produtos if p.id == cenario.produto_insumo.id)
    assert insumo.estoque_atual == 4

    movs = cenario.estoque.listar_movimentacoes(
        cenario.operacional, produto_id=cenario.produto_insumo.id
    )
    assert movs[0].tipo == TipoMovimentacaoEstoque.CONSUMO_ATENDIMENTO

    contas = cenario.financeiro.listar_contas(
        cenario.financeiro_usuario, tipo=TipoContaFinanceira.RECEBER
    )
    assert len(contas) == 1
    assert contas[0].valor == Decimal("170.00")
    assert contas[0].origem_tipo == OrigemOperacao.ATENDIMENTO


def test_fluxo_quitacao_movimenta_caixa_e_consolida_resumo(
    cenario: CenarioTeste,
) -> None:
    conta_receber = cenario.financeiro.criar_conta_manual(
        cenario.financeiro_usuario,
        tipo=TipoContaFinanceira.RECEBER,
        descricao="Receita avulsa",
        categoria=CategoriaFinanceira.OUTRAS_RECEITAS,
        valor=Decimal("500.00"),
        data_vencimento=date.today(),
    )
    conta_pagar = cenario.financeiro.criar_conta_manual(
        cenario.financeiro_usuario,
        tipo=TipoContaFinanceira.PAGAR,
        descricao="Energia",
        categoria=CategoriaFinanceira.DESPESA_OPERACIONAL,
        valor=Decimal("180.00"),
        data_vencimento=date.today(),
    )

    paga_r, _ = cenario.financeiro.quitar_conta(
        cenario.financeiro_usuario, conta_receber.id, FormaPagamento.PIX
    )
    paga_p, _ = cenario.financeiro.quitar_conta(
        cenario.financeiro_usuario, conta_pagar.id, FormaPagamento.TRANSFERENCIA
    )

    assert paga_r.status == StatusContaFinanceira.PAGA
    assert paga_p.status == StatusContaFinanceira.PAGA

    resumo = cenario.financeiro.obter_resumo(cenario.financeiro_usuario)
    assert resumo.entradas_liquidas == Decimal("500.00")
    assert resumo.saidas_liquidas == Decimal("180.00")
    assert resumo.saldo_caixa == Decimal("320.00")
    assert resumo.total_a_receber_aberto == Decimal("0.00")
    assert resumo.total_a_pagar_aberto == Decimal("0.00")
