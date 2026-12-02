from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from src.core.enums import (
    CategoriaFinanceira,
    FormaPagamento,
    OrigemOperacao,
    PerfilUsuario,
    StatusAtendimento,
    StatusCompra,
    StatusContaFinanceira,
    StatusVenda,
    TipoCategoria,
    TipoContaFinanceira,
    TipoLancamentoCaixa,
    TipoMovimentacaoEstoque,
    TipoProduto,
)


@dataclass(frozen=True)
class Usuario:
    id: int
    email: str
    nome: str
    perfil: PerfilUsuario
    ativo: bool
    criado_em: datetime


@dataclass(frozen=True)
class Convenio:
    id: int
    nome: str
    desconto_percentual: Decimal
    ativo: bool
    criado_em: datetime


@dataclass(frozen=True)
class Paciente:
    id: int
    nome: str
    cpf: str
    telefone: str
    email: str
    data_nascimento: date | None
    convenio_id: int
    ativo: bool
    criado_em: datetime
    convenio_nome: str = ""


@dataclass(frozen=True)
class Profissional:
    id: int
    nome: str
    registro_conselho: str
    especialidade: str
    ativo: bool
    criado_em: datetime


@dataclass(frozen=True)
class Fornecedor:
    id: int
    razao_social: str
    cnpj: str
    telefone: str
    email: str
    ativo: bool
    criado_em: datetime


@dataclass(frozen=True)
class Categoria:
    id: int
    nome: str
    tipo: TipoCategoria
    ativo: bool
    criado_em: datetime


@dataclass(frozen=True)
class Produto:
    id: int
    sku: str
    nome: str
    tipo: TipoProduto
    categoria_id: int
    unidade: str
    preco_custo: Decimal
    preco_venda: Decimal
    estoque_atual: int
    estoque_minimo: int
    localizacao: str
    ativo: bool
    criado_em: datetime
    categoria_nome: str = ""


@dataclass(frozen=True)
class Servico:
    id: int
    nome: str
    categoria_id: int
    valor_padrao: Decimal
    duracao_minutos: int
    ativo: bool
    criado_em: datetime
    categoria_nome: str = ""


@dataclass(frozen=True)
class MovimentacaoEstoque:
    id: int
    produto_id: int
    tipo: TipoMovimentacaoEstoque
    quantidade: int
    saldo_anterior: int
    saldo_posterior: int
    origem_tipo: OrigemOperacao
    origem_id: int | None
    motivo: str
    usuario_id: int
    criado_em: datetime
    produto_nome: str = ""
    usuario_nome: str = ""


@dataclass(frozen=True)
class ItemCompraEntrada:
    produto_id: int
    quantidade: int
    custo_unitario: Decimal


@dataclass(frozen=True)
class ItemCompra:
    id: int
    compra_id: int
    produto_id: int
    quantidade: int
    custo_unitario: Decimal
    subtotal: Decimal
    produto_nome: str = ""


@dataclass(frozen=True)
class Compra:
    id: int
    fornecedor_id: int
    status: StatusCompra
    valor_total: Decimal
    data_vencimento: date
    observacao: str
    usuario_id: int
    criado_em: datetime
    recebida_em: datetime | None
    fornecedor_nome: str = ""
    usuario_nome: str = ""
    itens: tuple[ItemCompra, ...] = ()


@dataclass(frozen=True)
class ItemVendaEntrada:
    quantidade: int
    preco_unitario: Decimal
    produto_id: int | None = None
    servico_id: int | None = None


@dataclass(frozen=True)
class ItemVenda:
    id: int
    venda_id: int
    produto_id: int | None
    servico_id: int | None
    quantidade: int
    preco_unitario: Decimal
    subtotal: Decimal
    descricao: str = ""


@dataclass(frozen=True)
class Venda:
    id: int
    paciente_id: int
    status: StatusVenda
    subtotal: Decimal
    desconto: Decimal
    valor_total: Decimal
    forma_pagamento: FormaPagamento
    usuario_id: int
    criado_em: datetime
    confirmada_em: datetime | None
    paciente_nome: str = ""
    usuario_nome: str = ""
    itens: tuple[ItemVenda, ...] = ()


@dataclass(frozen=True)
class InsumoAtendimentoEntrada:
    produto_id: int
    quantidade: int


@dataclass(frozen=True)
class InsumoAtendimento:
    id: int
    atendimento_id: int
    produto_id: int
    quantidade: int
    produto_nome: str = ""


@dataclass(frozen=True)
class Atendimento:
    id: int
    paciente_id: int
    profissional_id: int
    servico_id: int
    convenio_id: int
    data_hora_inicio: datetime
    data_hora_fim: datetime
    status: StatusAtendimento
    valor_cobrado: Decimal
    observacoes: str
    usuario_id: int
    criado_em: datetime
    concluido_em: datetime | None
    paciente_nome: str = ""
    profissional_nome: str = ""
    servico_nome: str = ""
    convenio_nome: str = ""
    usuario_nome: str = ""
    insumos: tuple[InsumoAtendimento, ...] = ()


@dataclass(frozen=True)
class ContaFinanceira:
    id: int
    tipo: TipoContaFinanceira
    descricao: str
    categoria: CategoriaFinanceira
    valor: Decimal
    data_vencimento: date
    status: StatusContaFinanceira
    origem_tipo: OrigemOperacao
    origem_id: int | None
    usuario_id: int
    criado_em: datetime
    quitada_em: datetime | None
    usuario_nome: str = ""


@dataclass(frozen=True)
class LancamentoCaixa:
    id: int
    conta_id: int | None
    lancamento_estornado_id: int | None
    tipo: TipoLancamentoCaixa
    valor: Decimal
    forma_pagamento: FormaPagamento
    descricao: str
    usuario_id: int
    criado_em: datetime
    usuario_nome: str = ""
