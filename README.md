# Sistema de Gestão de Estoque de Insumos (DTI)

Sistema web para controle de estoque de insumos de TI, com entrada/saída de itens,
histórico de movimentações com auditoria, fotos de produto, chaves de Nota Fiscal Eletrônica,
relatórios gerenciais em PDF e gestão de usuários com níveis de acesso.

**Stack:** Python 3.15 + FastAPI + SQLAlchemy + PostgreSQL 15 + Jinja2 + HTMX + Bootstrap 5
+ SweetAlert2 + Chart.js + html2pdf. Testes com `pytest` e cobertura com `pytest-cov`.

---

## 1. Visão geral e papéis de acesso

O sistema segue **Clean Architecture**:

- **Domínio** (`src/domain`): entidades e regras de negócio (Insumo, Usuario, Movimentação).
- **Casos de uso** (`src/use_cases`): orquestram as regras de negócio por operação.
- **Interfaces/Portas** (`src/interfaces`): contratos de repositório.
- **Infraestrutura** (`src/infrastructure`): adaptadores (PostgreSQL via SQLAlchemy e repositórios em memória).
- **Web** (`src/web`): camada de apresentação (rotas FastAPI, dependências de autenticação e templates).

### Papéis de acesso

| Papel | Permissões |
|-------|-----------|
| **Administrador de Emergência** (`admin`) | Usuário fixo e inalterável (não pode ser excluído nem rebaixado). Criado por CLI de *break-glass*. Acesso total + gestão de usuários. |
| **Administrador** | Acesso total ao estoque (**Estoque, Entrada, Saída, Histórico, Relatórios** e **Gestão de Usuários**). Criado/cadastrado por outro administrador. |
| **Usuário Comum** | Acesso a **Estoque, Entrada, Saída e Histórico**. Sem aba de Relatórios e sem Gestão de Usuários. |

> Qualquer usuário logado também pode **editar** e **excluir** itens do estoque, desde que respeite as
> regras de negócio (o item só pode ser excluído com **saldo zerado**).

---

## 2. Guia de Senhas Provisórias

Toda conta criada nasce com a **senha provisória padrão**: `mudar@123`.

### Fluxo de cadastro (pelo administrador)

1. O administrador acessa **👥 Gestão de Usuários** → **Novo usuário**.
2. Informa o **usuário (login)**, o **nome completo** e o **nível de acesso** (Comum ou Administrador).
3. O sistema **não exibe nem envia a senha**: o cadastrado recebe a senha provisória `mudar@123`
   (informada na própria tela ao criar).
4. O usuário é marcado com **troca de senha obrigatória no primeiro login** (`precisa_trocar_senha = True`).

### Troca obrigatória no primeiro login

- Ao entrar com a senha provisória, o usuário é redirecionado para a tela **Alterar Senha**.
- Só depois de **trocar a senha** (informando a senha atual e uma nova senha 2×) o acesso ao sistema é liberado.
- Enquanto a troca não for feita, nenhuma tela de negócio (Estoque, Entrada, Saída, Histórico) carrega.

### Reset de senha (administrador)

- Na Gestão de Usuários, o administrador pode **resetar a senha** de um usuário, que volta para
  `mudar@123` e exige nova troca no próximo login.
- **Exceção:** o **Administrador de Emergência (`admin`)** não pode ter a senha resetada pela interface.
  Para ele, use o script CLI de *break-glass* (veja a seção **Infraestrutura**).

---

## 3. Passo a passo de uso

### 3.1 Dar Entrada — `📥` no menu

A tela **Dar Entrada** aceita **dois tipos** de movimentação por rádio:

- **Item Existente (Reposição):** busque o insumo (bipando o código ou digitando o nome),
  informe quantidade, data de recebimento, Nota Fiscal e observações.
- **Novo Item:** preencha/leia o código de barras, nome, categoria (padronizada), estoque mínimo,
  foto e quantidade.

Campos da entrada:

- **Foto do produto (opcional):** anexa uma imagem que fica visível no modal de detalhes do item.
- **Chave NFe (44 dígitos):** bipe a chave de acesso da nota no campo **Nota Fiscal**. A chave é
  validada e exibida de forma mascarada no histórico, com link para a consulta na **SEFAZ**.

Ao confirmar:

- o saldo é atualizado;
- a movimentação é gravada com auditoria (responsável, data/hora);
- um **pop-up moderno (SweetAlert2)** confirma a operação e o formulário é **limpo automaticamente**.

### 3.2 Dar Saída — `📤` no menu

1. Busque o insumo (bipa ou digite).
2. Informe a quantidade e uma observação (ex.: número do chamado).
3. Confirme. A saída só é liberada se houver **saldo suficiente** — nunca deixa o saldo negativo.

### 3.3 Editar e Excluir itens

Na **aba Busca** do Estoque, cada linha da tabela tem as ações **✏️ (Editar)** e **🗑️ (Excluir)**.

#### Editar

- Abre um modal pré-preenchido com os dados atuais.
- Permite alterar **nome**, **categoria** e **estoque mínimo**. O **código de barras** é imutável.
- Ao salvar, a tabela é atualizada na hora e aparece o pop-up de confirmação.

#### Excluir (soft delete) — regra do **saldo zerado**

- A exclusão exige confirmação via **SweetAlert2**.
- **Só é possível excluir se o saldo do item for `0`.** Se houver saldo, o sistema recusa com a mensagem:
  *"Não é possível excluir um insumo com saldo em estoque. Zere o estoque antes de excluir."*
- A exclusão é **lógica (soft delete)**: o item é marcado como inativo e o código de barras é
  renomeado com o sufixo `_DDMMYYYY` (ex.: `PARAF-M6_10122026`), **liberando o código original**
  para novos cadastros caso tenha sido digitado errado.
- O **histórico de movimentações é preservado** integralmente para auditoria.

### 3.4 Histórico — `🕒` no menu

- Lista todas as movimentações de todos os itens, da mais recente para a mais antiga.
- Colunas: **Data/Hora, Tipo, Quantidade, Usuário, Nome do Item, Observações, Nota Fiscal**.
- Chaves NFe válidas (44 dígitos) aparecem mascaradas com link SEFAZ e botão **Copiar**.

### 3.5 Relatórios em PDF — aba **Relatórios** (somente administradores)

1. Na tela **Estoque**, vá para a aba **📄 Relatórios**.
2. Clique em **Baixar Relatório Oficial (PDF)**.
3. O relatório é gerado no navegador (html2pdf) com timbre, agrupado em:
   **Distribuição por Categoria**, **Saúde do Estoque** e **Top 5 Maiores Volumes**.

---

## 4. Infraestrutura e operação

### 4.1 Subir o ambiente (Docker Compose)

```bash
# 1) Configure as variáveis de ambiente (JWT e banco) no arquivo .env
# 2) Suba os serviços (PostgreSQL + API)
docker compose up -d --build
docker compose ps         # conferir que db (healthy) e web (up)

# 3) A API fica em http://localhost:8000
```

Variáveis do `.env`:

```env
JWT_SECRET_KEY=sua_chave_secreta_deve_ser_longa_e_secreta
DATABASE_URL=postgresql+psycopg2://estoque:estoque_dev@db:5432/estoque_dti
```

> O `docker-compose.yml` também aceita `POSTGRES_USER` e `POSTGRES_PASSWORD` (padrão `estoque`/`estoque_dev`).

### 4.2 Criar o primeiro administrador (emergência)

```bash
# Dentro do container web (com DATABASE_URL apontando para o Postgres)
docker compose exec -T web python -m src.infrastructure.criar_admin --username admin --nome "Administrador"
```

O usuário `admin` nasce com a senha `mudar@123` e **troca obrigatória no primeiro login**.

### 4.3 Reset de senha (break-glass)

Único caminho para resetar a senha do **Administrador de Emergência** quando todos perderem acesso:

```bash
docker compose exec -T web python -m src.infrastructure.resetar_senha_cli --username admin
```

Redefine para `mudar@123` e exige troca no próximo login.

### 4.4 Backup e limpeza

```bash
# Backup do banco (volume pgdata) via pg_dump
docker compose exec -T db \
  pg_dump -U "${POSTGRES_USER:-estoque}" -d estoque_dti > backup_estoque_$(date +%Y%m%d).sql

# Restaurar
cat backup_estoque.sql | docker compose exec -T db psql -U "${POSTGRES_USER:-estoque}" -d estoque_dti

# Limpar containers/volumes órfãos (atenção: apaga dados do volume pgdata)
docker compose down --remove-orphans
# Para recomeçar do zero, remova o volume
docker compose down -v
```

> A migração de schema é automática na subida (`criar_schema`): colunas novas são adicionadas com
> `ALTER TABLE ... ADD COLUMN` **sem apagar dados existentes**.

### 4.5 Rodar os testes e cobertura

```bash
# Local (sem DATABASE_URL, usa repositórios em memória)
venv\Scripts\python -m pytest --cov=src

# Dentro do container
docker compose exec -T web pytest --cov=src
```

O objetivo é manter **100% de cobertura** do pacote `src`.

### 4.6 Desenvolvimento sem Docker (repositórios em memória)

Sem `DATABASE_URL`, a aplicação usa repositórios em memória (ideal para desenvolvimento rápido):

```bash
# PowerShell: $env:JWT_SECRET_KEY="segredo_dev"
export JWT_SECRET_KEY=segredo_dev
venv\Scripts\python -m uvicorn src.web.main:app --reload
```

### 4.7 Fluxo Git e CI/CD

Fluxo padrão de entrega:

```bash
git checkout -b feature/nome-da-funcionalidade
git add .
git commit -m "Feat: descrição objetiva da mudança"
git push origin feature/nome-da-funcionalidade
# Abrir Pull Request para main
```

Regras:

- A **branch `main`** é a única de produção.
- Ao dar **push em `main`**, o GitHub Actions (**`.github/workflows/deploy.yml`**) executa em runner
  self-hosted:
  1. `git pull origin main` no servidor;
  2. `docker compose up -d --build` (reconstrói e sobe os containers);
  3. `docker compose exec -T web pytest --cov=src` (valida a suíte antes de assumir como saudável).

---

## 5. Estrutura do projeto

```
src/
  domain/             entidades e regras de negócio (Insumo, Usuario, Movimentacao, exceções)
  use_cases/          casos de uso (entrada, saída, cadastro, edição, exclusão, usuários, ...)
  interfaces/         portas de repositório
  infrastructure/     adaptadores (PostgreSQL/ORM, repositório em memória, segurança)
  web/                rotas FastAPI, templates (Jinja2/HTMX), estáticos
tests/                suíte de testes (unitário + integração + HTTP)
```

---

## 6. Funcionalidades de destaque

- 🎨 **Alertas modernos (SweetAlert2)** acionados pelo header `HX-Trigger` com o evento `mostrarAlerta`,
  com **limpeza automática de formulários** nos fluxos de sucesso.
- 🧱 **Clean Architecture** com inversão de dependência (use cases só enxergam portas, nunca adaptadores).
- 🔎 **Busca universal** com leitor USB (Regra de Ouro: código exato seleciona o item sozinho).
- 📷 **Foto do produto** e **chave NFe** com link para consulta na SEFAZ.
- 📄 **Relatório oficial** em PDF timbrado (somente administradores).
- 🗑️ **Soft delete** de itens e de usuários, preservando a auditoria.
- 🔐 Autenticação JWT (cookie) com **troca de senha obrigatória no primeiro login**.


