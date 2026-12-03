# Clínica Oftalmológica — Sistema de Gestão (ERP)

Sistema de Gestão Integrado (ERP simplificado) desenvolvido para a **1ª VA** da disciplina **Sistemas de Informação e Tecnologias** (UFAPE — Bacharelado em Ciência da Computação, 2026.2).

## Stack Tecnológica

- **Aplicação e Interface:** Python 3.13 + Streamlit
- **Banco de Dados:** PostgreSQL hospedado no Supabase
- **Autenticação:** Conta Google (OpenID Connect nativo do Streamlit via Authlib)
- **Publicação:** Streamlit Community Cloud

## Módulos Integrados

- **Cadastros:** pacientes, profissionais, fornecedores, convênios, categorias, produtos (ópticos e insumos) e serviços/procedimentos com exclusão lógica (`ativo`).
- **Compras:** pedidos de compra a fornecedores; o recebimento atualiza o estoque, ajusta o custo e gera conta a pagar em transação atômica.
- **Estoque:** posição atual, alertas de estoque mínimo, ajustes de inventário e razão imutável de movimentações.
- **Vendas:** orçamentos e vendas de produtos ópticos/serviços com comprovante, baixa no estoque, geração de conta a receber e estorno completo.
- **Operacional:** agendamento clínico com bloqueio de conflito de horário, aplicação automática de desconto do convênio, consumo de insumos e geração de cobrança ao concluir.
- **Financeiro:** contas a pagar e receber, lançamentos manuais, quitação e razão imutável do fluxo de caixa com estorno compensatório.
- **Autenticação e Acesso:** login Google OIDC e controle de acesso por perfis (`ADMIN`, `OPERACIONAL`, `FINANCEIRO`).

## Arquitetura em Camadas

Dependências em sentido único: `Interface → Serviços → Repositórios → Banco`.

```text
clinica/
├── app.py              # Ponto de entrada Streamlit
├── db/                 # Migrações SQL versionadas e executor
├── scripts/            # Gerador de dados históricos via serviços reais
├── src/
│   ├── core/           # Configuração, conexão, transações, auth, enums e exceções
│   ├── domain/         # Modelos de domínio imutáveis
│   ├── repositories/   # Acesso ao PostgreSQL por entidade/agregado
│   ├── services/       # Regras de negócio e orquestração transacional
│   └── ui/             # Páginas, layout e componentes reutilizáveis Streamlit
├── tests/              # Testes unitários e de integração
└── docs/               # Documentação técnica da 1ª VA
```

## Execução Local

1. Instale as dependências:

   ```bash
   pip install -r requirements-dev.txt
   ```

2. Copie `.streamlit/secrets.toml.example` para `.streamlit/secrets.toml` e preencha `DATABASE_URL` (Supabase) e `[auth]` (Google OAuth).

3. Aplique as migrações SQL no banco:

   ```bash
   python db/migrate.py
   ```

4. (Opcional) Gere a base histórica utilizando os serviços reais do sistema:

   ```bash
   python scripts/gerar_dados_historicos.py
   ```

5. Inicie a aplicação:

   ```bash
   streamlit run app.py
   ```

6. Execute a suíte de testes automatizados:

   ```bash
   python -m pytest
   ```
