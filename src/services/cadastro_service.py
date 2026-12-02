from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

import psycopg

from src.core.constants import (
    CEM_DECIMAL,
    QUANTIZACAO_MONETARIA,
    UNIDADES_PRODUTO,
    ZERO_DECIMAL,
)
from src.core.database import GerenciadorBanco
from src.core.enums import (
    ModuloSistema,
    PerfilUsuario,
    TipoCategoria,
    TipoProduto,
)
from src.core.exceptions import (
    ErroAcessoNegado,
    ErroEntidadeNaoEncontrada,
    ErroValidacao,
)
from src.domain.models import (
    Categoria,
    Convenio,
    Fornecedor,
    Paciente,
    Produto,
    Profissional,
    Servico,
    Usuario,
)
from src.repositories.cadastro_repository import (
    CategoriaRepository,
    ConvenioRepository,
    FornecedorRepository,
    PacienteRepository,
    ProdutoRepository,
    ProfissionalRepository,
    ServicoRepository,
)
from src.services.auth_service import AuthService

PERFIS_ESCRITA_CADASTRO: frozenset[PerfilUsuario] = frozenset(
    {PerfilUsuario.ADMIN, PerfilUsuario.OPERACIONAL}
)


def _exigir_texto(valor: str, campo: str) -> str:
    texto = valor.strip()
    if not texto:
        raise ErroValidacao(f"O campo '{campo}' é obrigatório.")
    return texto


def _normalizar_monetario(valor: Decimal, campo: str) -> Decimal:
    quantizado = Decimal(valor).quantize(QUANTIZACAO_MONETARIA, rounding=ROUND_HALF_UP)
    if quantizado < ZERO_DECIMAL:
        raise ErroValidacao(f"O campo '{campo}' não pode ser negativo.")
    return quantizado


def _normalizar_cpf(cpf: str) -> str:
    digitos = "".join(caractere for caractere in cpf if caractere.isdigit())
    if len(digitos) != 11:
        raise ErroValidacao("CPF deve conter 11 dígitos.")
    return f"{digitos[:3]}.{digitos[3:6]}.{digitos[6:9]}-{digitos[9:]}"


def _normalizar_cnpj(cnpj: str) -> str:
    digitos = "".join(caractere for caractere in cnpj if caractere.isdigit())
    if len(digitos) != 14:
        raise ErroValidacao("CNPJ deve conter 14 dígitos.")
    return (
        f"{digitos[:2]}.{digitos[2:5]}.{digitos[5:8]}/"
        f"{digitos[8:12]}-{digitos[12:]}"
    )


def _validar_desconto_percentual(desconto: Decimal) -> Decimal:
    quantizado = Decimal(desconto).quantize(
        QUANTIZACAO_MONETARIA, rounding=ROUND_HALF_UP
    )
    if quantizado < ZERO_DECIMAL or quantizado > CEM_DECIMAL:
        raise ErroValidacao("O desconto percentual deve estar entre 0 e 100.")
    return quantizado


class CadastroService:
    def __init__(
        self,
        banco: GerenciadorBanco,
        auth_service: AuthService,
        convenios: ConvenioRepository | None = None,
        categorias: CategoriaRepository | None = None,
        pacientes: PacienteRepository | None = None,
        profissionais: ProfissionalRepository | None = None,
        fornecedores: FornecedorRepository | None = None,
        produtos: ProdutoRepository | None = None,
        servicos: ServicoRepository | None = None,
    ) -> None:
        self._banco = banco
        self._auth = auth_service
        self._convenios = convenios or ConvenioRepository()
        self._categorias = categorias or CategoriaRepository()
        self._pacientes = pacientes or PacienteRepository()
        self._profissionais = profissionais or ProfissionalRepository()
        self._fornecedores = fornecedores or FornecedorRepository()
        self._produtos = produtos or ProdutoRepository()
        self._servicos = servicos or ServicoRepository()

    def pode_editar(self, usuario: Usuario) -> bool:
        return usuario.ativo and usuario.perfil in PERFIS_ESCRITA_CADASTRO

    def _exigir_leitura(self, usuario: Usuario) -> None:
        self._auth.verificar_acesso(usuario, ModuloSistema.CADASTROS)

    def _exigir_escrita(self, usuario: Usuario) -> None:
        self._exigir_leitura(usuario)
        if not self.pode_editar(usuario):
            raise ErroAcessoNegado(
                "Seu perfil possui acesso somente leitura aos cadastros."
            )

    def listar_convenios(
        self,
        usuario: Usuario,
        apenas_ativos: bool = False,
    ) -> list[Convenio]:
        self._exigir_leitura(usuario)
        with self._banco.consulta() as conexao:
            return self._convenios.listar(conexao, apenas_ativos=apenas_ativos)

    def criar_convenio(
        self,
        usuario: Usuario,
        nome: str,
        desconto_percentual: Decimal,
    ) -> Convenio:
        self._exigir_escrita(usuario)
        nome_valido = _exigir_texto(nome, "Nome do convênio")
        desconto_valido = _validar_desconto_percentual(desconto_percentual)
        with self._banco.transacao() as conexao:
            return self._convenios.criar(conexao, nome_valido, desconto_valido)

    def atualizar_convenio(
        self,
        usuario: Usuario,
        convenio_id: int,
        nome: str,
        desconto_percentual: Decimal,
    ) -> Convenio:
        self._exigir_escrita(usuario)
        nome_valido = _exigir_texto(nome, "Nome do convênio")
        desconto_valido = _validar_desconto_percentual(desconto_percentual)
        with self._banco.transacao() as conexao:
            atualizado = self._convenios.atualizar(
                conexao, convenio_id, nome_valido, desconto_valido
            )
            if not atualizado:
                raise ErroEntidadeNaoEncontrada("Convênio não encontrado.")
            return atualizado

    def alterar_status_convenio(
        self,
        usuario: Usuario,
        convenio_id: int,
        ativo: bool,
    ) -> Convenio:
        self._exigir_escrita(usuario)
        with self._banco.transacao() as conexao:
            atualizado = self._convenios.alterar_status(conexao, convenio_id, ativo)
            if not atualizado:
                raise ErroEntidadeNaoEncontrada("Convênio não encontrado.")
            return atualizado

    def listar_categorias(
        self,
        usuario: Usuario,
        tipo: TipoCategoria | None = None,
        apenas_ativos: bool = False,
    ) -> list[Categoria]:
        self._exigir_leitura(usuario)
        with self._banco.consulta() as conexao:
            return self._categorias.listar(
                conexao, tipo=tipo, apenas_ativos=apenas_ativos
            )

    def criar_categoria(
        self,
        usuario: Usuario,
        nome: str,
        tipo: TipoCategoria,
    ) -> Categoria:
        self._exigir_escrita(usuario)
        nome_valido = _exigir_texto(nome, "Nome da categoria")
        with self._banco.transacao() as conexao:
            return self._categorias.criar(conexao, nome_valido, tipo)

    def atualizar_categoria(
        self,
        usuario: Usuario,
        categoria_id: int,
        nome: str,
        tipo: TipoCategoria,
    ) -> Categoria:
        self._exigir_escrita(usuario)
        nome_valido = _exigir_texto(nome, "Nome da categoria")
        with self._banco.transacao() as conexao:
            atualizado = self._categorias.atualizar(
                conexao, categoria_id, nome_valido, tipo
            )
            if not atualizado:
                raise ErroEntidadeNaoEncontrada("Categoria não encontrada.")
            return atualizado

    def alterar_status_categoria(
        self,
        usuario: Usuario,
        categoria_id: int,
        ativo: bool,
    ) -> Categoria:
        self._exigir_escrita(usuario)
        with self._banco.transacao() as conexao:
            atualizado = self._categorias.alterar_status(conexao, categoria_id, ativo)
            if not atualizado:
                raise ErroEntidadeNaoEncontrada("Categoria não encontrada.")
            return atualizado

    def listar_pacientes(
        self,
        usuario: Usuario,
        apenas_ativos: bool = False,
    ) -> list[Paciente]:
        self._exigir_leitura(usuario)
        with self._banco.consulta() as conexao:
            return self._pacientes.listar(conexao, apenas_ativos=apenas_ativos)

    def criar_paciente(
        self,
        usuario: Usuario,
        nome: str,
        cpf: str,
        convenio_id: int,
        telefone: str = "",
        email: str = "",
        data_nascimento: date | None = None,
    ) -> Paciente:
        self._exigir_escrita(usuario)
        nome_valido = _exigir_texto(nome, "Nome do paciente")
        cpf_valido = _normalizar_cpf(cpf)
        with self._banco.transacao() as conexao:
            convenio = self._convenios.buscar_por_id(conexao, convenio_id)
            if not convenio or not convenio.ativo:
                raise ErroValidacao("Convênio inválido ou inativo.")
            return self._pacientes.criar(
                conexao,
                nome=nome_valido,
                cpf=cpf_valido,
                telefone=telefone.strip(),
                email=email.strip().lower(),
                data_nascimento=data_nascimento,
                convenio_id=convenio_id,
            )

    def atualizar_paciente(
        self,
        usuario: Usuario,
        paciente_id: int,
        nome: str,
        cpf: str,
        convenio_id: int,
        telefone: str = "",
        email: str = "",
        data_nascimento: date | None = None,
    ) -> Paciente:
        self._exigir_escrita(usuario)
        nome_valido = _exigir_texto(nome, "Nome do paciente")
        cpf_valido = _normalizar_cpf(cpf)
        with self._banco.transacao() as conexao:
            convenio = self._convenios.buscar_por_id(conexao, convenio_id)
            if not convenio or not convenio.ativo:
                raise ErroValidacao("Convênio inválido ou inativo.")
            atualizado = self._pacientes.atualizar(
                conexao,
                paciente_id=paciente_id,
                nome=nome_valido,
                cpf=cpf_valido,
                telefone=telefone.strip(),
                email=email.strip().lower(),
                data_nascimento=data_nascimento,
                convenio_id=convenio_id,
            )
            if not atualizado:
                raise ErroEntidadeNaoEncontrada("Paciente não encontrado.")
            return atualizado

    def alterar_status_paciente(
        self,
        usuario: Usuario,
        paciente_id: int,
        ativo: bool,
    ) -> Paciente:
        self._exigir_escrita(usuario)
        with self._banco.transacao() as conexao:
            atualizado = self._pacientes.alterar_status(conexao, paciente_id, ativo)
            if not atualizado:
                raise ErroEntidadeNaoEncontrada("Paciente não encontrado.")
            return atualizado

    def listar_profissionais(
        self,
        usuario: Usuario,
        apenas_ativos: bool = False,
    ) -> list[Profissional]:
        self._exigir_leitura(usuario)
        with self._banco.consulta() as conexao:
            return self._profissionais.listar(conexao, apenas_ativos=apenas_ativos)

    def criar_profissional(
        self,
        usuario: Usuario,
        nome: str,
        registro_conselho: str,
        especialidade: str,
    ) -> Profissional:
        self._exigir_escrita(usuario)
        nome_valido = _exigir_texto(nome, "Nome do profissional")
        registro_valido = _exigir_texto(registro_conselho, "CRM/Registro").upper()
        especialidade_valida = _exigir_texto(especialidade, "Especialidade")
        with self._banco.transacao() as conexao:
            return self._profissionais.criar(
                conexao, nome_valido, registro_valido, especialidade_valida
            )

    def atualizar_profissional(
        self,
        usuario: Usuario,
        profissional_id: int,
        nome: str,
        registro_conselho: str,
        especialidade: str,
    ) -> Profissional:
        self._exigir_escrita(usuario)
        nome_valido = _exigir_texto(nome, "Nome do profissional")
        registro_valido = _exigir_texto(registro_conselho, "CRM/Registro").upper()
        especialidade_valida = _exigir_texto(especialidade, "Especialidade")
        with self._banco.transacao() as conexao:
            atualizado = self._profissionais.atualizar(
                conexao,
                profissional_id,
                nome_valido,
                registro_valido,
                especialidade_valida,
            )
            if not atualizado:
                raise ErroEntidadeNaoEncontrada("Profissional não encontrado.")
            return atualizado

    def alterar_status_profissional(
        self,
        usuario: Usuario,
        profissional_id: int,
        ativo: bool,
    ) -> Profissional:
        self._exigir_escrita(usuario)
        with self._banco.transacao() as conexao:
            atualizado = self._profissionais.alterar_status(
                conexao, profissional_id, ativo
            )
            if not atualizado:
                raise ErroEntidadeNaoEncontrada("Profissional não encontrado.")
            return atualizado

    def listar_fornecedores(
        self,
        usuario: Usuario,
        apenas_ativos: bool = False,
    ) -> list[Fornecedor]:
        self._exigir_leitura(usuario)
        with self._banco.consulta() as conexao:
            return self._fornecedores.listar(conexao, apenas_ativos=apenas_ativos)

    def criar_fornecedor(
        self,
        usuario: Usuario,
        razao_social: str,
        cnpj: str,
        telefone: str = "",
        email: str = "",
    ) -> Fornecedor:
        self._exigir_escrita(usuario)
        razao_valida = _exigir_texto(razao_social, "Razão social")
        cnpj_valido = _normalizar_cnpj(cnpj)
        with self._banco.transacao() as conexao:
            return self._fornecedores.criar(
                conexao,
                razao_social=razao_valida,
                cnpj=cnpj_valido,
                telefone=telefone.strip(),
                email=email.strip().lower(),
            )

    def atualizar_fornecedor(
        self,
        usuario: Usuario,
        fornecedor_id: int,
        razao_social: str,
        cnpj: str,
        telefone: str = "",
        email: str = "",
    ) -> Fornecedor:
        self._exigir_escrita(usuario)
        razao_valida = _exigir_texto(razao_social, "Razão social")
        cnpj_valido = _normalizar_cnpj(cnpj)
        with self._banco.transacao() as conexao:
            atualizado = self._fornecedores.atualizar(
                conexao,
                fornecedor_id=fornecedor_id,
                razao_social=razao_valida,
                cnpj=cnpj_valido,
                telefone=telefone.strip(),
                email=email.strip().lower(),
            )
            if not atualizado:
                raise ErroEntidadeNaoEncontrada("Fornecedor não encontrado.")
            return atualizado

    def alterar_status_fornecedor(
        self,
        usuario: Usuario,
        fornecedor_id: int,
        ativo: bool,
    ) -> Fornecedor:
        self._exigir_escrita(usuario)
        with self._banco.transacao() as conexao:
            atualizado = self._fornecedores.alterar_status(
                conexao, fornecedor_id, ativo
            )
            if not atualizado:
                raise ErroEntidadeNaoEncontrada("Fornecedor não encontrado.")
            return atualizado

    def listar_produtos(
        self,
        usuario: Usuario,
        tipo: TipoProduto | None = None,
        apenas_ativos: bool = False,
    ) -> list[Produto]:
        self._exigir_leitura(usuario)
        with self._banco.consulta() as conexao:
            return self._produtos.listar(
                conexao, tipo=tipo, apenas_ativos=apenas_ativos
            )

    def _validar_categoria(
        self,
        conexao: psycopg.Connection[dict[str, Any]],
        categoria_id: int,
        tipo_esperado: TipoCategoria,
    ) -> None:
        categoria = self._categorias.buscar_por_id(conexao, categoria_id)
        if not categoria or not categoria.ativo or categoria.tipo != tipo_esperado:
            raise ErroValidacao(
                f"Categoria de {tipo_esperado.value.lower()} inválida ou inativa."
            )

    @staticmethod
    def _validar_campos_produto(
        sku: str,
        nome: str,
        unidade: str,
        preco_custo: Decimal,
        preco_venda: Decimal,
        estoque_minimo: int,
    ) -> tuple[str, str, str, Decimal, Decimal]:
        sku_valido = _exigir_texto(sku, "SKU").upper()
        nome_valido = _exigir_texto(nome, "Nome do produto")
        unidade_valida = _exigir_texto(unidade, "Unidade").upper()
        if unidade_valida not in UNIDADES_PRODUTO:
            raise ErroValidacao(
                f"Unidade inválida. Use uma de: {', '.join(UNIDADES_PRODUTO)}."
            )
        custo_valido = _normalizar_monetario(preco_custo, "Preço de custo")
        venda_valida = _normalizar_monetario(preco_venda, "Preço de venda")
        if estoque_minimo < 0:
            raise ErroValidacao("Estoque mínimo não pode ser negativo.")
        return sku_valido, nome_valido, unidade_valida, custo_valido, venda_valida

    def criar_produto(
        self,
        usuario: Usuario,
        sku: str,
        nome: str,
        tipo: TipoProduto,
        categoria_id: int,
        unidade: str,
        preco_custo: Decimal,
        preco_venda: Decimal,
        estoque_minimo: int,
        localizacao: str = "",
    ) -> Produto:
        self._exigir_escrita(usuario)
        sku_valido, nome_valido, unidade_valida, custo_valido, venda_valida = (
            self._validar_campos_produto(
                sku, nome, unidade, preco_custo, preco_venda, estoque_minimo
            )
        )
        with self._banco.transacao() as conexao:
            self._validar_categoria(conexao, categoria_id, TipoCategoria.PRODUTO)
            return self._produtos.criar(
                conexao,
                sku=sku_valido,
                nome=nome_valido,
                tipo=tipo,
                categoria_id=categoria_id,
                unidade=unidade_valida,
                preco_custo=custo_valido,
                preco_venda=venda_valida,
                estoque_minimo=estoque_minimo,
                localizacao=localizacao.strip(),
            )

    def atualizar_produto(
        self,
        usuario: Usuario,
        produto_id: int,
        sku: str,
        nome: str,
        tipo: TipoProduto,
        categoria_id: int,
        unidade: str,
        preco_custo: Decimal,
        preco_venda: Decimal,
        estoque_minimo: int,
        localizacao: str = "",
    ) -> Produto:
        self._exigir_escrita(usuario)
        sku_valido, nome_valido, unidade_valida, custo_valido, venda_valida = (
            self._validar_campos_produto(
                sku, nome, unidade, preco_custo, preco_venda, estoque_minimo
            )
        )
        with self._banco.transacao() as conexao:
            self._validar_categoria(conexao, categoria_id, TipoCategoria.PRODUTO)
            atualizado = self._produtos.atualizar(
                conexao,
                produto_id=produto_id,
                sku=sku_valido,
                nome=nome_valido,
                tipo=tipo,
                categoria_id=categoria_id,
                unidade=unidade_valida,
                preco_custo=custo_valido,
                preco_venda=venda_valida,
                estoque_minimo=estoque_minimo,
                localizacao=localizacao.strip(),
            )
            if not atualizado:
                raise ErroEntidadeNaoEncontrada("Produto não encontrado.")
            return atualizado

    def alterar_status_produto(
        self,
        usuario: Usuario,
        produto_id: int,
        ativo: bool,
    ) -> Produto:
        self._exigir_escrita(usuario)
        with self._banco.transacao() as conexao:
            atualizado = self._produtos.alterar_status(conexao, produto_id, ativo)
            if not atualizado:
                raise ErroEntidadeNaoEncontrada("Produto não encontrado.")
            return atualizado

    def listar_servicos(
        self,
        usuario: Usuario,
        apenas_ativos: bool = False,
    ) -> list[Servico]:
        self._exigir_leitura(usuario)
        with self._banco.consulta() as conexao:
            return self._servicos.listar(conexao, apenas_ativos=apenas_ativos)

    def criar_servico(
        self,
        usuario: Usuario,
        nome: str,
        categoria_id: int,
        valor_padrao: Decimal,
        duracao_minutos: int,
    ) -> Servico:
        self._exigir_escrita(usuario)
        nome_valido = _exigir_texto(nome, "Nome do serviço")
        valor_valido = _normalizar_monetario(valor_padrao, "Valor padrão")
        if duracao_minutos <= 0:
            raise ErroValidacao("Duração do serviço deve ser maior que zero.")
        with self._banco.transacao() as conexao:
            self._validar_categoria(conexao, categoria_id, TipoCategoria.SERVICO)
            return self._servicos.criar(
                conexao,
                nome=nome_valido,
                categoria_id=categoria_id,
                valor_padrao=valor_valido,
                duracao_minutos=duracao_minutos,
            )

    def atualizar_servico(
        self,
        usuario: Usuario,
        servico_id: int,
        nome: str,
        categoria_id: int,
        valor_padrao: Decimal,
        duracao_minutos: int,
    ) -> Servico:
        self._exigir_escrita(usuario)
        nome_valido = _exigir_texto(nome, "Nome do serviço")
        valor_valido = _normalizar_monetario(valor_padrao, "Valor padrão")
        if duracao_minutos <= 0:
            raise ErroValidacao("Duração do serviço deve ser maior que zero.")
        with self._banco.transacao() as conexao:
            self._validar_categoria(conexao, categoria_id, TipoCategoria.SERVICO)
            atualizado = self._servicos.atualizar(
                conexao,
                servico_id=servico_id,
                nome=nome_valido,
                categoria_id=categoria_id,
                valor_padrao=valor_valido,
                duracao_minutos=duracao_minutos,
            )
            if not atualizado:
                raise ErroEntidadeNaoEncontrada("Serviço não encontrado.")
            return atualizado

    def alterar_status_servico(
        self,
        usuario: Usuario,
        servico_id: int,
        ativo: bool,
    ) -> Servico:
        self._exigir_escrita(usuario)
        with self._banco.transacao() as conexao:
            atualizado = self._servicos.alterar_status(conexao, servico_id, ativo)
            if not atualizado:
                raise ErroEntidadeNaoEncontrada("Serviço não encontrado.")
            return atualizado
