# Documentação Técnica — 1ª VA: ERP Clínica Oftalmológica

**Disciplina:** Sistemas de Informação e Tecnologias (UFAPE — Bacharelado em Ciência da Computação)  
**Professor:** Dr. Assuero Fonseca Ximenes  
**Período:** 2026.2  
**Etapa:** 1ª VA — Desenvolvimento do Sistema de Gestão (ERP) e Documentação Técnica  

---

## 1. Descrição do Sistema

### 1.1 Contextualização do Projeto
Uma clínica oftalmológica moderna opera com duas frentes complementares que compartilham pacientes, estoque e fluxo financeiro:

1. **Atendimento clínico:** agendamento e realização de consultas, exames diagnósticos e procedimentos oftalmológicos, com controle de agenda médica, aplicação de descontos por convênio e consumo de insumos (colírios e kits descartáveis).
2. **Ótica integrada:** venda de produtos ópticos (armações, lentes oftálmicas e lentes de contato) e serviços, exigindo reposição junto a fornecedores, controle de estoque mínimo e faturamento.

Sem um sistema integrado, a clínica sofre com conflitos de horário na agenda médica, venda de armações sem saldo real, consumo de insumos não contabilizado e descompasso entre operações clínicas/comerciais e contas a pagar/receber.

### 1.2 Objetivo do Sistema
Simular, em escala reduzida, o funcionamento real de um **Sistema de Gestão Integrado (ERP)** para a clínica oftalmológica, garantindo entrada estruturada de dados, integração atômica entre módulos, regras de negócio consistentes e geração de histórico temporal confiável em banco relacional (PostgreSQL/Supabase) para subsidiar o módulo de **Business Intelligence (2ª VA)**.

### 1.3 Escopo Implementado na 1ª VA
- **Autenticação e controle de acesso:** login via conta Google (OpenID Connect) e controle de acesso por perfis (`ADMIN`, `OPERACIONAL`, `FINANCEIRO`).
- **Cadastros centrais:** CRUD com exclusão lógica de pacientes, profissionais, fornecedores, convênios, categorias, produtos e serviços.
- **Compras:** criação de pedidos, recebimento integrado (entrada em estoque + atualização de custo + conta a pagar) e cancelamento.
- **Estoque:** posição de saldo, alerta de reposição por estoque mínimo, razão imutável de movimentações e ajuste manual de inventário.
- **Vendas:** orçamentos e vendas de produtos ópticos/serviços, emissão de comprovante em texto, confirmação integrada (baixa em estoque + conta a receber) e estorno completo.
- **Operacional:** agenda clínica sem sobreposição de horários por profissional, cálculo de valor com desconto do convênio, conclusão integrada (consumo de insumos no estoque + conta a receber) e cancelamento.
- **Financeiro:** contas a pagar/receber (originadas de módulos ou manuais), quitação com geração de movimento em caixa, estorno compensatório e consolidação do saldo em caixa.
- **Gerador de dados históricos:** carga de 6 meses usando exclusivamente os serviços reais do ERP para viabilizar análises na 2ª VA.


---

## 2. Descrição dos Módulos

| Módulo | Papel no sistema | Funcionalidades implementadas | Relação com outros módulos |
| --- | --- | --- | --- |
| **Autenticação e Acesso** | Identificação de usuários e restrição de rotas/ações | Login Google OIDC (`st.login`), sincronização em `usuarios`, gestão de perfis e status ativo/inativo | Integrado a todos os módulos; grava `usuario_id` em toda operação |
| **Cadastros** | Base estrutural das entidades da clínica | CRUD completo com exclusão lógica (`ativo`) de convênios, pacientes, profissionais, fornecedores, categorias, produtos e serviços | Fornece entidades validadas e ativas para Estoque, Compras, Vendas e Operacional |
| **Estoque** | Controle de saldos e razão de movimentações | Consulta de posição, alerta de estoque mínimo, histórico filtrável (append-only) e ajuste manual com motivo obrigatório | Recebe entradas de Compras e estornos; sofre baixas de Vendas e Operacional |
| **Compras** | Aquisição de produtos ópticos e insumos | Criação de pedidos com múltiplos itens, recebimento e cancelamento | Consome Fornecedores e Produtos; ao receber, atualiza Estoque e gera conta `PAGAR` no Financeiro |
| **Vendas** | Operações comerciais de ótica e serviços | Orçamentos, confirmação de venda, descontos, comprovante `.txt`, cancelamento e estorno | Consome Pacientes, Produtos e Serviços; ao confirmar, baixa Estoque e gera conta `RECEBER`; ao estornar, reverte ambos |
| **Operacional** | Agenda e execução clínica | Agendamento com verificação de conflito, consumo de insumos na conclusão, observações clínicas e cancelamento | Consome Pacientes, Profissionais, Serviços e Convênios; ao concluir, baixa insumos no Estoque e gera conta `RECEBER` |
| **Financeiro** | Consolidação monetária e fluxo de caixa | Contas a pagar/receber, lançamentos manuais, quitação, razão imutável de caixa, estorno compensatório e resumo financeiro | Recebe contas de Compras, Vendas, Operacional e lançamentos manuais; quitação gera `ENTRADA`/`SAIDA` no caixa |

---

## 3. Modelo de Dados (MER)

O banco de dados relacional foi modelado no PostgreSQL (hospedado no Supabase) por meio das migrações versionadas [001_esquema_inicial.sql](file:///c:/UFAPE/SI/clinica/db/migrations/001_esquema_inicial.sql) e [002_dados_iniciais.sql](file:///c:/UFAPE/SI/clinica/db/migrations/002_dados_iniciais.sql), totalizando **17 tabelas de domínio e operação** (além da tabela técnica `schema_migrations`).

### 3.1 Diagrama Entidade-Relacionamento (MER)

```mermaid
erDiagram
    usuarios ||--o{ movimentacoes_estoque : "registra"
    usuarios ||--o{ compras : "registra"
    usuarios ||--o{ vendas : "registra"
    usuarios ||--o{ atendimentos : "registra"
    usuarios ||--o{ contas_financeiras : "registra"
    usuarios ||--o{ lancamentos_caixa : "registra"

    convenios ||--o{ pacientes : "vincula"
    convenios ||--o{ atendimentos : "aplica_desconto"

    categorias ||--o{ produtos : "classifica"
    categorias ||--o{ servicos : "classifica"

    fornecedores ||--o{ compras : "fornece"
    compras ||--|{ itens_compra : "contem"
    produtos ||--o{ itens_compra : "compoe"

    pacientes ||--o{ vendas : "compra"
    vendas ||--|{ itens_venda : "contem"
    produtos ||--o{ itens_venda : "vendido_em"
    servicos ||--o{ itens_venda : "cobrado_em"

    pacientes ||--o{ atendimentos : "atendido_em"
    profissionais ||--o{ atendimentos : "realiza"
    servicos ||--o{ atendimentos : "executa"
    atendimentos ||--o{ insumos_atendimento : "consome"
    produtos ||--o{ insumos_atendimento : "utilizado_em"

    produtos ||--o{ movimentacoes_estoque : "movimenta"
    contas_financeiras ||--o{ lancamentos_caixa : "quitada_por"
    lancamentos_caixa ||--o| lancamentos_caixa : "estorna"
```

### 3.2 Principais Entidades, Restrições e Decisões de Modelagem

- **Identidade e acesso (`usuarios`):** `email` único, `perfil` restrito a `ADMIN | OPERACIONAL | FINANCEIRO` e `ativo` booleano.
- **Cadastros (`convenios`, `pacientes`, `profissionais`, `fornecedores`, `categorias`, `produtos`, `servicos`):**
  - Chaves naturais únicas protegidas por `UNIQUE` (`cpf`, `cnpj`, `registro_conselho`, `sku`, `convenios.nome`, `categorias.nome`, `servicos.nome`).
  - Exclusão lógica via coluna `ativo` para nunca quebrar referências históricas de transações passadas.
  - Restrições numéricas (`CHECK`): `desconto_percentual` entre `0` e `100`; `preco_custo >= 0`; `preco_venda >= 0`; `estoque_atual >= 0`; `estoque_minimo >= 0`; `duracao_minutos > 0`.
- **Razão de Estoque (`movimentacoes_estoque`):** tabela estritamente *append-only* registrando `tipo`, `quantidade > 0`, `saldo_anterior`, `saldo_posterior`, `origem_tipo`, `origem_id`, `motivo`, `usuario_id` e `criado_em`.
- **Compras (`compras`, `itens_compra`):** `status` em `PENDENTE | RECEBIDA | CANCELADA`, `data_vencimento` para o financeiro, `recebida_em` e `ON DELETE RESTRICT` nos itens.
- **Vendas (`vendas`, `itens_venda`):** `status` em `ORCAMENTO | CONFIRMADA | CANCELADA`, `CHECK (desconto <= subtotal)`, `confirmada_em`, e restrição XOR em `itens_venda` garantindo que cada linha aponte exatamente para um `produto_id` ou um `servico_id`.
- **Operacional (`atendimentos`, `insumos_atendimento`):** `status` em `AGENDADO | CONCLUIDO | CANCELADO`, `CHECK (data_hora_fim > data_hora_inicio)`, snapshot de `convenio_id` e `valor_cobrado` no momento do agendamento e registro dos insumos consumidos.
- **Financeiro (`contas_financeiras`, `lancamentos_caixa`):**
  - `contas_financeiras`: separa `PAGAR` e `RECEBER`, armazena `categoria`, `valor > 0`, `data_vencimento`, `status` (`ABERTA | PAGA | CANCELADA`), `origem_tipo` (`COMPRA | VENDA | ATENDIMENTO | MANUAL`), `origem_id` e `quitada_em`.
  - `lancamentos_caixa`: razão imutável de entradas, saídas e estornos (`ENTRADA | SAIDA | ESTORNO_ENTRADA | ESTORNO_SAIDA`), com `lancamento_estornado_id UNIQUE` para impedir no próprio banco o estorno duplicado de um mesmo lançamento.
- **Índices para operação e 2ª VA:** 20 índices criados sobre chaves estrangeiras, períodos de atendimento (`profissional_id, data_hora_inicio, data_hora_fim`), status e colunas de data (`criado_em`, `data_vencimento`) para acelerar consultas analíticas e séries temporais.

---

## 4. Integração entre Módulos

### 4.1 Diagrama de Fluxo de Dados

```mermaid
flowchart LR
    CAD["Cadastros (Base)"] --> COMP["Compras"]
    CAD --> VEND["Vendas"]
    CAD --> OP["Operacional (Atendimentos)"]

    COMP -->|"Receber compra: entrada de itens"| EST["Estoque (Razão Imutável)"]
    COMP -->|"Receber compra: conta a pagar"| FIN["Financeiro (Contas e Caixa)"]

    VEND -->|"Confirmar venda: baixa produtos"| EST
    VEND -->|"Estornar venda: devolve produtos"| EST
    VEND -->|"Confirmar / estornar: receber / estorno"| FIN

    OP -->|"Concluir: consumo de insumos"| EST
    OP -->|"Concluir: conta a receber"| FIN

    FIN -->|"Quitar conta: entrada ou saída"| CAIXA["Fluxo de Caixa"]
```

### 4.2 Operações Transacionais Atômicas

Todas as integrações entre módulos executam dentro de um único bloco `with self._banco.transacao() as conexao:` (commit único ao final ou rollback completo em caso de erro):

1. **Recebimento de Compra (`CompraService.receber_compra`):**
   - Trava a compra (`FOR UPDATE`) e exige status `PENDENTE`.
   - Para cada item, chama `EstoqueService.registrar_entrada_na_transacao` (`ENTRADA_COMPRA`), atualizando `estoque_atual`, `preco_custo` e gravando o histórico na razão.
   - Chama `FinanceiroService.registrar_conta_na_transacao` criando conta `PAGAR` (`COMPRA_ESTOQUE`) vinculada a `origem_tipo='COMPRA'` e `origem_id=compra.id`.
   - Atualiza a compra para `RECEBIDA` com timestamp `recebida_em`.

2. **Confirmação e Estorno de Venda (`VendaService.confirmar_venda` / `cancelar_ou_estornar_venda`):**
   - Na confirmação: trava a venda (`ORCAMENTO`), baixa os itens do tipo produto no estoque (`SAIDA_VENDA`), cria conta `RECEBER` (`VENDA_OPTICA`) no financeiro e marca a venda como `CONFIRMADA` com `confirmada_em`.
   - No estorno de venda confirmada: exige motivo, devolve os produtos ao estoque com registro `ESTORNO`, cancela a conta a receber (se `ABERTA`) ou lança `ESTORNO_ENTRADA` compensatório no fluxo de caixa (se já `PAGA`), e marca a venda como `CANCELADA`.

3. **Conclusão de Atendimento (`AtendimentoService.concluir_atendimento`):**
   - Trava o atendimento (`AGENDADO`), baixa cada insumo informado no estoque (`CONSUMO_ATENDIMENTO`), grava o vínculo em `insumos_atendimento`, gera conta `RECEBER` (`ATENDIMENTO_CLINICO`) no valor líquido do atendimento e marca o atendimento como `CONCLUIDO` com `concluido_em`.

4. **Quitação e Estorno Financeiro (`FinanceiroService.quitar_conta` / `estornar_lancamento`):**
   - Ao quitar uma conta `ABERTA`: trava a conta, marca como `PAGA` (`quitada_em`) e insere `ENTRADA` (se `RECEBER`) ou `SAIDA` (se `PAGAR`) em `lancamentos_caixa`.
   - Ao estornar um lançamento: cria um novo registro inverso (`ESTORNO_ENTRADA` ou `ESTORNO_SAIDA`) referenciando o lançamento original via `lancamento_estornado_id`, sem sobrescrever ou apagar o lançamento original.

---

## 5. Regras de Negócio

| Módulo | Regra implementada | Justificativa no contexto da clínica |
| --- | --- | --- |
| **Acesso** | Login Google obrigatório; perfis `ADMIN`, `OPERACIONAL` e `FINANCEIRO`; bloqueio de auto-inativação ou auto-rebaixamento de `ADMIN` | Garante rastreabilidade por usuário e impede que o único administrador perca acesso ao sistema |
| **Cadastros** | Normalização de CPF (11 dígitos) e CNPJ (14 dígitos); exclusão lógica (`ativo`); validação de tipo de categoria (`PRODUTO` vs `SERVICO`) | Evita duplicidade por máscara, preserva registros históricos usados em vendas/atendimentos e impede produto ligado a categoria de serviço |
| **Estoque** | Proibido saldo negativo (`FOR UPDATE` + `CHECK >= 0`); toda alteração passa por `EstoqueService` gravando razão; ajuste manual exige motivo | Impede vender armações/lentes inexistentes em concorrência e garante trilha auditável de perdas, avarias ou inventário |
| **Compras** | Só recebe ou cancela pedidos `PENDENTE`; exige fornecedor e produtos ativos; custo unitário e quantidade válidos | Evita entrada dupla de mercadoria no estoque ou duplicação de contas a pagar |
| **Vendas** | Item deve ser exclusivamente produto ou serviço; `0 <= desconto <= subtotal`; estorno de venda confirmada exige motivo | Impede desconto maior que o valor da venda e assegura reversão coordenada de estoque e financeiro |
| **Operacional** | Bloqueio de conflito de agenda por profissional em atendimentos `AGENDADO`; cálculo automático `valor_padrao * (1 - desconto_convenio / 100)`; conclusão exige status `AGENDADO` | Evita dois pacientes marcados no mesmo horário com o mesmo oftalmologista e garante cobrança fiel ao convênio vigente no agendamento |
| **Financeiro** | Proibida exclusão de lançamentos; quitação apenas de contas `ABERTA`; estorno único por lançamento; contas de origem externa não podem ser canceladas manualmente no financeiro | Mantém o razão contábil íntegro e impede inconsistência entre contas financeiras e módulos operacionais |

---

## 6. Arquitetura do Sistema

### 6.1 Separação em Camadas e Justificativa
O projeto adota uma **arquitetura em camadas com fluxo de dependências unidirecional**:

```text
Interface (app.py / src/ui) → Serviços (src/services) → Repositórios (src/repositories) → Banco/Núcleo (src/core)
```

- **`src/core/` e `src/domain/`:** configuração de ambiente/secrets (`config.py`), gerenciamento de conexões e transações (`database.py`), autenticação Google OIDC (`auth.py`), enumerações e constantes (`enums.py`, `constants.py`), exceções de domínio (`exceptions.py`) e `@dataclass` imutáveis (`models.py`).
- **`src/repositories/`:** encapsula exclusivamente SQL parametrizado e mapeamento relacional → objeto de domínio. Repositórios recebem a `psycopg.Connection` aberta para que múltiplos repositórios participem da mesma transação.
- **`src/services/`:** concentra todas as validações, regras de negócio, checagens de perfil e orquestração atômica entre módulos.
- **`src/ui/` e `app.py`:** páginas Streamlit e componentes reutilizáveis (`components.py`, `layout.py`) totalmente livres de SQL e regras de negócio.
- **`db/`:** migrações SQL ordenadas e executor idempotente com controle em `schema_migrations`.
- **`scripts/`:** gerador de dados históricos (`gerar_dados_historicos.py`) utilizando `SeedService`, que consome apenas os serviços oficiais do ERP.
- **`tests/`:** testes unitários das regras de negócio e testes de integração entre módulos executados em memória com `pytest` (10 testes automatizados).

### 6.2 Justificativa da Stack Tecnológica
- **Python + Streamlit:** permite construir interface web funcional, limpa e reativa diretamente em Python, mantendo o foco da disciplina na modelagem de dados, regras de negócio e integração entre módulos.
- **PostgreSQL + Supabase:** garante integridade referencial rigorosa, transações ACID com travamento de linha (`FOR UPDATE`) e disponibilidade contínua na nuvem para avaliação do professor.
- **`psycopg[binary]`:** driver oficial moderno para PostgreSQL com controle explícito de transações e `prepare_threshold=None` para compatibilidade com o Transaction Pooler do Supabase.
- **Google OIDC nativo do Streamlit + `Authlib`:** autenticação real baseada em conta Google sem armazenamento local de senhas.
- **GitHub + Streamlit Community Cloud:** versionamento incremental da evolução do projeto e publicação contínua acessível via navegador.
