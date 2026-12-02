from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP

from src.core.constants import CEM_DECIMAL, QUANTIZACAO_MONETARIA
from src.core.database import GerenciadorBanco
from src.core.enums import (
    CategoriaFinanceira,
    ModuloSistema,
    OrigemOperacao,
    StatusAtendimento,
    TipoContaFinanceira,
    TipoMovimentacaoEstoque,
)
from src.core.exceptions import (
    ErroConflitoAgenda,
    ErroEntidadeNaoEncontrada,
    ErroRegraNegocio,
    ErroValidacao,
)
from src.domain.models import Atendimento, InsumoAtendimentoEntrada, Usuario
from src.repositories.atendimento_repository import AtendimentoRepository
from src.repositories.cadastro_repository import (
    ConvenioRepository,
    PacienteRepository,
    ProfissionalRepository,
    ServicoRepository,
)
from src.services.auth_service import AuthService
from src.services.estoque_service import EstoqueService
from src.services.financeiro_service import FinanceiroService


class AtendimentoService:
    def __init__(
        self,
        banco: GerenciadorBanco,
        auth_service: AuthService,
        estoque_service: EstoqueService,
        financeiro_service: FinanceiroService,
        atendimentos: AtendimentoRepository | None = None,
        pacientes: PacienteRepository | None = None,
        profissionais: ProfissionalRepository | None = None,
        servicos: ServicoRepository | None = None,
        convenios: ConvenioRepository | None = None,
    ) -> None:
        self._banco = banco
        self._auth = auth_service
        self._estoque = estoque_service
        self._financeiro = financeiro_service
        self._atendimentos = atendimentos or AtendimentoRepository()
        self._pacientes = pacientes or PacienteRepository()
        self._profissionais = profissionais or ProfissionalRepository()
        self._servicos = servicos or ServicoRepository()
        self._convenios = convenios or ConvenioRepository()

    @staticmethod
    def calcular_valor_cobrado(
        valor_padrao: Decimal,
        desconto_percentual: Decimal,
    ) -> Decimal:
        valor_bruto = valor_padrao * (CEM_DECIMAL - desconto_percentual) / CEM_DECIMAL
        return valor_bruto.quantize(QUANTIZACAO_MONETARIA, rounding=ROUND_HALF_UP)

    def listar_atendimentos(
        self,
        usuario: Usuario,
        status: StatusAtendimento | None = None,
        profissional_id: int | None = None,
        limite: int = 200,
    ) -> list[Atendimento]:
        self._auth.verificar_acesso(usuario, ModuloSistema.OPERACIONAL)
        with self._banco.consulta() as conexao:
            return self._atendimentos.listar(
                conexao,
                status=status,
                profissional_id=profissional_id,
                limite=limite,
            )

    def buscar_atendimento(
        self,
        usuario: Usuario,
        atendimento_id: int,
    ) -> Atendimento:
        self._auth.verificar_acesso(usuario, ModuloSistema.OPERACIONAL)
        with self._banco.consulta() as conexao:
            atendimento = self._atendimentos.buscar_por_id(conexao, atendimento_id)
            if not atendimento:
                raise ErroEntidadeNaoEncontrada("Atendimento não encontrado.")
            return atendimento

    def agendar_atendimento(
        self,
        usuario: Usuario,
        paciente_id: int,
        profissional_id: int,
        servico_id: int,
        data_hora_inicio: datetime,
        data_hora_fim: datetime | None = None,
        observacoes: str = "",
        criado_em: datetime | None = None,
    ) -> Atendimento:
        self._auth.verificar_acesso(usuario, ModuloSistema.OPERACIONAL)
        with self._banco.transacao() as conexao:
            paciente = self._pacientes.buscar_por_id(conexao, paciente_id)
            if not paciente or not paciente.ativo:
                raise ErroValidacao("Paciente inválido ou inativo.")

            profissional = self._profissionais.buscar_por_id(conexao, profissional_id)
            if not profissional or not profissional.ativo:
                raise ErroValidacao("Profissional inválido ou inativo.")

            servico = self._servicos.buscar_por_id(conexao, servico_id)
            if not servico or not servico.ativo:
                raise ErroValidacao("Serviço inválido ou inativo.")

            convenio = self._convenios.buscar_por_id(conexao, paciente.convenio_id)
            if not convenio or not convenio.ativo:
                raise ErroValidacao("Convênio do paciente inválido ou inativo.")

            fim_efetivo = data_hora_fim or (
                data_hora_inicio + timedelta(minutes=servico.duracao_minutos)
            )
            if fim_efetivo <= data_hora_inicio:
                raise ErroValidacao(
                    "A data/hora de término deve ser posterior ao início."
                )

            if self._atendimentos.existe_conflito_agenda(
                conexao,
                profissional_id=profissional_id,
                data_hora_inicio=data_hora_inicio,
                data_hora_fim=fim_efetivo,
            ):
                raise ErroConflitoAgenda(
                    f"O profissional {profissional.nome} já possui atendimento agendado neste horário."
                )

            valor_cobrado = self.calcular_valor_cobrado(
                servico.valor_padrao, convenio.desconto_percentual
            )
            atendimento_id = self._atendimentos.criar(
                conexao,
                paciente_id=paciente_id,
                profissional_id=profissional_id,
                servico_id=servico_id,
                convenio_id=convenio.id,
                data_hora_inicio=data_hora_inicio,
                data_hora_fim=fim_efetivo,
                valor_cobrado=valor_cobrado,
                observacoes=observacoes.strip(),
                usuario_id=usuario.id,
                criado_em=criado_em,
            )
            return self._atendimentos.buscar_por_id(conexao, atendimento_id)

    def concluir_atendimento(
        self,
        usuario: Usuario,
        atendimento_id: int,
        insumos: list[InsumoAtendimentoEntrada] | None = None,
        observacoes: str | None = None,
        concluido_em: datetime | None = None,
    ) -> Atendimento:
        self._auth.verificar_acesso(usuario, ModuloSistema.OPERACIONAL)
        insumos_lista = insumos or []
        for insumo in insumos_lista:
            if insumo.quantidade <= 0:
                raise ErroValidacao("A quantidade do insumo deve ser maior que zero.")

        with self._banco.transacao() as conexao:
            atendimento = self._atendimentos.buscar_por_id_com_trava(
                conexao, atendimento_id
            )
            if not atendimento:
                raise ErroEntidadeNaoEncontrada("Atendimento não encontrado.")
            if atendimento.status != StatusAtendimento.AGENDADO:
                raise ErroRegraNegocio(
                    f"Não é possível concluir um atendimento com status {atendimento.status.value}."
                )

            for insumo in insumos_lista:
                self._estoque.registrar_saida_na_transacao(
                    conexao,
                    produto_id=insumo.produto_id,
                    quantidade=insumo.quantidade,
                    tipo=TipoMovimentacaoEstoque.CONSUMO_ATENDIMENTO,
                    origem_tipo=OrigemOperacao.ATENDIMENTO,
                    origem_id=atendimento.id,
                    motivo=f"Consumo atendimento #{atendimento.id}",
                    usuario_id=usuario.id,
                    criado_em=concluido_em,
                )
                self._atendimentos.inserir_insumo(
                    conexao,
                    atendimento_id=atendimento.id,
                    produto_id=insumo.produto_id,
                    quantidade=insumo.quantidade,
                )

            data_vencimento = concluido_em.date() if concluido_em else date.today()
            self._financeiro.registrar_conta_na_transacao(
                conexao,
                tipo=TipoContaFinanceira.RECEBER,
                descricao=(
                    f"Atendimento #{atendimento.id} — "
                    f"{atendimento.servico_nome} ({atendimento.paciente_nome})"
                ),
                categoria=CategoriaFinanceira.ATENDIMENTO_CLINICO,
                valor=atendimento.valor_cobrado,
                data_vencimento=data_vencimento,
                origem_tipo=OrigemOperacao.ATENDIMENTO,
                origem_id=atendimento.id,
                usuario_id=usuario.id,
                criado_em=concluido_em,
            )

            observacoes_finais = (
                observacoes.strip() if observacoes is not None else None
            )
            return self._atendimentos.atualizar_status(
                conexao,
                atendimento.id,
                StatusAtendimento.CONCLUIDO,
                observacoes=observacoes_finais,
                concluido_em=concluido_em,
            )

    def cancelar_atendimento(
        self,
        usuario: Usuario,
        atendimento_id: int,
    ) -> Atendimento:
        self._auth.verificar_acesso(usuario, ModuloSistema.OPERACIONAL)
        with self._banco.transacao() as conexao:
            atendimento = self._atendimentos.buscar_por_id_com_trava(
                conexao, atendimento_id
            )
            if not atendimento:
                raise ErroEntidadeNaoEncontrada("Atendimento não encontrado.")
            if atendimento.status != StatusAtendimento.AGENDADO:
                raise ErroRegraNegocio(
                    f"Não é possível cancelar um atendimento com status {atendimento.status.value}."
                )
            return self._atendimentos.atualizar_status(
                conexao,
                atendimento.id,
                StatusAtendimento.CANCELADO,
            )
