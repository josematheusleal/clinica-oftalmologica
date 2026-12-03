import sys
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from src.core.constants import ZERO_DECIMAL
from src.core.enums import (
    CategoriaFinanceira,
    FormaPagamento,
    OrigemOperacao,
    PerfilUsuario,
    StatusAtendimento,
    StatusCompra,
    StatusContaFinanceira,
    StatusVenda,
    TipoContaFinanceira,
    TipoLancamentoCaixa,
    TipoMovimentacaoEstoque,
    TipoProduto,
)
from src.domain.models import (
    Atendimento,
    Compra,
    ContaFinanceira,
    Convenio,
    Fornecedor,
    InsumoAtendimento,
    ItemCompra,
    ItemVenda,
    LancamentoCaixa,
    MovimentacaoEstoque,
    Paciente,
    Produto,
    Profissional,
    Servico,
    Usuario,
    Venda,
)
from src.services.atendimento_service import AtendimentoService
from src.services.auth_service import AuthService
from src.services.compra_service import CompraService
from src.services.estoque_service import EstoqueService
from src.services.financeiro_service import FinanceiroService
from src.services.venda_service import VendaService


class BancoFalso:
    @contextmanager
    def consulta(self) -> Iterator[None]:
        yield None

    @contextmanager
    def transacao(self) -> Iterator[None]:
        yield None


class UsuarioRepoMemoria:
    def __init__(self, itens: dict[int, Usuario]) -> None:
        self._itens = itens
        self._proximo_id = max(itens.keys(), default=0) + 1

    def buscar_por_id(self, conexao: Any, usuario_id: int) -> Usuario | None:
        return self._itens.get(usuario_id)

    def buscar_por_email(self, conexao: Any, email: str) -> Usuario | None:
        alvo = email.strip().lower()
        for usuario in self._itens.values():
            if usuario.email.lower() == alvo:
                return usuario
        return None

    def listar_todos(self, conexao: Any) -> list[Usuario]:
        return sorted(self._itens.values(), key=lambda u: u.nome)

    def criar(
        self,
        conexao: Any,
        email: str,
        nome: str,
        perfil: PerfilUsuario,
    ) -> Usuario:
        novo = Usuario(
            id=self._proximo_id,
            email=email.strip().lower(),
            nome=nome.strip(),
            perfil=perfil,
            ativo=True,
            criado_em=datetime.now(timezone.utc),
        )
        self._itens[novo.id] = novo
        self._proximo_id += 1
        return novo

    def atualizar_nome(
        self,
        conexao: Any,
        usuario_id: int,
        nome: str,
    ) -> Usuario | None:
        atual = self._itens.get(usuario_id)
        if not atual:
            return None
        atualizado = replace(atual, nome=nome.strip())
        self._itens[usuario_id] = atualizado
        return atualizado

    def atualizar_perfil(
        self,
        conexao: Any,
        usuario_id: int,
        perfil: PerfilUsuario,
    ) -> Usuario | None:
        atual = self._itens.get(usuario_id)
        if not atual:
            return None
        atualizado = replace(atual, perfil=perfil)
        self._itens[usuario_id] = atualizado
        return atualizado

    def atualizar_status(
        self,
        conexao: Any,
        usuario_id: int,
        ativo: bool,
    ) -> Usuario | None:
        atual = self._itens.get(usuario_id)
        if not atual:
            return None
        atualizado = replace(atual, ativo=ativo)
        self._itens[usuario_id] = atualizado
        return atualizado


class ConvenioRepoMemoria:
    def __init__(self, itens: dict[int, Convenio]) -> None:
        self._itens = itens

    def buscar_por_id(self, conexao: Any, convenio_id: int) -> Convenio | None:
        return self._itens.get(convenio_id)


class PacienteRepoMemoria:
    def __init__(self, itens: dict[int, Paciente]) -> None:
        self._itens = itens

    def buscar_por_id(self, conexao: Any, paciente_id: int) -> Paciente | None:
        return self._itens.get(paciente_id)


class ProfissionalRepoMemoria:
    def __init__(self, itens: dict[int, Profissional]) -> None:
        self._itens = itens

    def buscar_por_id(self, conexao: Any, profissional_id: int) -> Profissional | None:
        return self._itens.get(profissional_id)


class FornecedorRepoMemoria:
    def __init__(self, itens: dict[int, Fornecedor]) -> None:
        self._itens = itens

    def buscar_por_id(self, conexao: Any, fornecedor_id: int) -> Fornecedor | None:
        return self._itens.get(fornecedor_id)


class ServicoRepoMemoria:
    def __init__(self, itens: dict[int, Servico]) -> None:
        self._itens = itens

    def buscar_por_id(self, conexao: Any, servico_id: int) -> Servico | None:
        return self._itens.get(servico_id)


class ProdutoRepoMemoria:
    def __init__(self, itens: dict[int, Produto]) -> None:
        self._itens = itens

    def listar(
        self,
        conexao: Any,
        tipo: TipoProduto | None = None,
        apenas_ativos: bool = False,
    ) -> list[Produto]:
        resultado = list(self._itens.values())
        if tipo is not None:
            resultado = [p for p in resultado if p.tipo == tipo]
        if apenas_ativos:
            resultado = [p for p in resultado if p.ativo]
        return sorted(resultado, key=lambda p: p.nome)

    def listar_abaixo_do_minimo(self, conexao: Any) -> list[Produto]:
        return [
            p
            for p in self._itens.values()
            if p.ativo and p.estoque_atual <= p.estoque_minimo
        ]

    def buscar_por_id(self, conexao: Any, produto_id: int) -> Produto | None:
        return self._itens.get(produto_id)

    def buscar_por_id_com_trava(
        self,
        conexao: Any,
        produto_id: int,
    ) -> Produto | None:
        return self._itens.get(produto_id)

    def atualizar_estoque(
        self,
        conexao: Any,
        produto_id: int,
        novo_estoque: int,
        novo_preco_custo: Decimal | None = None,
    ) -> None:
        atual = self._itens[produto_id]
        preco_custo = (
            novo_preco_custo if novo_preco_custo is not None else atual.preco_custo
        )
        self._itens[produto_id] = replace(
            atual, estoque_atual=novo_estoque, preco_custo=preco_custo
        )


class MovimentacaoRepoMemoria:
    def __init__(self, produtos: ProdutoRepoMemoria) -> None:
        self._itens: list[MovimentacaoEstoque] = []
        self._produtos = produtos
        self._proximo_id = 1

    def registrar(
        self,
        conexao: Any,
        produto_id: int,
        tipo: TipoMovimentacaoEstoque,
        quantidade: int,
        saldo_anterior: int,
        saldo_posterior: int,
        origem_tipo: OrigemOperacao,
        origem_id: int | None,
        motivo: str,
        usuario_id: int,
        criado_em: datetime | None = None,
    ) -> MovimentacaoEstoque:
        produto = self._produtos.buscar_por_id(conexao, produto_id)
        mov = MovimentacaoEstoque(
            id=self._proximo_id,
            produto_id=produto_id,
            tipo=tipo,
            quantidade=quantidade,
            saldo_anterior=saldo_anterior,
            saldo_posterior=saldo_posterior,
            origem_tipo=origem_tipo,
            origem_id=origem_id,
            motivo=motivo,
            usuario_id=usuario_id,
            criado_em=criado_em or datetime.now(timezone.utc),
            produto_nome=produto.nome if produto else "",
        )
        self._itens.append(mov)
        self._proximo_id += 1
        return mov

    def listar(
        self,
        conexao: Any,
        produto_id: int | None = None,
        tipo: TipoMovimentacaoEstoque | None = None,
        limite: int = 200,
    ) -> list[MovimentacaoEstoque]:
        resultado = self._itens
        if produto_id is not None:
            resultado = [m for m in resultado if m.produto_id == produto_id]
        if tipo is not None:
            resultado = [m for m in resultado if m.tipo == tipo]
        return list(reversed(resultado))[:limite]


class ContaRepoMemoria:
    def __init__(self) -> None:
        self._itens: dict[int, ContaFinanceira] = {}
        self._proximo_id = 1

    def buscar_por_id(self, conexao: Any, conta_id: int) -> ContaFinanceira | None:
        return self._itens.get(conta_id)

    def buscar_por_id_com_trava(
        self,
        conexao: Any,
        conta_id: int,
    ) -> ContaFinanceira | None:
        return self._itens.get(conta_id)

    def buscar_por_origem(
        self,
        conexao: Any,
        origem_tipo: OrigemOperacao,
        origem_id: int,
    ) -> list[ContaFinanceira]:
        return [
            c
            for c in self._itens.values()
            if c.origem_tipo == origem_tipo and c.origem_id == origem_id
        ]

    def criar(
        self,
        conexao: Any,
        tipo: TipoContaFinanceira,
        descricao: str,
        categoria: CategoriaFinanceira,
        valor: Decimal,
        data_vencimento: date,
        origem_tipo: OrigemOperacao,
        origem_id: int | None,
        usuario_id: int,
        criado_em: datetime | None = None,
    ) -> ContaFinanceira:
        conta = ContaFinanceira(
            id=self._proximo_id,
            tipo=tipo,
            descricao=descricao,
            categoria=categoria,
            valor=valor,
            data_vencimento=data_vencimento,
            status=StatusContaFinanceira.ABERTA,
            origem_tipo=origem_tipo,
            origem_id=origem_id,
            usuario_id=usuario_id,
            criado_em=criado_em or datetime.now(timezone.utc),
            quitada_em=None,
        )
        self._itens[conta.id] = conta
        self._proximo_id += 1
        return conta

    def listar(
        self,
        conexao: Any,
        tipo: TipoContaFinanceira | None = None,
        status: StatusContaFinanceira | None = None,
        limite: int = 200,
    ) -> list[ContaFinanceira]:
        resultado = list(self._itens.values())
        if tipo is not None:
            resultado = [c for c in resultado if c.tipo == tipo]
        if status is not None:
            resultado = [c for c in resultado if c.status == status]
        return resultado[:limite]

    def marcar_como_paga(
        self,
        conexao: Any,
        conta_id: int,
        quitada_em: datetime | None = None,
    ) -> ContaFinanceira | None:
        atual = self._itens.get(conta_id)
        if not atual:
            return None
        atualizada = replace(
            atual,
            status=StatusContaFinanceira.PAGA,
            quitada_em=quitada_em or datetime.now(timezone.utc),
        )
        self._itens[conta_id] = atualizada
        return atualizada

    def cancelar(self, conexao: Any, conta_id: int) -> ContaFinanceira | None:
        atual = self._itens.get(conta_id)
        if not atual:
            return None
        atualizada = replace(atual, status=StatusContaFinanceira.CANCELADA)
        self._itens[conta_id] = atualizada
        return atualizada

    def somar_abertas_por_tipo(self, conexao: Any) -> tuple[Decimal, Decimal]:
        receber = sum(
            (
                c.valor
                for c in self._itens.values()
                if c.status == StatusContaFinanceira.ABERTA
                and c.tipo == TipoContaFinanceira.RECEBER
            ),
            ZERO_DECIMAL,
        )
        pagar = sum(
            (
                c.valor
                for c in self._itens.values()
                if c.status == StatusContaFinanceira.ABERTA
                and c.tipo == TipoContaFinanceira.PAGAR
            ),
            ZERO_DECIMAL,
        )
        return receber, pagar


class LancamentoRepoMemoria:
    def __init__(self) -> None:
        self._itens: dict[int, LancamentoCaixa] = {}
        self._proximo_id = 1

    def buscar_por_id(
        self,
        conexao: Any,
        lancamento_id: int,
    ) -> LancamentoCaixa | None:
        return self._itens.get(lancamento_id)

    def buscar_por_conta(self, conexao: Any, conta_id: int) -> list[LancamentoCaixa]:
        return [l for l in self._itens.values() if l.conta_id == conta_id]

    def possui_estorno(self, conexao: Any, lancamento_id: int) -> bool:
        return any(
            l.lancamento_estornado_id == lancamento_id for l in self._itens.values()
        )

    def criar(
        self,
        conexao: Any,
        tipo: TipoLancamentoCaixa,
        valor: Decimal,
        forma_pagamento: FormaPagamento,
        descricao: str,
        usuario_id: int,
        conta_id: int | None = None,
        lancamento_estornado_id: int | None = None,
        criado_em: datetime | None = None,
    ) -> LancamentoCaixa:
        lancamento = LancamentoCaixa(
            id=self._proximo_id,
            conta_id=conta_id,
            lancamento_estornado_id=lancamento_estornado_id,
            tipo=tipo,
            valor=valor,
            forma_pagamento=forma_pagamento,
            descricao=descricao,
            usuario_id=usuario_id,
            criado_em=criado_em or datetime.now(timezone.utc),
        )
        self._itens[lancamento.id] = lancamento
        self._proximo_id += 1
        return lancamento

    def listar(
        self,
        conexao: Any,
        tipo: TipoLancamentoCaixa | None = None,
        limite: int = 200,
    ) -> list[LancamentoCaixa]:
        resultado = list(self._itens.values())
        if tipo is not None:
            resultado = [l for l in resultado if l.tipo == tipo]
        return list(reversed(resultado))[:limite]

    def calcular_totais(self, conexao: Any) -> tuple[Decimal, Decimal]:
        entradas = ZERO_DECIMAL
        saidas = ZERO_DECIMAL
        for lanc in self._itens.values():
            if lanc.tipo == TipoLancamentoCaixa.ENTRADA:
                entradas += lanc.valor
            elif lanc.tipo == TipoLancamentoCaixa.ESTORNO_ENTRADA:
                entradas -= lanc.valor
            elif lanc.tipo == TipoLancamentoCaixa.SAIDA:
                saidas += lanc.valor
            elif lanc.tipo == TipoLancamentoCaixa.ESTORNO_SAIDA:
                saidas -= lanc.valor
        return entradas, saidas


class CompraRepoMemoria:
    def __init__(
        self,
        fornecedores: FornecedorRepoMemoria,
        produtos: ProdutoRepoMemoria,
    ) -> None:
        self._compras: dict[int, Compra] = {}
        self._itens: dict[int, list[ItemCompra]] = {}
        self._fornecedores = fornecedores
        self._produtos = produtos
        self._proximo_id = 1
        self._proximo_item_id = 1

    def buscar_por_id(self, conexao: Any, compra_id: int) -> Compra | None:
        compra = self._compras.get(compra_id)
        if not compra:
            return None
        return replace(compra, itens=tuple(self._itens.get(compra_id, [])))

    def buscar_por_id_com_trava(self, conexao: Any, compra_id: int) -> Compra | None:
        return self.buscar_por_id(conexao, compra_id)

    def criar(
        self,
        conexao: Any,
        fornecedor_id: int,
        valor_total: Decimal,
        data_vencimento: date,
        observacao: str,
        usuario_id: int,
        criado_em: datetime | None = None,
    ) -> int:
        forn = self._fornecedores.buscar_por_id(conexao, fornecedor_id)
        compra_id = self._proximo_id
        self._compras[compra_id] = Compra(
            id=compra_id,
            fornecedor_id=fornecedor_id,
            status=StatusCompra.PENDENTE,
            valor_total=valor_total,
            data_vencimento=data_vencimento,
            observacao=observacao,
            usuario_id=usuario_id,
            criado_em=criado_em or datetime.now(timezone.utc),
            recebida_em=None,
            fornecedor_nome=forn.razao_social if forn else "",
        )
        self._itens[compra_id] = []
        self._proximo_id += 1
        return compra_id

    def inserir_item(
        self,
        conexao: Any,
        compra_id: int,
        produto_id: int,
        quantidade: int,
        custo_unitario: Decimal,
        subtotal: Decimal,
    ) -> None:
        prod = self._produtos.buscar_por_id(conexao, produto_id)
        self._itens[compra_id].append(
            ItemCompra(
                id=self._proximo_item_id,
                compra_id=compra_id,
                produto_id=produto_id,
                quantidade=quantidade,
                custo_unitario=custo_unitario,
                subtotal=subtotal,
                produto_nome=prod.nome if prod else "",
            )
        )
        self._proximo_item_id += 1

    def listar(
        self,
        conexao: Any,
        status: StatusCompra | None = None,
        limite: int = 200,
    ) -> list[Compra]:
        resultado = list(self._compras.values())
        if status is not None:
            resultado = [c for c in resultado if c.status == status]
        return resultado[:limite]

    def atualizar_status(
        self,
        conexao: Any,
        compra_id: int,
        novo_status: StatusCompra,
        recebida_em: datetime | None = None,
    ) -> Compra | None:
        atual = self._compras.get(compra_id)
        if not atual:
            return None
        recebida = (
            recebida_em or datetime.now(timezone.utc)
            if novo_status == StatusCompra.RECEBIDA
            else atual.recebida_em
        )
        self._compras[compra_id] = replace(
            atual, status=novo_status, recebida_em=recebida
        )
        return self.buscar_por_id(conexao, compra_id)


class VendaRepoMemoria:
    def __init__(
        self,
        pacientes: PacienteRepoMemoria,
        produtos: ProdutoRepoMemoria,
        servicos: ServicoRepoMemoria,
    ) -> None:
        self._vendas: dict[int, Venda] = {}
        self._itens: dict[int, list[ItemVenda]] = {}
        self._pacientes = pacientes
        self._produtos = produtos
        self._servicos = servicos
        self._proximo_id = 1
        self._proximo_item_id = 1

    def buscar_por_id(self, conexao: Any, venda_id: int) -> Venda | None:
        venda = self._vendas.get(venda_id)
        if not venda:
            return None
        return replace(venda, itens=tuple(self._itens.get(venda_id, [])))

    def buscar_por_id_com_trava(self, conexao: Any, venda_id: int) -> Venda | None:
        return self.buscar_por_id(conexao, venda_id)

    def criar(
        self,
        conexao: Any,
        paciente_id: int,
        subtotal: Decimal,
        desconto: Decimal,
        valor_total: Decimal,
        forma_pagamento: FormaPagamento,
        usuario_id: int,
        criado_em: datetime | None = None,
    ) -> int:
        paciente = self._pacientes.buscar_por_id(conexao, paciente_id)
        venda_id = self._proximo_id
        self._vendas[venda_id] = Venda(
            id=venda_id,
            paciente_id=paciente_id,
            status=StatusVenda.ORCAMENTO,
            subtotal=subtotal,
            desconto=desconto,
            valor_total=valor_total,
            forma_pagamento=forma_pagamento,
            usuario_id=usuario_id,
            criado_em=criado_em or datetime.now(timezone.utc),
            confirmada_em=None,
            paciente_nome=paciente.nome if paciente else "",
        )
        self._itens[venda_id] = []
        self._proximo_id += 1
        return venda_id

    def inserir_item(
        self,
        conexao: Any,
        venda_id: int,
        produto_id: int | None,
        servico_id: int | None,
        quantidade: int,
        preco_unitario: Decimal,
        subtotal: Decimal,
    ) -> None:
        descricao = ""
        if produto_id is not None:
            prod = self._produtos.buscar_por_id(conexao, produto_id)
            descricao = prod.nome if prod else ""
        elif servico_id is not None:
            serv = self._servicos.buscar_por_id(conexao, servico_id)
            descricao = serv.nome if serv else ""
        self._itens[venda_id].append(
            ItemVenda(
                id=self._proximo_item_id,
                venda_id=venda_id,
                produto_id=produto_id,
                servico_id=servico_id,
                quantidade=quantidade,
                preco_unitario=preco_unitario,
                subtotal=subtotal,
                descricao=descricao,
            )
        )
        self._proximo_item_id += 1

    def listar(
        self,
        conexao: Any,
        status: StatusVenda | None = None,
        limite: int = 200,
    ) -> list[Venda]:
        resultado = list(self._vendas.values())
        if status is not None:
            resultado = [v for v in resultado if v.status == status]
        return resultado[:limite]

    def atualizar_status(
        self,
        conexao: Any,
        venda_id: int,
        novo_status: StatusVenda,
        confirmada_em: datetime | None = None,
    ) -> Venda | None:
        atual = self._vendas.get(venda_id)
        if not atual:
            return None
        confirmada = (
            confirmada_em or datetime.now(timezone.utc)
            if novo_status == StatusVenda.CONFIRMADA
            else atual.confirmada_em
        )
        self._vendas[venda_id] = replace(
            atual, status=novo_status, confirmada_em=confirmada
        )
        return self.buscar_por_id(conexao, venda_id)


class AtendimentoRepoMemoria:
    def __init__(
        self,
        pacientes: PacienteRepoMemoria,
        profissionais: ProfissionalRepoMemoria,
        servicos: ServicoRepoMemoria,
        convenios: ConvenioRepoMemoria,
        produtos: ProdutoRepoMemoria,
    ) -> None:
        self._atendimentos: dict[int, Atendimento] = {}
        self._insumos: dict[int, list[InsumoAtendimento]] = {}
        self._pacientes = pacientes
        self._profissionais = profissionais
        self._servicos = servicos
        self._convenios = convenios
        self._produtos = produtos
        self._proximo_id = 1
        self._proximo_insumo_id = 1

    def buscar_por_id(
        self,
        conexao: Any,
        atendimento_id: int,
    ) -> Atendimento | None:
        atend = self._atendimentos.get(atendimento_id)
        if not atend:
            return None
        return replace(atend, insumos=tuple(self._insumos.get(atendimento_id, [])))

    def buscar_por_id_com_trava(
        self,
        conexao: Any,
        atendimento_id: int,
    ) -> Atendimento | None:
        return self.buscar_por_id(conexao, atendimento_id)

    def existe_conflito_agenda(
        self,
        conexao: Any,
        profissional_id: int,
        data_hora_inicio: datetime,
        data_hora_fim: datetime,
        ignorar_atendimento_id: int | None = None,
    ) -> bool:
        for atend in self._atendimentos.values():
            if atend.id == ignorar_atendimento_id:
                continue
            if (
                atend.profissional_id == profissional_id
                and atend.status == StatusAtendimento.AGENDADO
                and atend.data_hora_inicio < data_hora_fim
                and atend.data_hora_fim > data_hora_inicio
            ):
                return True
        return False

    def criar(
        self,
        conexao: Any,
        paciente_id: int,
        profissional_id: int,
        servico_id: int,
        convenio_id: int,
        data_hora_inicio: datetime,
        data_hora_fim: datetime,
        valor_cobrado: Decimal,
        observacoes: str,
        usuario_id: int,
        criado_em: datetime | None = None,
    ) -> int:
        pac = self._pacientes.buscar_por_id(conexao, paciente_id)
        prof = self._profissionais.buscar_por_id(conexao, profissional_id)
        serv = self._servicos.buscar_por_id(conexao, servico_id)
        conv = self._convenios.buscar_por_id(conexao, convenio_id)
        atendimento_id = self._proximo_id
        self._atendimentos[atendimento_id] = Atendimento(
            id=atendimento_id,
            paciente_id=paciente_id,
            profissional_id=profissional_id,
            servico_id=servico_id,
            convenio_id=convenio_id,
            data_hora_inicio=data_hora_inicio,
            data_hora_fim=data_hora_fim,
            status=StatusAtendimento.AGENDADO,
            valor_cobrado=valor_cobrado,
            observacoes=observacoes,
            usuario_id=usuario_id,
            criado_em=criado_em or datetime.now(timezone.utc),
            concluido_em=None,
            paciente_nome=pac.nome if pac else "",
            profissional_nome=prof.nome if prof else "",
            servico_nome=serv.nome if serv else "",
            convenio_nome=conv.nome if conv else "",
        )
        self._insumos[atendimento_id] = []
        self._proximo_id += 1
        return atendimento_id

    def inserir_insumo(
        self,
        conexao: Any,
        atendimento_id: int,
        produto_id: int,
        quantidade: int,
    ) -> None:
        prod = self._produtos.buscar_por_id(conexao, produto_id)
        self._insumos[atendimento_id].append(
            InsumoAtendimento(
                id=self._proximo_insumo_id,
                atendimento_id=atendimento_id,
                produto_id=produto_id,
                quantidade=quantidade,
                produto_nome=prod.nome if prod else "",
            )
        )
        self._proximo_insumo_id += 1

    def listar(
        self,
        conexao: Any,
        status: StatusAtendimento | None = None,
        profissional_id: int | None = None,
        limite: int = 200,
    ) -> list[Atendimento]:
        resultado = list(self._atendimentos.values())
        if status is not None:
            resultado = [a for a in resultado if a.status == status]
        if profissional_id is not None:
            resultado = [a for a in resultado if a.profissional_id == profissional_id]
        return resultado[:limite]

    def atualizar_status(
        self,
        conexao: Any,
        atendimento_id: int,
        novo_status: StatusAtendimento,
        observacoes: str | None = None,
        concluido_em: datetime | None = None,
    ) -> Atendimento | None:
        atual = self._atendimentos.get(atendimento_id)
        if not atual:
            return None
        obs = observacoes if observacoes is not None else atual.observacoes
        concluido = (
            concluido_em or datetime.now(timezone.utc)
            if novo_status == StatusAtendimento.CONCLUIDO
            else atual.concluido_em
        )
        self._atendimentos[atendimento_id] = replace(
            atual, status=novo_status, observacoes=obs, concluido_em=concluido
        )
        return self.buscar_por_id(conexao, atendimento_id)


@dataclass
class CenarioTeste:
    auth: AuthService
    estoque: EstoqueService
    financeiro: FinanceiroService
    compra: CompraService
    venda: VendaService
    atendimento: AtendimentoService
    admin: Usuario
    operacional: Usuario
    financeiro_usuario: Usuario
    convenio: Convenio
    paciente: Paciente
    profissional: Profissional
    fornecedor: Fornecedor
    servico: Servico
    produto_optico: Produto
    produto_insumo: Produto


@pytest.fixture
def cenario() -> CenarioTeste:
    agora = datetime.now(timezone.utc)
    admin = Usuario(1, "admin@clinica.local", "Admin", PerfilUsuario.ADMIN, True, agora)
    operacional = Usuario(
        2, "op@clinica.local", "Operacional", PerfilUsuario.OPERACIONAL, True, agora
    )
    financeiro_usuario = Usuario(
        3, "fin@clinica.local", "Financeiro", PerfilUsuario.FINANCEIRO, True, agora
    )

    convenio = Convenio(1, "Unimed", Decimal("15.00"), True, agora)
    paciente = Paciente(
        1,
        "Ana Paula",
        "111.222.333-01",
        "(81) 99999-0001",
        "ana@email.com",
        date(1990, 1, 1),
        convenio.id,
        True,
        agora,
        convenio.nome,
    )
    profissional = Profissional(
        1, "Dra. Camila", "CRM-PE 14210", "Oftalmologia", True, agora
    )
    fornecedor = Fornecedor(
        1, "Óptica Brasil", "12.345.678/0001-90", "(81) 3221-1010", "f@optica.com", True, agora
    )
    servico = Servico(
        1, "Consulta Completa", 5, Decimal("200.00"), 30, True, agora, "Consultas"
    )
    produto_optico = Produto(
        1,
        "ARM-001",
        "Armação Clássica",
        TipoProduto.OPTICO,
        1,
        "UN",
        Decimal("100.00"),
        Decimal("300.00"),
        0,
        2,
        "Vitrine A1",
        True,
        agora,
        "Armações",
    )
    produto_insumo = Produto(
        2,
        "INS-001",
        "Colírio Midriático",
        TipoProduto.INSUMO,
        4,
        "FR",
        Decimal("20.00"),
        Decimal("0.00"),
        0,
        5,
        "Armário 1",
        True,
        agora,
        "Insumos Clínicos",
    )

    banco = BancoFalso()
    usuario_repo = UsuarioRepoMemoria(
        {1: admin, 2: operacional, 3: financeiro_usuario}
    )
    convenio_repo = ConvenioRepoMemoria({1: convenio})
    paciente_repo = PacienteRepoMemoria({1: paciente})
    profissional_repo = ProfissionalRepoMemoria({1: profissional})
    fornecedor_repo = FornecedorRepoMemoria({1: fornecedor})
    servico_repo = ServicoRepoMemoria({1: servico})
    produto_repo = ProdutoRepoMemoria({1: produto_optico, 2: produto_insumo})
    mov_repo = MovimentacaoRepoMemoria(produto_repo)
    conta_repo = ContaRepoMemoria()
    lanc_repo = LancamentoRepoMemoria()
    compra_repo = CompraRepoMemoria(fornecedor_repo, produto_repo)
    venda_repo = VendaRepoMemoria(paciente_repo, produto_repo, servico_repo)
    atend_repo = AtendimentoRepoMemoria(
        paciente_repo, profissional_repo, servico_repo, convenio_repo, produto_repo
    )

    auth = AuthService(banco, usuario_repository=usuario_repo)
    estoque = EstoqueService(
        banco, auth, produtos=produto_repo, movimentacoes=mov_repo
    )
    financeiro = FinanceiroService(
        banco, auth, contas=conta_repo, lancamentos=lanc_repo
    )
    compra = CompraService(
        banco,
        auth,
        estoque,
        financeiro,
        compras=compra_repo,
        fornecedores=fornecedor_repo,
        produtos=produto_repo,
    )
    venda = VendaService(
        banco,
        auth,
        estoque,
        financeiro,
        vendas=venda_repo,
        pacientes=paciente_repo,
        produtos=produto_repo,
        servicos=servico_repo,
    )
    atendimento = AtendimentoService(
        banco,
        auth,
        estoque,
        financeiro,
        atendimentos=atend_repo,
        pacientes=paciente_repo,
        profissionais=profissional_repo,
        servicos=servico_repo,
        convenios=convenio_repo,
    )

    return CenarioTeste(
        auth=auth,
        estoque=estoque,
        financeiro=financeiro,
        compra=compra,
        venda=venda,
        atendimento=atendimento,
        admin=admin,
        operacional=operacional,
        financeiro_usuario=financeiro_usuario,
        convenio=convenio,
        paciente=paciente,
        profissional=profissional,
        fornecedor=fornecedor,
        servico=servico,
        produto_optico=produto_optico,
        produto_insumo=produto_insumo,
    )
