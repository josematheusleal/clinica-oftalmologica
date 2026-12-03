import argparse
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from src.core.database import obter_gerenciador_banco
from src.services.atendimento_service import AtendimentoService
from src.services.auth_service import AuthService
from src.services.cadastro_service import CadastroService
from src.services.compra_service import CompraService
from src.services.estoque_service import EstoqueService
from src.services.financeiro_service import FinanceiroService
from src.services.seed_service import SeedService
from src.services.venda_service import VendaService


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Gera dados históricos para o ERP usando os serviços reais."
    )
    parser.add_argument(
        "--forcar",
        action="store_true",
        help="Executa mesmo se já existirem transações no banco.",
    )
    parser.add_argument(
        "--meses",
        type=int,
        default=6,
        help="Quantidade de meses históricos a gerar (padrão: 6).",
    )
    argumentos = parser.parse_args()

    banco = obter_gerenciador_banco()
    auth = AuthService(banco)
    cadastro = CadastroService(banco, auth)
    estoque = EstoqueService(banco, auth)
    financeiro = FinanceiroService(banco, auth)
    compra = CompraService(banco, auth, estoque, financeiro)
    venda = VendaService(banco, auth, estoque, financeiro)
    atendimento = AtendimentoService(banco, auth, estoque, financeiro)

    seed = SeedService(
        auth=auth,
        cadastro=cadastro,
        compra=compra,
        venda=venda,
        atendimento=atendimento,
        financeiro=financeiro,
    )
    resumo = seed.gerar_historico(meses=argumentos.meses, forcar=argumentos.forcar)

    if resumo.ja_populado:
        print("Banco já possui transações. Use --forcar para gerar novamente.")
        return

    print(
        f"Dados gerados com sucesso: "
        f"{resumo.compras_criadas} compras, "
        f"{resumo.atendimentos_criados} atendimentos, "
        f"{resumo.vendas_criadas} vendas/orçamentos, "
        f"{resumo.despesas_criadas} despesas operacionais, "
        f"{resumo.contas_quitadas} contas quitadas no caixa."
    )


if __name__ == "__main__":
    main()
