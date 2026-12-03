import random
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, tzinfo
from decimal import Decimal

from src.core.constants import FORMAS_PAGAMENTO_VENDA, ZERO_DECIMAL
from src.core.enums import (
    CategoriaFinanceira,
    FormaPagamento,
    StatusContaFinanceira,
    TipoCategoria,
    TipoContaFinanceira,
    TipoProduto,
)
from src.domain.models import (
    Categoria,
    Convenio,
    Fornecedor,
    InsumoAtendimentoEntrada,
    ItemCompraEntrada,
    ItemVendaEntrada,
    Paciente,
    Produto,
    Profissional,
    Servico,
    Usuario,
)
from src.services.atendimento_service import AtendimentoService
from src.services.auth_service import AuthService
from src.services.cadastro_service import CadastroService
from src.services.compra_service import CompraService
from src.services.financeiro_service import FinanceiroService
from src.services.venda_service import VendaService


@dataclass(frozen=True)
class ResumoGeracaoDados:
    ja_populado: bool
    compras_criadas: int
    vendas_criadas: int
    atendimentos_criados: int
    despesas_criadas: int
    contas_quitadas: int


def _deslocar_mes(ano: int, mes: int, delta: int) -> tuple[int, int]:
    total = (ano * 12 + (mes - 1)) + delta
    novo_ano, novo_mes_zero = divmod(total, 12)
    return novo_ano, novo_mes_zero + 1


class SeedService:
    def __init__(
        self,
        auth: AuthService,
        cadastro: CadastroService,
        compra: CompraService,
        venda: VendaService,
        atendimento: AtendimentoService,
        financeiro: FinanceiroService,
    ) -> None:
        self._auth = auth
        self._cadastro = cadastro
        self._compra = compra
        self._venda = venda
        self._atendimento = atendimento
        self._financeiro = financeiro
        self._rng = random.Random(2026)

    def gerar_historico(
        self,
        meses: int = 6,
        forcar: bool = False,
    ) -> ResumoGeracaoDados:
        usuario = self._auth.sincronizar_usuario_google(
            email="operador.seed@clinica.local",
            nome="Operador Histórico",
        )
        convenios = self._garantir_convenios(usuario)
        categorias = self._garantir_categorias(usuario)
        profissionais = self._garantir_profissionais(usuario)
        fornecedores = self._garantir_fornecedores(usuario)
        produtos = self._garantir_produtos(usuario, categorias)
        servicos = self._garantir_servicos(usuario, categorias)
        pacientes = self._garantir_pacientes(usuario, convenios)

        if not forcar and self._possui_transacoes(usuario):
            return ResumoGeracaoDados(
                ja_populado=True,
                compras_criadas=0,
                vendas_criadas=0,
                atendimentos_criados=0,
                despesas_criadas=0,
                contas_quitadas=0,
            )

        agora = datetime.now().astimezone()
        fuso = agora.tzinfo
        hoje = agora.date()

        produtos_opticos = [p for p in produtos if p.tipo == TipoProduto.OPTICO]
        produtos_insumos = [p for p in produtos if p.tipo == TipoProduto.INSUMO]

        compras_criadas = 0
        vendas_criadas = 0
        atendimentos_criados = 0
        despesas_criadas = 0

        for deslocamento in range(-(meses - 1), 1):
            ano_mes, num_mes = _deslocar_mes(hoje.year, hoje.month, deslocamento)
            mes_atual = deslocamento == 0
            dia_limite = max(2, min(26, hoje.day - 1)) if mes_atual else 26

            compras_criadas += self._gerar_compras_mes(
                usuario,
                ano_mes,
                num_mes,
                fornecedores,
                produtos_opticos,
                produtos_insumos,
                mes_atual,
                fuso,
            )
            atendimentos_criados += self._gerar_atendimentos_mes(
                usuario,
                ano_mes,
                num_mes,
                dia_limite,
                pacientes,
                profissionais,
                servicos,
                produtos_insumos,
                deslocamento,
                fuso,
            )
            vendas_criadas += self._gerar_vendas_mes(
                usuario,
                ano_mes,
                num_mes,
                dia_limite,
                pacientes,
                produtos_opticos,
                mes_atual,
                fuso,
            )
            despesas_criadas += self._gerar_despesas_mes(
                usuario, ano_mes, num_mes, fuso
            )

        atendimentos_criados += self._gerar_agendamentos_futuros(
            usuario, hoje, pacientes, profissionais, servicos, fuso
        )
        contas_quitadas = self._quitar_contas_antigas(usuario, hoje, fuso)

        return ResumoGeracaoDados(
            ja_populado=False,
            compras_criadas=compras_criadas,
            vendas_criadas=vendas_criadas,
            atendimentos_criados=atendimentos_criados,
            despesas_criadas=despesas_criadas,
            contas_quitadas=contas_quitadas,
        )

    def _possui_transacoes(self, usuario: Usuario) -> bool:
        if self._compra.listar_compras(usuario, limite=1):
            return True
        if self._venda.listar_vendas(usuario, limite=1):
            return True
        if self._atendimento.listar_atendimentos(usuario, limite=1):
            return True
        return False

    def _garantir_convenios(self, usuario: Usuario) -> list[Convenio]:
        definicoes = [
            ("Particular", Decimal("0.00")),
            ("Unimed", Decimal("15.00")),
            ("Bradesco Saúde", Decimal("20.00")),
            ("SulAmérica", Decimal("10.00")),
        ]
        existentes = {
            c.nome: c for c in self._cadastro.listar_convenios(usuario, apenas_ativos=False)
        }
        resultado: list[Convenio] = []
        for nome, desconto in definicoes:
            atual = existentes.get(nome)
            if not atual:
                atual = self._cadastro.criar_convenio(usuario, nome, desconto)
            resultado.append(atual)
        return resultado

    def _garantir_categorias(self, usuario: Usuario) -> dict[str, Categoria]:
        definicoes = [
            ("Armações", TipoCategoria.PRODUTO),
            ("Lentes Oftálmicas", TipoCategoria.PRODUTO),
            ("Lentes de Contato", TipoCategoria.PRODUTO),
            ("Insumos Clínicos", TipoCategoria.PRODUTO),
            ("Consultas", TipoCategoria.SERVICO),
            ("Exames", TipoCategoria.SERVICO),
            ("Procedimentos", TipoCategoria.SERVICO),
        ]
        existentes = {
            c.nome: c
            for c in self._cadastro.listar_categorias(usuario, apenas_ativos=False)
        }
        for nome, tipo in definicoes:
            if nome not in existentes:
                existentes[nome] = self._cadastro.criar_categoria(usuario, nome, tipo)
        return existentes

    def _garantir_profissionais(self, usuario: Usuario) -> list[Profissional]:
        definicoes = [
            ("Dra. Camila Souza", "CRM-PE 14210", "Retina e Vítreo"),
            ("Dr. Rafael Mendes", "CRM-PE 15892", "Glaucoma e Catarata"),
            ("Dra. Beatriz Lima", "CRM-PE 16304", "Córnea e Lentes de Contato"),
        ]
        existentes = {
            p.registro_conselho: p
            for p in self._cadastro.listar_profissionais(usuario, apenas_ativos=False)
        }
        resultado: list[Profissional] = []
        for nome, registro, especialidade in definicoes:
            atual = existentes.get(registro)
            if not atual:
                atual = self._cadastro.criar_profissional(
                    usuario, nome, registro, especialidade
                )
            resultado.append(atual)
        return resultado

    def _garantir_fornecedores(self, usuario: Usuario) -> list[Fornecedor]:
        definicoes = [
            (
                "Óptica Brasil Distribuidora",
                "12.345.678/0001-90",
                "(81) 3221-1010",
                "contato@opticabrasil.com",
            ),
            (
                "MedVisão Insumos Hospitalares",
                "23.456.789/0001-81",
                "(81) 3344-2020",
                "vendas@medvisao.com",
            ),
            (
                "Lentes Sul Importadora",
                "34.567.890/0001-72",
                "(11) 4002-3030",
                "pedidos@lentessul.com",
            ),
        ]
        existentes = {
            f.cnpj: f
            for f in self._cadastro.listar_fornecedores(usuario, apenas_ativos=False)
        }
        resultado: list[Fornecedor] = []
        for razao, cnpj, telefone, email in definicoes:
            atual = existentes.get(cnpj)
            if not atual:
                atual = self._cadastro.criar_fornecedor(
                    usuario, razao, cnpj, telefone, email
                )
            resultado.append(atual)
        return resultado

    def _garantir_produtos(
        self,
        usuario: Usuario,
        categorias: dict[str, Categoria],
    ) -> list[Produto]:
        definicoes = [
            (
                "ARM-001",
                "Armação Acetato Clássica",
                TipoProduto.OPTICO,
                "Armações",
                "UN",
                Decimal("140.00"),
                Decimal("390.00"),
                5,
                "Vitrine A1",
            ),
            (
                "ARM-002",
                "Armação Titânio Slim",
                TipoProduto.OPTICO,
                "Armações",
                "UN",
                Decimal("210.00"),
                Decimal("580.00"),
                4,
                "Vitrine A2",
            ),
            (
                "LEN-001",
                "Lente Visão Simples Antirreflexo",
                TipoProduto.OPTICO,
                "Lentes Oftálmicas",
                "PAR",
                Decimal("110.00"),
                Decimal("320.00"),
                6,
                "Gaveta L1",
            ),
            (
                "LEN-002",
                "Lente Multifocal Digital",
                TipoProduto.OPTICO,
                "Lentes Oftálmicas",
                "PAR",
                Decimal("360.00"),
                Decimal("980.00"),
                3,
                "Gaveta L2",
            ),
            (
                "LCT-001",
                "Lente de Contato Gelatinosa Mensal",
                TipoProduto.OPTICO,
                "Lentes de Contato",
                "CX",
                Decimal("75.00"),
                Decimal("195.00"),
                8,
                "Prateleira C1",
            ),
            (
                "INS-001",
                "Colírio Midriático Tropicamida",
                TipoProduto.INSUMO,
                "Insumos Clínicos",
                "FR",
                Decimal("18.00"),
                Decimal("0.00"),
                10,
                "Armário Clínico 1",
            ),
            (
                "INS-002",
                "Colírio Anestésico Proximetacaína",
                TipoProduto.INSUMO,
                "Insumos Clínicos",
                "FR",
                Decimal("22.00"),
                Decimal("0.00"),
                10,
                "Armário Clínico 1",
            ),
            (
                "INS-003",
                "Kit Descartável Fluoresceína",
                TipoProduto.INSUMO,
                "Insumos Clínicos",
                "CX",
                Decimal("32.00"),
                Decimal("0.00"),
                6,
                "Armário Clínico 2",
            ),
        ]
        existentes = {
            p.sku: p for p in self._cadastro.listar_produtos(usuario, apenas_ativos=False)
        }
        resultado: list[Produto] = []
        for sku, nome, tipo, cat_nome, un, custo, venda, minimo, loc in definicoes:
            atual = existentes.get(sku)
            if not atual:
                atual = self._cadastro.criar_produto(
                    usuario,
                    sku=sku,
                    nome=nome,
                    tipo=tipo,
                    categoria_id=categorias[cat_nome].id,
                    unidade=un,
                    preco_custo=custo,
                    preco_venda=venda,
                    estoque_minimo=minimo,
                    localizacao=loc,
                )
            resultado.append(atual)
        return resultado

    def _garantir_servicos(
        self,
        usuario: Usuario,
        categorias: dict[str, Categoria],
    ) -> list[Servico]:
        definicoes = [
            ("Consulta Oftalmológica Completa", "Consultas", Decimal("280.00"), 30),
            ("Mapeamento de Retina", "Exames", Decimal("220.00"), 30),
            ("Tonometria e Curva Pressórica", "Exames", Decimal("180.00"), 30),
            ("Topografia de Córnea", "Exames", Decimal("260.00"), 30),
            ("Adaptação de Lentes de Contato", "Procedimentos", Decimal("320.00"), 45),
        ]
        existentes = {
            s.nome: s for s in self._cadastro.listar_servicos(usuario, apenas_ativos=False)
        }
        resultado: list[Servico] = []
        for nome, cat_nome, valor, duracao in definicoes:
            atual = existentes.get(nome)
            if not atual:
                atual = self._cadastro.criar_servico(
                    usuario,
                    nome=nome,
                    categoria_id=categorias[cat_nome].id,
                    valor_padrao=valor,
                    duracao_minutos=duracao,
                )
            resultado.append(atual)
        return resultado

    def _garantir_pacientes(
        self,
        usuario: Usuario,
        convenios: list[Convenio],
    ) -> list[Paciente]:
        definicoes = [
            ("Ana Paula Ferreira", "111.222.333-01", "(81) 99101-1001", date(1988, 3, 14), 0),
            ("Bruno Henrique Alves", "111.222.333-02", "(81) 99102-1002", date(1979, 7, 22), 1),
            ("Carla Cristina Moura", "111.222.333-03", "(81) 99103-1003", date(1995, 11, 5), 2),
            ("Daniel Rocha Nogueira", "111.222.333-04", "(81) 99104-1004", date(1966, 1, 30), 3),
            ("Eduarda Vasconcelos", "111.222.333-05", "(81) 99105-1005", date(2001, 9, 18), 1),
            ("Felipe Augusto Cavalcanti", "111.222.333-06", "(81) 99106-1006", date(1984, 6, 9), 0),
            ("Gabriela Barros Teixeira", "111.222.333-07", "(81) 99107-1007", date(1992, 12, 2), 2),
            ("Henrique Dias Siqueira", "111.222.333-08", "(81) 99108-1008", date(1974, 4, 27), 3),
            ("Isabela Monteiro Costa", "111.222.333-09", "(81) 99109-1009", date(1998, 8, 11), 0),
            ("João Pedro Wanderley", "111.222.333-10", "(81) 99110-1010", date(1960, 10, 19), 1),
            ("Larissa Melo Cavalcante", "111.222.333-11", "(81) 99111-1011", date(1990, 2, 25), 2),
            ("Marcelo Tavares Bezerra", "111.222.333-12", "(81) 99112-1012", date(1982, 5, 7), 0),
        ]
        existentes = {
            p.cpf: p for p in self._cadastro.listar_pacientes(usuario, apenas_ativos=False)
        }
        resultado: list[Paciente] = []
        for nome, cpf, telefone, nascimento, idx_conv in definicoes:
            atual = existentes.get(cpf)
            if not atual:
                email_slug = nome.lower().split()[0]
                atual = self._cadastro.criar_paciente(
                    usuario,
                    nome=nome,
                    cpf=cpf,
                    convenio_id=convenios[idx_conv % len(convenios)].id,
                    telefone=telefone,
                    email=f"{email_slug}@email.com",
                    data_nascimento=nascimento,
                )
            resultado.append(atual)
        return resultado

    def _gerar_compras_mes(
        self,
        usuario: Usuario,
        ano: int,
        mes: int,
        fornecedores: list[Fornecedor],
        produtos_opticos: list[Produto],
        produtos_insumos: list[Produto],
        mes_atual: bool,
        fuso: tzinfo | None,
    ) -> int:
        criadas = 0
        data_optico = datetime(ano, mes, 2, 9, 30, tzinfo=fuso)
        itens_opticos = [
            ItemCompraEntrada(
                produto_id=produto.id,
                quantidade=10,
                custo_unitario=produto.preco_custo,
            )
            for produto in produtos_opticos
        ]
        compra_optica = self._compra.criar_compra(
            usuario,
            fornecedor_id=fornecedores[0].id,
            data_vencimento=(data_optico.date() + timedelta(days=20)),
            itens=itens_opticos,
            observacao=f"Reposição mensal óptica {mes:02d}/{ano}",
            criado_em=data_optico,
        )
        self._compra.receber_compra(
            usuario,
            compra_optica.id,
            recebida_em=data_optico + timedelta(hours=3),
        )
        criadas += 1

        data_insumo = datetime(ano, mes, 3, 10, 0, tzinfo=fuso)
        itens_insumos = [
            ItemCompraEntrada(
                produto_id=produto.id,
                quantidade=12,
                custo_unitario=produto.preco_custo,
            )
            for produto in produtos_insumos
        ]
        compra_insumos = self._compra.criar_compra(
            usuario,
            fornecedor_id=fornecedores[1].id,
            data_vencimento=(data_insumo.date() + timedelta(days=15)),
            itens=itens_insumos,
            observacao=f"Reposição mensal insumos {mes:02d}/{ano}",
            criado_em=data_insumo,
        )
        self._compra.receber_compra(
            usuario,
            compra_insumos.id,
            recebida_em=data_insumo + timedelta(hours=2),
        )
        criadas += 1

        if mes_atual:
            hoje = date.today()
            agora_data = datetime.combine(hoje, time(11, 0), tzinfo=fuso)
            compra_pendente = self._compra.criar_compra(
                usuario,
                fornecedor_id=fornecedores[2].id,
                data_vencimento=hoje + timedelta(days=25),
                itens=[
                    ItemCompraEntrada(
                        produto_id=produtos_opticos[2].id,
                        quantidade=6,
                        custo_unitario=produtos_opticos[2].preco_custo,
                    )
                ],
                observacao="Pedido em trânsito aguardando conferência",
                criado_em=agora_data,
            )
            criadas += 1

            compra_cancelada = self._compra.criar_compra(
                usuario,
                fornecedor_id=fornecedores[0].id,
                data_vencimento=hoje + timedelta(days=30),
                itens=[
                    ItemCompraEntrada(
                        produto_id=produtos_opticos[0].id,
                        quantidade=4,
                        custo_unitario=produtos_opticos[0].preco_custo,
                    )
                ],
                observacao="Cotação cancelada por prazo de entrega",
                criado_em=agora_data - timedelta(days=1),
            )
            self._compra.cancelar_compra(usuario, compra_cancelada.id)
            criadas += 1

        return criadas

    def _gerar_atendimentos_mes(
        self,
        usuario: Usuario,
        ano: int,
        mes: int,
        dia_limite: int,
        pacientes: list[Paciente],
        profissionais: list[Profissional],
        servicos: list[Servico],
        produtos_insumos: list[Produto],
        deslocamento: int,
        fuso: tzinfo | None,
    ) -> int:
        criados = 0
        for indice in range(8):
            dia = min(dia_limite, 4 + indice * 2)
            hora = 8 + (indice % 4) * 2
            inicio = datetime(ano, mes, dia, hora, 0, tzinfo=fuso)
            paciente = self._rng.choice(pacientes)
            profissional = profissionais[indice % len(profissionais)]
            servico = servicos[(indice + abs(deslocamento)) % len(servicos)]

            atendimento = self._atendimento.agendar_atendimento(
                usuario,
                paciente_id=paciente.id,
                profissional_id=profissional.id,
                servico_id=servico.id,
                data_hora_inicio=inicio,
                observacoes="Atendimento ambulatorial de rotina",
                criado_em=inicio - timedelta(days=1),
            )
            insumos_usados = (
                [
                    InsumoAtendimentoEntrada(
                        produto_id=produtos_insumos[indice % len(produtos_insumos)].id,
                        quantidade=1,
                    )
                ]
                if indice % 3 != 0
                else []
            )
            self._atendimento.concluir_atendimento(
                usuario,
                atendimento_id=atendimento.id,
                insumos=insumos_usados,
                observacoes="Exame clínico realizado sem intercorrências.",
                concluido_em=inicio + timedelta(minutes=servico.duracao_minutos),
            )
            criados += 1

        if deslocamento % 2 == 0:
            inicio_canc = datetime(ano, mes, min(dia_limite, 18), 16, 0, tzinfo=fuso)
            cancelado = self._atendimento.agendar_atendimento(
                usuario,
                paciente_id=pacientes[0].id,
                profissional_id=profissionais[0].id,
                servico_id=servicos[0].id,
                data_hora_inicio=inicio_canc,
                observacoes="Paciente solicitou cancelamento",
                criado_em=inicio_canc - timedelta(days=2),
            )
            self._atendimento.cancelar_atendimento(usuario, cancelado.id)
            criados += 1

        return criados

    def _gerar_agendamentos_futuros(
        self,
        usuario: Usuario,
        hoje: date,
        pacientes: list[Paciente],
        profissionais: list[Profissional],
        servicos: list[Servico],
        fuso: tzinfo | None,
    ) -> int:
        criados = 0
        for indice in range(3):
            dia_futuro = hoje + timedelta(days=indice + 2)
            inicio = datetime.combine(dia_futuro, time(9 + indice, 0), tzinfo=fuso)
            self._atendimento.agendar_atendimento(
                usuario,
                paciente_id=pacientes[(indice + 3) % len(pacientes)].id,
                profissional_id=profissionais[indice % len(profissionais)].id,
                servico_id=servicos[indice % len(servicos)].id,
                data_hora_inicio=inicio,
                observacoes="Agendamento futuro confirmado",
            )
            criados += 1
        return criados

    def _gerar_vendas_mes(
        self,
        usuario: Usuario,
        ano: int,
        mes: int,
        dia_limite: int,
        pacientes: list[Paciente],
        produtos_opticos: list[Produto],
        mes_atual: bool,
        fuso: tzinfo | None,
    ) -> int:
        criadas = 0
        for indice in range(6):
            dia = min(dia_limite, 5 + indice * 3)
            data_venda = datetime(ano, mes, dia, 14, 15, tzinfo=fuso)
            paciente = self._rng.choice(pacientes)
            prod_1 = produtos_opticos[indice % len(produtos_opticos)]
            itens = [
                ItemVendaEntrada(
                    produto_id=prod_1.id,
                    quantidade=1,
                    preco_unitario=prod_1.preco_venda,
                )
            ]
            if indice % 2 == 1:
                prod_2 = produtos_opticos[(indice + 2) % len(produtos_opticos)]
                if prod_2.id != prod_1.id:
                    itens.append(
                        ItemVendaEntrada(
                            produto_id=prod_2.id,
                            quantidade=1,
                            preco_unitario=prod_2.preco_venda,
                        )
                    )
            desconto = Decimal("30.00") if indice % 3 == 0 else ZERO_DECIMAL
            forma = FORMAS_PAGAMENTO_VENDA[indice % len(FORMAS_PAGAMENTO_VENDA)]
            self._venda.criar_venda(
                usuario,
                paciente_id=paciente.id,
                forma_pagamento=forma,
                itens=itens,
                desconto=desconto,
                confirmar_imediatamente=True,
                criado_em=data_venda,
            )
            criadas += 1

        if mes_atual:
            data_atual = datetime.combine(date.today(), time(15, 0), tzinfo=fuso)
            for idx_orc in range(2):
                prod = produtos_opticos[idx_orc]
                self._venda.criar_venda(
                    usuario,
                    paciente_id=pacientes[idx_orc + 4].id,
                    forma_pagamento=FormaPagamento.CARTAO_CREDITO,
                    itens=[
                        ItemVendaEntrada(
                            produto_id=prod.id,
                            quantidade=1,
                            preco_unitario=prod.preco_venda,
                        )
                    ],
                    desconto=ZERO_DECIMAL,
                    confirmar_imediatamente=False,
                    criado_em=data_atual,
                )
                criadas += 1

            venda_estornar = self._venda.criar_venda(
                usuario,
                paciente_id=pacientes[6].id,
                forma_pagamento=FormaPagamento.PIX,
                itens=[
                    ItemVendaEntrada(
                        produto_id=produtos_opticos[0].id,
                        quantidade=1,
                        preco_unitario=produtos_opticos[0].preco_venda,
                    )
                ],
                desconto=ZERO_DECIMAL,
                confirmar_imediatamente=True,
                criado_em=data_atual - timedelta(days=1),
            )
            self._venda.cancelar_ou_estornar_venda(
                usuario,
                venda_id=venda_estornar.id,
                motivo="Troca de armação solicitada pelo paciente",
                estornada_em=data_atual,
            )
            criadas += 1

        return criadas

    def _gerar_despesas_mes(
        self,
        usuario: Usuario,
        ano: int,
        mes: int,
        fuso: tzinfo | None,
    ) -> int:
        data_base = datetime(ano, mes, 5, 9, 0, tzinfo=fuso)
        self._financeiro.criar_conta_manual(
            usuario,
            tipo=TipoContaFinanceira.PAGAR,
            descricao=f"Aluguel da Clínica {mes:02d}/{ano}",
            categoria=CategoriaFinanceira.DESPESA_OPERACIONAL,
            valor=Decimal("3200.00"),
            data_vencimento=date(ano, mes, 10),
            criado_em=data_base,
        )
        self._financeiro.criar_conta_manual(
            usuario,
            tipo=TipoContaFinanceira.PAGAR,
            descricao=f"Energia Elétrica {mes:02d}/{ano}",
            categoria=CategoriaFinanceira.DESPESA_OPERACIONAL,
            valor=Decimal("640.00"),
            data_vencimento=date(ano, mes, 15),
            criado_em=data_base,
        )
        return 2

    def _quitar_contas_antigas(
        self,
        usuario: Usuario,
        hoje: date,
        fuso: tzinfo | None,
    ) -> int:
        corte = hoje - timedelta(days=10)
        abertas = self._financeiro.listar_contas(
            usuario, status=StatusContaFinanceira.ABERTA, limite=1000
        )
        quitadas = 0
        formas = [
            FormaPagamento.PIX,
            FormaPagamento.CARTAO_CREDITO,
            FormaPagamento.TRANSFERENCIA,
            FormaPagamento.DINHEIRO,
        ]
        for indice, conta in enumerate(abertas):
            if conta.data_vencimento >= corte:
                continue
            momento_quitacao = datetime.combine(
                conta.data_vencimento, time(14, 0), tzinfo=fuso
            )
            self._financeiro.quitar_conta(
                usuario,
                conta_id=conta.id,
                forma_pagamento=formas[indice % len(formas)],
                quitada_em=momento_quitacao,
            )
            quitadas += 1
        return quitadas
