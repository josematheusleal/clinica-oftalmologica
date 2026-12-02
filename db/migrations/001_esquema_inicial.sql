CREATE TABLE IF NOT EXISTS usuarios (
    id BIGSERIAL PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    nome VARCHAR(150) NOT NULL,
    perfil VARCHAR(20) NOT NULL DEFAULT 'ADMIN' CHECK (perfil IN ('ADMIN', 'OPERACIONAL', 'FINANCEIRO')),
    ativo BOOLEAN NOT NULL DEFAULT TRUE,
    criado_em TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS convenios (
    id BIGSERIAL PRIMARY KEY,
    nome VARCHAR(120) NOT NULL UNIQUE,
    desconto_percentual NUMERIC(5, 2) NOT NULL DEFAULT 0 CHECK (desconto_percentual >= 0 AND desconto_percentual <= 100),
    ativo BOOLEAN NOT NULL DEFAULT TRUE,
    criado_em TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS pacientes (
    id BIGSERIAL PRIMARY KEY,
    nome VARCHAR(150) NOT NULL,
    cpf VARCHAR(14) NOT NULL UNIQUE,
    telefone VARCHAR(30) NOT NULL DEFAULT '',
    email VARCHAR(255) NOT NULL DEFAULT '',
    data_nascimento DATE,
    convenio_id BIGINT NOT NULL REFERENCES convenios(id),
    ativo BOOLEAN NOT NULL DEFAULT TRUE,
    criado_em TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS profissionais (
    id BIGSERIAL PRIMARY KEY,
    nome VARCHAR(150) NOT NULL,
    registro_conselho VARCHAR(40) NOT NULL UNIQUE,
    especialidade VARCHAR(120) NOT NULL,
    ativo BOOLEAN NOT NULL DEFAULT TRUE,
    criado_em TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS fornecedores (
    id BIGSERIAL PRIMARY KEY,
    razao_social VARCHAR(180) NOT NULL,
    cnpj VARCHAR(18) NOT NULL UNIQUE,
    telefone VARCHAR(30) NOT NULL DEFAULT '',
    email VARCHAR(255) NOT NULL DEFAULT '',
    ativo BOOLEAN NOT NULL DEFAULT TRUE,
    criado_em TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS categorias (
    id BIGSERIAL PRIMARY KEY,
    nome VARCHAR(100) NOT NULL UNIQUE,
    tipo VARCHAR(20) NOT NULL CHECK (tipo IN ('PRODUTO', 'SERVICO')),
    ativo BOOLEAN NOT NULL DEFAULT TRUE,
    criado_em TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS produtos (
    id BIGSERIAL PRIMARY KEY,
    sku VARCHAR(50) NOT NULL UNIQUE,
    nome VARCHAR(160) NOT NULL,
    tipo VARCHAR(20) NOT NULL CHECK (tipo IN ('OPTICO', 'INSUMO')),
    categoria_id BIGINT NOT NULL REFERENCES categorias(id),
    unidade VARCHAR(15) NOT NULL DEFAULT 'UN',
    preco_custo NUMERIC(12, 2) NOT NULL DEFAULT 0 CHECK (preco_custo >= 0),
    preco_venda NUMERIC(12, 2) NOT NULL DEFAULT 0 CHECK (preco_venda >= 0),
    estoque_atual INTEGER NOT NULL DEFAULT 0 CHECK (estoque_atual >= 0),
    estoque_minimo INTEGER NOT NULL DEFAULT 0 CHECK (estoque_minimo >= 0),
    localizacao VARCHAR(80) NOT NULL DEFAULT '',
    ativo BOOLEAN NOT NULL DEFAULT TRUE,
    criado_em TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS servicos (
    id BIGSERIAL PRIMARY KEY,
    nome VARCHAR(160) NOT NULL UNIQUE,
    categoria_id BIGINT NOT NULL REFERENCES categorias(id),
    valor_padrao NUMERIC(12, 2) NOT NULL CHECK (valor_padrao >= 0),
    duracao_minutos INTEGER NOT NULL DEFAULT 30 CHECK (duracao_minutos > 0),
    ativo BOOLEAN NOT NULL DEFAULT TRUE,
    criado_em TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS movimentacoes_estoque (
    id BIGSERIAL PRIMARY KEY,
    produto_id BIGINT NOT NULL REFERENCES produtos(id),
    tipo VARCHAR(30) NOT NULL CHECK (
        tipo IN (
            'ENTRADA_COMPRA',
            'SAIDA_VENDA',
            'CONSUMO_ATENDIMENTO',
            'AJUSTE_ENTRADA',
            'AJUSTE_SAIDA',
            'ESTORNO'
        )
    ),
    quantidade INTEGER NOT NULL CHECK (quantidade > 0),
    saldo_anterior INTEGER NOT NULL CHECK (saldo_anterior >= 0),
    saldo_posterior INTEGER NOT NULL CHECK (saldo_posterior >= 0),
    origem_tipo VARCHAR(20) NOT NULL CHECK (origem_tipo IN ('COMPRA', 'VENDA', 'ATENDIMENTO', 'AJUSTE')),
    origem_id BIGINT,
    motivo VARCHAR(255) NOT NULL DEFAULT '',
    usuario_id BIGINT NOT NULL REFERENCES usuarios(id),
    criado_em TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS compras (
    id BIGSERIAL PRIMARY KEY,
    fornecedor_id BIGINT NOT NULL REFERENCES fornecedores(id),
    status VARCHAR(20) NOT NULL DEFAULT 'PENDENTE' CHECK (status IN ('PENDENTE', 'RECEBIDA', 'CANCELADA')),
    valor_total NUMERIC(12, 2) NOT NULL CHECK (valor_total >= 0),
    data_vencimento DATE NOT NULL,
    observacao VARCHAR(255) NOT NULL DEFAULT '',
    usuario_id BIGINT NOT NULL REFERENCES usuarios(id),
    criado_em TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    recebida_em TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS itens_compra (
    id BIGSERIAL PRIMARY KEY,
    compra_id BIGINT NOT NULL REFERENCES compras(id) ON DELETE RESTRICT,
    produto_id BIGINT NOT NULL REFERENCES produtos(id),
    quantidade INTEGER NOT NULL CHECK (quantidade > 0),
    custo_unitario NUMERIC(12, 2) NOT NULL CHECK (custo_unitario >= 0),
    subtotal NUMERIC(12, 2) NOT NULL CHECK (subtotal >= 0)
);

CREATE TABLE IF NOT EXISTS vendas (
    id BIGSERIAL PRIMARY KEY,
    paciente_id BIGINT NOT NULL REFERENCES pacientes(id),
    status VARCHAR(20) NOT NULL DEFAULT 'ORCAMENTO' CHECK (status IN ('ORCAMENTO', 'CONFIRMADA', 'CANCELADA')),
    subtotal NUMERIC(12, 2) NOT NULL CHECK (subtotal >= 0),
    desconto NUMERIC(12, 2) NOT NULL DEFAULT 0 CHECK (desconto >= 0),
    valor_total NUMERIC(12, 2) NOT NULL CHECK (valor_total >= 0),
    forma_pagamento VARCHAR(20) NOT NULL CHECK (
        forma_pagamento IN ('DINHEIRO', 'PIX', 'CARTAO_CREDITO', 'CARTAO_DEBITO', 'CONVENIO')
    ),
    usuario_id BIGINT NOT NULL REFERENCES usuarios(id),
    criado_em TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    confirmada_em TIMESTAMPTZ,
    CHECK (desconto <= subtotal)
);

CREATE TABLE IF NOT EXISTS itens_venda (
    id BIGSERIAL PRIMARY KEY,
    venda_id BIGINT NOT NULL REFERENCES vendas(id) ON DELETE RESTRICT,
    produto_id BIGINT REFERENCES produtos(id),
    servico_id BIGINT REFERENCES servicos(id),
    quantidade INTEGER NOT NULL CHECK (quantidade > 0),
    preco_unitario NUMERIC(12, 2) NOT NULL CHECK (preco_unitario >= 0),
    subtotal NUMERIC(12, 2) NOT NULL CHECK (subtotal >= 0),
    CHECK (
        (produto_id IS NOT NULL AND servico_id IS NULL)
        OR (produto_id IS NULL AND servico_id IS NOT NULL)
    )
);

CREATE TABLE IF NOT EXISTS atendimentos (
    id BIGSERIAL PRIMARY KEY,
    paciente_id BIGINT NOT NULL REFERENCES pacientes(id),
    profissional_id BIGINT NOT NULL REFERENCES profissionais(id),
    servico_id BIGINT NOT NULL REFERENCES servicos(id),
    convenio_id BIGINT NOT NULL REFERENCES convenios(id),
    data_hora_inicio TIMESTAMPTZ NOT NULL,
    data_hora_fim TIMESTAMPTZ NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'AGENDADO' CHECK (status IN ('AGENDADO', 'CONCLUIDO', 'CANCELADO')),
    valor_cobrado NUMERIC(12, 2) NOT NULL CHECK (valor_cobrado >= 0),
    observacoes TEXT NOT NULL DEFAULT '',
    usuario_id BIGINT NOT NULL REFERENCES usuarios(id),
    criado_em TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    concluido_em TIMESTAMPTZ,
    CHECK (data_hora_fim > data_hora_inicio)
);

CREATE TABLE IF NOT EXISTS insumos_atendimento (
    id BIGSERIAL PRIMARY KEY,
    atendimento_id BIGINT NOT NULL REFERENCES atendimentos(id) ON DELETE RESTRICT,
    produto_id BIGINT NOT NULL REFERENCES produtos(id),
    quantidade INTEGER NOT NULL CHECK (quantidade > 0)
);

CREATE TABLE IF NOT EXISTS contas_financeiras (
    id BIGSERIAL PRIMARY KEY,
    tipo VARCHAR(15) NOT NULL CHECK (tipo IN ('PAGAR', 'RECEBER')),
    descricao VARCHAR(255) NOT NULL,
    categoria VARCHAR(30) NOT NULL CHECK (
        categoria IN (
            'COMPRA_ESTOQUE',
            'VENDA_OPTICA',
            'ATENDIMENTO_CLINICO',
            'DESPESA_OPERACIONAL',
            'OUTRAS_RECEITAS'
        )
    ),
    valor NUMERIC(12, 2) NOT NULL CHECK (valor > 0),
    data_vencimento DATE NOT NULL,
    status VARCHAR(15) NOT NULL DEFAULT 'ABERTA' CHECK (status IN ('ABERTA', 'PAGA', 'CANCELADA')),
    origem_tipo VARCHAR(20) NOT NULL CHECK (origem_tipo IN ('COMPRA', 'VENDA', 'ATENDIMENTO', 'MANUAL')),
    origem_id BIGINT,
    usuario_id BIGINT NOT NULL REFERENCES usuarios(id),
    criado_em TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    quitada_em TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS lancamentos_caixa (
    id BIGSERIAL PRIMARY KEY,
    conta_id BIGINT REFERENCES contas_financeiras(id),
    lancamento_estornado_id BIGINT UNIQUE REFERENCES lancamentos_caixa(id),
    tipo VARCHAR(20) NOT NULL CHECK (tipo IN ('ENTRADA', 'SAIDA', 'ESTORNO_ENTRADA', 'ESTORNO_SAIDA')),
    valor NUMERIC(12, 2) NOT NULL CHECK (valor > 0),
    forma_pagamento VARCHAR(20) NOT NULL CHECK (
        forma_pagamento IN ('DINHEIRO', 'PIX', 'CARTAO_CREDITO', 'CARTAO_DEBITO', 'CONVENIO', 'TRANSFERENCIA')
    ),
    descricao VARCHAR(255) NOT NULL,
    usuario_id BIGINT NOT NULL REFERENCES usuarios(id),
    criado_em TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_pacientes_convenio ON pacientes(convenio_id);
CREATE INDEX IF NOT EXISTS idx_produtos_categoria ON produtos(categoria_id);
CREATE INDEX IF NOT EXISTS idx_produtos_tipo ON produtos(tipo);
CREATE INDEX IF NOT EXISTS idx_servicos_categoria ON servicos(categoria_id);
CREATE INDEX IF NOT EXISTS idx_movimentacoes_produto_data ON movimentacoes_estoque(produto_id, criado_em DESC);
CREATE INDEX IF NOT EXISTS idx_movimentacoes_data ON movimentacoes_estoque(criado_em);
CREATE INDEX IF NOT EXISTS idx_compras_fornecedor ON compras(fornecedor_id);
CREATE INDEX IF NOT EXISTS idx_compras_status_data ON compras(status, criado_em DESC);
CREATE INDEX IF NOT EXISTS idx_itens_compra_compra ON itens_compra(compra_id);
CREATE INDEX IF NOT EXISTS idx_vendas_paciente ON vendas(paciente_id);
CREATE INDEX IF NOT EXISTS idx_vendas_status_data ON vendas(status, criado_em DESC);
CREATE INDEX IF NOT EXISTS idx_itens_venda_venda ON itens_venda(venda_id);
CREATE INDEX IF NOT EXISTS idx_atendimentos_profissional_periodo ON atendimentos(profissional_id, data_hora_inicio, data_hora_fim);
CREATE INDEX IF NOT EXISTS idx_atendimentos_paciente ON atendimentos(paciente_id);
CREATE INDEX IF NOT EXISTS idx_atendimentos_status_data ON atendimentos(status, data_hora_inicio DESC);
CREATE INDEX IF NOT EXISTS idx_insumos_atendimento_atendimento ON insumos_atendimento(atendimento_id);
CREATE INDEX IF NOT EXISTS idx_contas_tipo_status_vencimento ON contas_financeiras(tipo, status, data_vencimento);
CREATE INDEX IF NOT EXISTS idx_contas_origem ON contas_financeiras(origem_tipo, origem_id);
CREATE INDEX IF NOT EXISTS idx_lancamentos_caixa_data ON lancamentos_caixa(criado_em DESC);
CREATE INDEX IF NOT EXISTS idx_lancamentos_caixa_conta ON lancamentos_caixa(conta_id);
