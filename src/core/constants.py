from decimal import Decimal

from src.core.enums import FormaPagamento, ModuloSistema, PerfilUsuario

NOME_APLICACAO = "Clínica Oftalmológica — ERP"

UNIDADES_PRODUTO: tuple[str, ...] = ("UN", "PAR", "CX", "FR", "ML")

FORMAS_PAGAMENTO_VENDA: tuple[FormaPagamento, ...] = (
    FormaPagamento.DINHEIRO,
    FormaPagamento.PIX,
    FormaPagamento.CARTAO_CREDITO,
    FormaPagamento.CARTAO_DEBITO,
    FormaPagamento.CONVENIO,
)

PERMISSOES_MODULO: dict[PerfilUsuario, frozenset[ModuloSistema]] = {
    PerfilUsuario.ADMIN: frozenset(ModuloSistema),
    PerfilUsuario.OPERACIONAL: frozenset(
        {
            ModuloSistema.INICIO,
            ModuloSistema.CADASTROS,
            ModuloSistema.ESTOQUE,
            ModuloSistema.COMPRAS,
            ModuloSistema.VENDAS,
            ModuloSistema.OPERACIONAL,
        }
    ),
    PerfilUsuario.FINANCEIRO: frozenset(
        {
            ModuloSistema.INICIO,
            ModuloSistema.CADASTROS,
            ModuloSistema.COMPRAS,
            ModuloSistema.VENDAS,
            ModuloSistema.FINANCEIRO,
        }
    ),
}

ROTULOS_MODULO: dict[ModuloSistema, str] = {
    ModuloSistema.INICIO: "Início",
    ModuloSistema.CADASTROS: "Cadastros",
    ModuloSistema.ESTOQUE: "Estoque",
    ModuloSistema.COMPRAS: "Compras",
    ModuloSistema.VENDAS: "Vendas",
    ModuloSistema.OPERACIONAL: "Operacional",
    ModuloSistema.FINANCEIRO: "Financeiro",
    ModuloSistema.ADMINISTRACAO: "Administração",
}

ZERO_DECIMAL = Decimal("0.00")
CEM_DECIMAL = Decimal("100.00")
QUANTIZACAO_MONETARIA = Decimal("0.01")
