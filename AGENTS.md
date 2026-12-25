# AGENTS.md — Norby

> Fonte da verdade das instruções deste projeto. Curto e operacional — não é
> documentação. Leia antes de agir e siga tudo.

## Stack & layout (monorepo)

- **Backend:** FastAPI 0.139 + SQLAlchemy 2.0 async + Alembic · PostgreSQL 16
  (relacional) + MongoDB 7 via Motor (blocos de texto da IA) · Auth JWT
  (PyJWT) · IA **Gemini 3.5 Flash Lite** (`models/gemini-3.5-flash-lite`,
  ver `services/ai_service.py`) · gerenciador de pacotes **uv**.
- **Frontend:** React 19 + Vite 8 · TailwindCSS + shadcn/ui · Zustand ·
  React Router v7 · React Hook Form + Zod · axios.

```
Norby/
├── backend/app/         # main.py, routers/, services/, schemas/, models/, dependencies.py
├── backend/alembic/     # versions/ (migrations)
├── backend/tests/       # pytest
├── frontend/src/        # pages/, components/, api/, store/, lib/
└── docker-compose.yml   # postgres + mongodb + backend
```

> Minha stack pessoal default é Django, mas **este projeto é FastAPI**. Não
> aplicar convenções/comandos de Django aqui. Contexto de referência (marca,
> modelo de dados, páginas) vive no brief do Second Brain: `02 - Projetos/Ativos/Norby.md`.

## Comandos

Infra completa (Postgres + Mongo + backend):
```
docker-compose up
```

Backend (rodar de `backend/`):
```
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload   # dev server :8000
pytest                                                      # testes (pytest-asyncio)
alembic upgrade head                                        # aplica migrations
alembic revision -m "descricao"                             # nova migration (preencher upgrade/downgrade)
uv pip compile --universal --python-version 3.12 requirements.txt -o requirements.lock
uv pip compile --universal --python-version 3.12 requirements-dev.txt -o requirements-dev.lock
uv pip install -r requirements-dev.lock                     # deps + ferramentas de dev/CI
pip-audit -r requirements.lock --ignore-vuln CVE-2026-137940   # audit; o porquê da exceção está no ci.yml
```
Banco de teste (uma vez, apenas em dev): criar um banco `norby_test` no Postgres local usando um usuário com permissão de criar bancos. Essa permissão é específica do ambiente de desenvolvimento — não replicar em produção.

Frontend (rodar de `frontend/`):
```
npm run dev      # dev server :5173
npm run build    # build de produção
npm run lint     # ESLint
npm run test     # Vitest
```
> Backend ainda **não** tem linter configurado (sem ruff/flake8). Adicionar se necessário.

## Convenções

- Backend organizado **por responsabilidade**: cada domínio tem `routers/x.py`
  + `schemas/x.py` + `services/x_service.py` (quando há lógica). Models todos em
  `models/sql_models.py`.
- **Todo** acesso a dado é escopado por `user_id` via `Depends(get_current_user)`.
  Nunca confiar em id vindo do corpo sem checar ownership (→ 404 se não for do usuário).
- Dinheiro = `Numeric(15,2)` / `Decimal`; `amount` de transação sempre `> 0`
  (o sinal vem do `type` INCOME/EXPENSE).
- **Revisar a migration gerada antes de commitar** — conferir `upgrade`/`downgrade`
  e reuso de enums existentes (`create_type=False`).
- Frontend: **API client centralizado** em `src/api/` (axios em `axios.js`, um
  módulo fino por recurso). Componentes/páginas não chamam `axios` direto.
- UI em **português** (pt-BR); design system "A Bússola de Safira" (desde
  2026-09-25, substituiu o "Vidro Iridescente"), escuro e claro, via `data-theme`
  no `<html>`. Cor **só** por token semântico (`bg-surface`, `text-content-2`,
  `bg-accent-fill`, `--panel-border`…): hex fixo em componente não existe. Botão
  principal é o default do `Button` (tinta), sem cor forçada por cima. Ver
  [DESIGN.md](DESIGN.md).
- Specs e planos vivem no Second Brain (Obsidian), **não** no repo (`docs/*`
  está no `.gitignore`). Duas exceções, essas versionadas: `docs/agents/`
  (config das engineering skills) e `docs/adr/` (decisões de arquitetura). O
  vocabulário de domínio fica no [CONTEXT.md](CONTEXT.md) da raiz e cresce por
  decisão, não de uma vez.
- Dependências: `requirements.txt` é **só produção**; pytest e afins vivem em
  `requirements-dev.txt`. Os arquivos `.lock` fixam também as transitivas usadas
  pelo Docker; regenerá-los após alterar os arquivos-fonte. Rodar o comando de
  audit acima antes de cada release. **A CI barra a deriva**: o passo "Locks
  match the requirement files" roda `backend/scripts/check_locks.py`, que
  reprova quando um pin do `requirements*.txt` não está refletido no `.lock`.
  Existe porque quem instala é o `.lock` — bumpar só o `.txt` deixa o container
  na versão antiga com a CI verde. É exatamente o que os PRs de pip do
  Dependabot fazem: eles não sabem regenerar lock de `uv`.
- `pip-audit` não tem filtro de severidade: o gate do backend reprova em
  qualquer advisory, mais estrito que o "só high" da issue #37 (`npm audit
  --audit-level=high` é quem casa com aquele critério). O job de Lighthouse só
  roda em push para `main` contra o site já implantado — é alarme pós-deploy,
  não gate de merge, e disputa corrida com o redeploy da Vercel (documentado
  no próprio workflow).

## Skills neste repo

Roteamento geral em `~/.claude/SKILLS.md`. Aqui só o que é específico do Norby:

- **Design = `impeccable`, sempre.** Este repo tem `PRODUCT.md` + `DESIGN.md` +
  tokens fechados, então a skill lê a fonte em vez de inventar estética.
  **Não** usar `taste-skill` nem `ui-ux-pro-max`: as duas trazem paleta e
  tipografia próprias e brigariam com os tokens amostrados das referências.
  Register do projeto é **product** (design serve a tarefa).
- **O DESIGN.md é a referência visual.** A referência externa vigente é o
  dashboard Finexy (enviada pelo dono em 2026-09-25); os PNGs em
  `design-references/liquid-glass/` (não rastreados) são do tema anterior e
  servem só como anti-referência. Contraste se mede **no pixel renderizado**, nos
  dois temas, nunca no valor do token.
- **`graphify-out/` existe** → pergunta sobre arquitetura vira `graphify query`
  antes de varrer arquivo.
- **Verificação visual** usa a skill de projeto `run-app` (sobe a stack e
  dirige o Edge via Playwright). Frame branco é falha de launch, não sucesso.
- **Fluxos de tracker do mattpocock** (`triage`, `to-spec`, `to-tickets`,
  `wayfinder`) estão configurados desde 2026-08-15: ver "## Agent skills"
  abaixo. As specs de produto seguem no Obsidian; o que vive no repo é o
  ticket acionável e a decisão de arquitetura.
- **`pytest` e `alembic` rodam dentro do container** `norby_backend`; o host não
  conecta no Postgres do Docker.
  **Exceção: sessão na nuvem (Claude Code na web).** Lá não há compose: o
  `.claude/hooks/session-start.sh` sobe o Postgres do próprio container e o
  Mongo via Docker, cria o venv 3.12 em `backend/.venv` e roda `npm install`.
  `pytest` e `alembic` rodam direto no host. O hook não roda na máquina local.
  Sem `graphify-out/`, as skills locais e um navegador para medir contraste no
  pixel, **UI na nuvem não cumpre a verificação visual**: trabalho de UI fica
  para a máquina local.

## Agent skills

### Issue tracker

Issues e specs vivem nas GitHub Issues de `DigoDuck/Norby`, via `gh` CLI.
Ver `docs/agents/issue-tracker.md`.

### Triage labels

Os cinco papéis canônicos, cada rótulo igual ao próprio nome.
Ver `docs/agents/triage-labels.md`.

### Domain docs

Single-context: um `CONTEXT.md` na raiz mais `docs/adr/`.
Ver `docs/agents/domain.md`.

## NÃO faça

- **Nunca** commitar direto na `main` — trabalhe em branch e abra PR.
- **Nunca** rodar migration destrutiva (drop de tabela/coluna, alteração que
  perde dado) sem confirmar antes.
- **Nunca** commitar segredos. Variáveis de API, autenticação e banco ficam fora
  do git, apenas em `.env` (gitignored).

## Git commits e PRs

- **Mensagens de commit em inglês** (comentários de código e docs do vault podem ser PT).
- **Título e corpo de PR também em inglês.** Vale para descrição de issue e
  qualquer texto que fique no GitHub. O que continua em PT: UI, comentários de
  código, e os docs deste repo (`AGENTS.md`, `DESIGN.md`, `LGPD.md`, `README.md`).
- **NUNCA** adicione "Co-authored-by: Claude" ou qualquer trailer de coautoria em mensagens de commit. Comandos `git commit` devem conter apenas a mensagem solicitada, sem assinatura ou atribuição ao Claude.
- **NUNCA** adicione assinatura, atribuição ou selo de IA em corpo de PR,
  descrição de issue ou qualquer texto gerado — nada de "Generated with", link
  para claude.com ou similar.

## Congelamento (25/12/2026)

O Norby continua no ar para quem já tem conta, sem recurso novo. Só entra correção
de segurança, de perda de dado ou do que parar de funcionar.

- **Cadastro e venda do Premium estão fechados em dois lugares.** No build de
  produção, `frontend/src/lib/congelado.js` deixa de oferecer; quem recusa é a API,
  por duas variáveis do Railway: `SIGNUP_ENABLED=false` e `STRIPE_PRICE_ID` vazio.
  Reabrir é mudar os dois lados. Em desenvolvimento fica tudo aberto.
- `SIGNUP_ENABLED` quer `false` puro. Vazio, com aspas ou `não` derrubam o boot.
- **Não desligar `PAYWALL_ENABLED` "para liberar tudo".** Isso abre a IA a todas as
  contas, e o Dashboard manda os totais ao Gemini sempre que os números do mês mudam.
- O Dependabot não abre mais PR de versão. Alerta de segurança continua chegando.
- **Desfazer um PR com migration não é só reverter.** O backend antigo não sobe se o
  banco estiver numa revisão que ele não conhece. No `git revert`, manter o arquivo da
  migration e o trecho do model (no #262: `b9c3e5d7f1a2` e a linha `Index(...)`). No
  Rollback do Railway, antes rodar no Neon
  `UPDATE alembic_version SET version_num='<revisão anterior>'` (no #262,
  `a7fd7b3a528d`).

## Deploy (produção)

App no ar, deploy a partir da branch `main`:
- **Backend:** Railway (Docker, Hobby) — `https://api.norby.com.br`
  (a antiga `https://norby-production.up.railway.app` continua respondendo).
  Não dorme (sem cold start). **Root Directory = `backend`** (faz achar o
  `backend/Dockerfile`); **Healthcheck Path = `/health`**. Env vars no painel do
  Railway. (Migrado do Render em 2026-07-16 — só config, zero código.)
- **Postgres:** Neon (serverless, free). **Mongo:** Atlas M0 (free). Ficam fora do
  Railway — **não** anexar banco do próprio Railway (zeraria os dados).
- **Frontend:** Vercel — `https://norby.com.br` (apex canônico; o `www` **e** a
  antiga `norby-finance.vercel.app` fazem 308 para ele na borda, então nenhuma
  requisição nasce mais naquela origem e ela saiu do `CORS_ORIGINS`).
  `VITE_API_URL` aponta pra API (**embutida no build** → mudou, tem que
  rebuildar).

⚠️ **Trocar o host da API é DUAS mudanças, e a ordem importa.** O
`connect-src` da CSP em `frontend/vercel.json` lista os hosts permitidos na
unha. Apontar a `VITE_API_URL` para um host que não está lá faz o navegador
**bloquear toda chamada**, e isso não aparece como erro de build nem de deploy:
a tela sobe e as requisições morrem. Primeiro o host entra na CSP e vai para
produção, depois a variável muda. Durante a transição os dois hosts ficam
listados; o antigo só sai quando ninguém mais o usa.

Start em produção: `backend/start.sh` roda `alembic upgrade head` + uvicorn na
`$PORT` do provedor (o `CMD` do `backend/Dockerfile`; o `docker-compose.yml` de
dev sobrescreve com `--reload`).

**O endpoint do Stripe assina QUATRO eventos, e o quarto é fácil de esquecer
(2026-09-06):**

```
checkout.session.completed
customer.subscription.created   <- o que move o premium_until na PRIMEIRA compra
customer.subscription.updated
customer.subscription.deleted
```

O `checkout.session.completed` **não traz período nenhum**: ele só amarra
`stripe_customer_id` e `stripe_subscription_id`. Quem escreve o `premium_until`
da primeira assinatura é o `created`. Assinar só três eventos, omitindo ele,
NÃO derruba nada de forma visível: o retorno do Checkout chama
`/billing/confirm-checkout` (#46), que busca a assinatura pela API e preenche o
portão. O caminho principal fica desligado e ninguém percebe, porque a rede de
segurança segura a primeira compra.

Quebra de verdade para quem fecha a aba antes de voltar do Stripe. Aí só a
reconciliação preguiçosa (#48) salva, e só no próximo request autenticado.
Conferir a lista de eventos no painel é mais rápido do que diagnosticar isso
depois.

**Ciclo de cobrança validado em produção com dinheiro real (2026-09-06):**
compra de R$ 20,00 em modo live, premium ativado, Portal do cliente aberto,
cancelamento imediato via `DELETE /v1/subscriptions` e estorno integral. Cobre
o art. 49 do CDC (arrependimento com devolução integral) e a exigência do
Decreto 7.962/2013 de cancelar ser tão fácil quanto contratar. Taxa do Stripe
na operação: R$ 1,19 sobre R$ 20,00, **não devolvida no estorno**.

**Reembolso são DUAS ações, sempre (2026-09-05):** estornar a cobrança no
painel do Stripe **não cancela a assinatura**. Os quatro eventos que o webhook
assina não incluem nada de estorno, então só devolver o dinheiro deixa
`premium_until` intacto, o acesso pago em pé até o fim do período **e a
renovação cobrando de novo no mês seguinte** — a pessoa que exerceu o direito de
arrependimento leva uma segunda cobrança, o oposto exato do que os Termos de Uso
prometem. O procedimento é: **(1)** cancelar a assinatura no painel, o que
dispara `customer.subscription.deleted` e fecha o portão pelo `ended_at`, e
**(2)** estornar a cobrança. Nessa ordem, porque o cancelamento é o que a
aplicação enxerga. Achado na revisão do #29, sem ocorrência real até aqui.

**Sessão:** access token de 15 min (`ACCESS_TOKEN_EXPIRE_MINUTES`), refresh de 7
dias com rotação e detecção de reuso. O logout revoga só o refresh — um access
token roubado vale até 15 min. Revogação imediata exigiria denylist de `jti`
(consulta extra em toda request); adiada por custo/benefício.

**"Manter conectado" (#175, 2026-09-25):** duas sessões, escolhidas por uma
caixa no login, **desmarcada por padrão**. Sem marcar: teto absoluto de **24h**
desde o login, que a rotação herda e nunca estica, e cookie de SESSÃO (sem
`Max-Age`). Marcando: refresh de 7 dias renovando a cada uso, mas com teto
absoluto de **90 dias** desde o login — antes não havia teto, e uma sessão em
uso nunca expirava. O cadastro não tem a caixa e começa na sessão curta.
O teto mora em `refresh_tokens.session_expires_at`, copiado a cada rotação
(inclusive na janela de 30s, que também o respeita). ⚠️ O cookie de sessão
**sozinho não encerra nada**: Chrome, Edge e Firefox com "continuar de onde
parou" restauram cookies de sessão. Quem fecha a porta é o teto no banco —
não trocar por "só cookie de sessão" achando que é equivalente. Constantes em
`auth_service.py` (`SESSAO_NAO_LEMBRADA`, `TETO_SESSAO_LEMBRADA`). As sessões
vivas no deploy da migration `b7d2e9f4a1c3` viraram lembradas com teto de
deploy + 90 dias: ninguém foi deslogado.

**Logout apresentando token já rotacionado = reuso (2026-08-15):** o
`/auth/logout` trata isso igual ao `/auth/refresh` e revoga **todas** as sessões
do usuário. Antes ele respondia 204 sem revogar nada: quem roubasse `R0`,
rotacionasse para `R1` e deixasse a vítima deslogar com `R0` mantinha `R1` vivo
por 7 dias. Como o logout passou a ter o mesmo poder do refresh, ganhou o mesmo
teto (20/min); sem ele, um refresh antigo viraria um botão de derrubar sessão
replicável para sempre.

**Hash de senha (2026-08-15, reescrito sem passlib em 2026-09-05):**
`bcrypt_sha256` para hashes novos, `bcrypt` cru ainda verificado para os
antigos, que são regravados no próximo login (`verify_and_upgrade`). Motivo da
migração: o bcrypt cru trunca em 72 **bytes** em silêncio, então qualquer sufixo
depois disso autenticava igual. O cadastro recusa senha acima de 72 bytes.

O `passlib` **não existe mais aqui** (#102): ele parou em 2020, quebrava no
import com bcrypt 5 e importava o `crypt`, removido no Python 3.13. Os dois
esquemas são implementados em `app/services/password_service.py`, e os testes
carregam hashes-testemunha gerados pelo passlib antes da troca — são eles que
provam que ninguém precisa redefinir senha.

⚠️ **Esta mudança não é revertível sozinha.** Depois que um usuário loga, o hash
dele vira `$bcrypt-sha256$`, formato que o código anterior a 2026-08-15 não sabe
verificar — reverter tranca esses usuários para fora com a senha correta. Em
qualquer rollback, `bcrypt_sha256` tem de continuar sendo verificado.

**Tokens no navegador — refresh em cookie, access em memória (2026-07-21,
migrado em 2026-09-05/06, issue #110):** o refresh token vive no cookie
`norby_refresh` (`HttpOnly; SameSite=Lax; Path=/auth`, `Secure` quando
`app_base_url` é https) do host da API; o access token nunca é persistido,
fica só em memória (`authStore` sem `persist` para o `token`). No boot, o
`App` chama `/auth/refresh` (que lê só o cookie) antes do primeiro `/auth/me`
— sobrevive a recarga sem tocar em `localStorage` (`frontend/src/App.jsx`).
Pré-requisito para sair do `localStorage`: API e frontend no mesmo site
registrável, cumprido em 2026-09-05 com o `norby.com.br`. `refreshAccessToken`
(`frontend/src/api/axios.js`) faz uma renovação só por aba — a mesma promise
em voo atende o boot e o interceptor de 401 — e serializa entre abas com a Web
Locks API (`navigator.locks.request("norby-auth-refresh", ...)`; sem suporte
no navegador, chama direto, sem trava), porque apresentar um refresh token já
rotacionado aciona a detecção de reuso (`rotate_refresh_token`) e derruba
TODAS as sessões, inclusive a que venceu a corrida.
O deploy do passo 2 (access só em memória) deslogou de uma vez as sessões que
não tinham passado por login/refresh desde o passo 1: o build antigo nunca
recebeu o cookie, e sem `localStorage` para recorrer não sobrou refresh para
apresentar.

**Janela de tolerância a reuso na rotação (#130):** o refresh no boot (acima)
tornou comum um navegador ficar com o token antecessor depois de uma resposta
perdida (conexão caída, aba fechada em voo, 502 depois do commit) ou de duas
abas restaurando juntas. `ROTATION_REUSE_GRACE` (30s, `auth_service.py`) trata
isso como sessão legítima: reapresentar um token rotacionado há menos de 30s
ganha um sucessor novo em vez de derrubar a família. Fora da janela, reuso
continua sinal de roubo e cascateia como antes; o logout **nunca** consulta a
janela (SEC-01 continua valendo). A coluna `refresh_tokens.revoked_at`
(migration desta task) fica NULL em toda revogação em cascata — de propósito,
para que um cascateamento nunca vire elegível para a própria graça.

**Risco aceito: logout comum não fecha a graça do antecessor (#165,
2026-09-24).** O logout com o token VIVO (R1) revoga só R1. Se R1 nasceu de
uma rotação há menos de 30s, o antecessor R0 ainda está dentro da janela e
`rotate_refresh_token` o troca por um sucessor novo: a sessão que acabou de
sair volta a existir. Explorar exige ter roubado R0 **e** apresentá-lo nos
30s seguintes à rotação, com a vítima deslogando nesse intervalo. Quem rouba
um refresh já tem caminhos melhores, e o reuso fora da janela continua
cascateando. Alternativas descartadas: usar a cascata no logout transforma
"sair" em "sair de todos os dispositivos"; revogar só o antecessor imediato
exige gravar de qual token cada um nasceu (coluna + migration), custo que o
risco não paga hoje. **Gatilho:** `ROTATION_REUSE_GRACE` crescer além de 30s,
roubo de refresh observado, ou a entrada do cookie de dispositivo conhecido
(ver throttle do login abaixo), por ser a próxima mudança no fluxo de sessão
e dar para levar a migration junto. Aí a saída é a coluna de linhagem.

**Rate limit atrás do proxy — reescrito em 2026-08-16 (issue #22, fix round 1
incluído):** o uvicorn só honra `X-Forwarded-For` quando o peer é
`127.0.0.1` (default de `forwarded_allow_ips`), e o proxy do Railway não é
loopback; `FORWARDED_ALLOW_IPS` não existe naquele ambiente, então
`request.client.host` devolve o IP do proxy para todo mundo. **Não** ligar
`--forwarded-allow-ips="*"`: o `always_trust` faz o middleware usar o
*primeiro* item do `X-Forwarded-For`, que é o que o cliente controla — o rate
limit viraria spoofável. Conferido de novo no uvicorn 0.52 (lendo
`proxy_headers.py`): o `"*"` continua pegando o primeiro item, mas confiar numa
faixa CIDR específica percorre o header de trás para frente e devolve o
primeiro IP não confiável, que o cliente não forja. É o caminho se um dia o
throttle precisar do IP real (#157, opção c), desde que se saiba a faixa dos
proxies do Railway. Railway também não
documenta onde fica o IP real nesse header (o próprio suporte deles se
contradiz). O log temporário do header cru nas rotas de auth (`_log_xff`) saiu
em 2026-10-30: gravava IP de todo login/cadastro/refresh sem finalidade ativa
(LGPD). Se a opção (c) do #157 voltar à mesa, religar por tempo curto e com
data de remoção.

**Throttle do login: reserva atômica e lockout aceito (#157, 2026-09-23).**
`reserve_attempt` checa e conta a tentativa num único `INSERT ... ON CONFLICT
DO UPDATE ... WHERE <curva admite>` antes do bcrypt: uma rajada simultânea
não passa mais inteira pelas 3 tentativas livres (F6 do scan). Tentativa
recusada com 429 não grava nada, e `stamp_failure` recomeça a espera do fim
da tentativa que falhou, preservando a curva da #22. O cadastro continua no
`check_throttle` + `record_failure`. **Risco aceito (F3):** quem sabe o e-mail
de alguém mantém a conta travada em 60s com uma tentativa errada por minuto,
porque a chave é só o e-mail (atrás do proxy não há IP confiável). Mitigações:
sessão ativa não passa pelo login (o refresh renova) e o reset de senha zera o
balde. **Gatilho:** abuso observado ou reclamação de usuário travado. Aí entra
o cookie de dispositivo conhecido (padrão "device cookies" da OWASP): cookie
assinado de longa duração, gravado no login bem-sucedido e mantido após o
logout, que tira aquele navegador do balde da conta.

Rotas **autenticadas** usam `user_key` em `app/limiter.py`, chaveando pelo id
do usuário: `/ai/*` e, desde 2026-08-15, `DELETE /auth/me`.

**Cota diária de IA (#21, ADR 0003):** dois tetos por usuário por dia da cota
(UTC-8 fixo, o dia em que o Google zera o RPD do projeto): 120k tokens reais do
`usage_metadata` e 100 chamadas, em `ai_usage_daily` com upsert e sem purga.
Checagem e débito no helper `_com_cota` do `ai_service`, em volta das duas
chamadas de rede; insight cacheado não conta. Recusa é
`PlanRefused("AI_DAILY_CAP_REACHED")` com `resets_at`: o chat a sobe antes do
503 genérico, o insight cai no 200 degradado com a mensagem. Vale para trial e
independe de `paywall_enabled`. A chave de produção está no tier gratuito
(RPD 500 compartilhado por todos os usuários): os 100 são RPD/5. A rajada de
até 10 chamadas concorrentes no último token é aceita.

**Área de admin (#23, ADR 0004):** `users.is_admin` é escrito só por SQL;
`require_admin` devolve 404 com o corpo do FastAPI para não-admin; router
`/admin/*` próprio; as três ações exigem a senha atual e gravam uma linha em
`admin_actions` (sem FK no alvo, com `target_email` de snapshot, sem purga,
fora do export). Cancelamento é imediato e aplicado na hora pelo
`aplicar_assinatura`; exclusão reusa `delete_account`; recuperação reusa
`mandar_link_de_recuperacao`. O schema `AdminUserOut` é a garantia de que
nenhum dado financeiro de terceiro sai.

Primeiro admin, depois da migration: no console do banco,
`UPDATE users SET is_admin = true WHERE lower(email) = '<email>';`. Local:
`docker exec norby_postgres psql -U $POSTGRES_USER -d $POSTGRES_DB -c "..."`
(os nomes vêm do `.env`).

**Runbook "não fui eu" — reverter uma troca de e-mail (#165).** Não existe
endpoint para isso; o aviso de troca vai para o endereço ANTIGO, e é dali que
a reclamação chega. A resposta vinda desse endereço é a prova de identidade:
não reverter por pedido que chegue de outro lugar. Ponto que muda o
procedimento: trocar e-mail **exige a senha atual** (#153), então quem trocou
já sabe a senha — reverter só o e-mail devolve a conta com o invasor ainda
sabendo entrar. Os três passos, nesta ordem:

1. Conferir que o endereço antigo não foi tomado por outra conta nesse meio
   tempo (o índice único em `lower(email)` recusaria o UPDATE):
   `SELECT id FROM users WHERE lower(email) = lower('<antigo>');`
2. Numa transação só, devolver o e-mail, derrubar os access tokens (epoch) e
   os refresh tokens (forma TERMINAL da cascata, com `revoked_at` nulo — ver
   `revoke_all_refresh_tokens`):
   ```sql
   BEGIN;
   UPDATE users SET email = '<antigo>', token_epoch = token_epoch + 1
    WHERE id = '<user_id>';
   UPDATE refresh_tokens SET revoked = true, revoked_at = NULL
    WHERE user_id = '<user_id>';
   COMMIT;
   ```
3. Pela área de admin, disparar a recuperação de senha para a conta (vai para
   o endereço já restaurado). Até a pessoa redefinir, a senha que o invasor
   conhece continua valendo.

A reversão por SQL não grava linha em `admin_actions` (só o passo 3 grava).
Anotar data, `user_id` e motivo fora do banco até isso virar endpoint.

**Runbook — rotação de credenciais (2026-10-30).** Todas vivem nas env vars do
Railway; nenhuma está no git (varredura do histórico inteiro em 2026-10-30).
Regra geral: **criar a nova, trocar no Railway, esperar o redeploy, só então
revogar a antiga.** Revogar primeiro derruba produção até a variável mudar.

| Variável | Onde gira | Efeito da troca |
|---|---|---|
| `SECRET_KEY` | gerar com `python -c "import secrets; print(secrets.token_urlsafe(32))"` | Access tokens antigos viram 401 e o interceptor renova pelo refresh, que é opaco e não depende da chave: ninguém é deslogado. **Também é a chave HMAC do `login_throttles` e do `reset_email_key`**: os baldes em andamento zeram, e as linhas antigas ficam órfãs (inofensivas). Sem sobreposição possível: é corte seco. |
| `DATABASE_URL` (Neon) | criar role nova com os mesmos grants **ou** resetar a senha da role atual | Resetar a senha derruba o backend até o Railway receber a URL nova (≈1 redeploy). Role nova evita isso, mas as tabelas pertencem à role antiga: o `alembic upgrade` do `start.sh` precisa de permissão de dono, então conferir `GRANT`/ownership antes de revogar a antiga. |
| `MONGODB_URL` (Atlas) | criar usuário novo de banco, trocar, apagar o antigo | Sem queda se seguir a regra geral. |
| `STRIPE_SECRET_KEY` | painel → API keys → *Roll key*, com prazo para a antiga expirar | O Stripe mantém as duas válidas no prazo escolhido: sem queda. |
| `STRIPE_WEBHOOK_SECRET` | painel → Webhooks → endpoint → *Roll secret*, com prazo | No prazo, o Stripe assina com os dois segredos e o `construct_event` aceita qualquer um. Se o prazo vencer antes do Railway mudar, todo webhook vira 400 e só o #46/#48 seguram as compras (ver "QUATRO eventos" acima). |
| `BREVO_API_KEY` | painel → SMTP & API → nova chave | Sem queda; apagar a antiga depois. |
| `GEMINI_API_KEY` | AI Studio → nova chave no mesmo projeto | Sem queda. Chave em projeto **diferente** zera a cota RPD compartilhada (ver #21). |

Rotação preventiva não tem prazo fixo. **Gatilhos:** chave vista fora do
Railway (colada em chat, ferramenta de IA, print, log), saída de alguém com
acesso aos painéis, ou alerta de secret scanning do GitHub.

Login e cadastro (anônimos) **não seguem mais por IP.** Desde 2026-08-16 usam
atraso progressivo **por conta**: a chave é o HMAC-SHA256 do email
normalizado (lower + trim) com o `secret_key` do servidor — o email cru nunca
é gravado (`app/services/throttle_service.py`, tabela `login_throttles`,
migrations `1c1a72a15b9e` + `764bc1132df0`). Curva: as 3 primeiras falhas não
esperam nada; da 3a falha acumulada em diante, a próxima tentativa exige
`min(2**(n-3), 60)` segundos desde a última falha (1s, 2s, 4s, 8s, 16s, 32s,
60s, 60s...). Sucesso reseta o contador. O contador incrementa IDÊNTICO
exista ou não o email — preserva o tempo constante do login (`_DUMMY_HASH`)
e impede que o próprio rate limit vire oráculo de enumeração. `check_throttle`
nunca segura a requisição com `sleep` nem bloqueia pra sempre: responde 429
com `Retry-After`. O incremento é um upsert atômico do Postgres (`ON CONFLICT
DO UPDATE`), não um read-modify-write em Python — a versão anterior perdia
incremento sob concorrência e podia estourar 500 na primeira falha simultânea
de uma chave nova (fix round 1).

Cadastro compartilha o balde do login (mesma chave, o email). Tentativas
repetidas de "email já cadastrado" (dívida aceita abaixo) também encostam na
curva. As comparações de email em `/auth/login`, `/auth/register` e
`PUT /auth/me` são por `func.lower(User.email)`, com índice único funcional
em `lower(email)` no banco (fix round 1: a comparação sensível a caixa
permitia criar uma conta-sombra — `Joao@x.com` ao lado de `joao@x.com` — que,
ao logar com sucesso, resetava o balde da vítima, já que a chave HMAC do
throttle normaliza a caixa mas a checagem de duplicidade não normalizava).

Tetos globais (só flood protection, bem acima do pico legítimo, não são mais
a defesa principal): login 200/min, cadastro 60/min, refresh 600/min, logout
120/min. `/auth/refresh` só tinha teto (20/min) por ser CAPACIDADE, não
defesa: com access token de 15min, ~100 usuários ativos já geram ~20/min no
pico, e o teto antigo derrubava sessão sem nenhum atacante — o que protege o
refresh é o token opaco de 256 bits com rotação e detecção de reuso, não o
contador. `/auth/logout` derruba TODAS as sessões ao receber um token já
rotacionado, então tem DOIS limites empilhados: por hash do token
apresentado (não IP — um token velho da vítima não esgota o balde de outra
sessão) **e** por IP (fix round 1: chavear só pelo token deixava o teto sem
efeito nenhum contra flood, já que um token aleatório novo a cada chamada
nunca esgota o próprio balde). `/auth/forgot-password` soma 200/min por IP
(mesma dívida aceita do login, balde único do proxy) com 3/hora por e-mail
(HMAC, `reset_email_key`) — este último é quem de fato protege a caixa de
entrada do alvo. `/auth/reset-password` tem só o teto de 200/min por IP: quem
protege o token é a entropia dos 48 bytes, não o contador.

**Duas dívidas aceitas nesta reescrita, não pendências esquecidas:**
- **A vítima pode levar 429 mesmo digitando a senha certa.** `check_throttle`
  roda ANTES de verificar a credencial — é isso que faz o atraso bloquear de
  verdade (checar a senha primeiro e só depois atrasar não defende contra
  força bruta, só atrasa a resposta depois que o custo real já foi pago).
  Consequência: um atacante que erra a senha da vítima 1x por minuto nega o
  login dela indefinidamente. A saída da vítima existe desde a PR #116: ao
  redefinir a senha, `reset_password` chama `record_success` e zera o
  contador da conta, então a vítima recupera o acesso mesmo sob ataque.
- **O teto global de login continua chaveado no IP do proxy**, o mesmo balde
  pra todo mundo atrás do Railway. Ficou 20x mais caro que antes
  (10/min → 200/min), não foi eliminado: ~3,3 req/s sustentados ainda negam
  login pra base inteira. A defesa de verdade é o atraso por conta; o teto
  global é só o freio de flood que sobrou de antes. **O teto por IP do
  `/auth/logout` tem exatamente a mesma limitação**: é o balde do proxy, então
  ele freia flood mas também pode negar logout pra base inteira. Aceito pelo
  mesmo motivo — o que protege o logout é a chave por token, não o teto.

**Outras dívidas assumidas** (decisões, não pendências esquecidas):
- `POST /auth/register` responde "Email já cadastrado" (enumeração por essa
  via é possível). Mensagem genérica destruiria a usabilidade; o login já tem
  tempo constante, que era o vetor medível. Desde 2026-08-16 essa enumeração
  também esbarra na curva de atraso por conta (teto global subiu de 5/min
  para 60/min, mas cada tentativa repetida no mesmo email entra na fila).
- Exclusão de conta apaga o Mongo antes do Postgres, sem transação distribuída.
  Falha no commit do SQL deixaria a conta viva sem os dados de IA. Desde a
  issue #47 são **três** sistemas: o Stripe vem primeiro e recusa dele **aborta
  a exclusão inteira** (502, nada apagado). A ordem vem da assimetria das
  falhas — exclusão que falhou é recuperável, cartão cobrado por conta que não
  existe mais vira chargeback sem botão de cancelar. A janela entre Mongo e
  Postgres continua aberta e continua aceita.
- `/docs` fica público: todos os endpoints por trás dele exigem autenticação, e
  a documentação navegável é um ativo para o portfólio.
- Usuários criados antes da migration `b2c3d4e5f6a7` têm `privacy_accepted_at`
  nulo. NULL significa "aceite não registrado", nunca "aceitou".

**Armadilhas já resolvidas (não reintroduzir):**
- `VITE_API_URL` na Vercel **tem que ser `https://`**. Com `http://`, o Railway
  responde 301 → https e o redirect rebaixa **POST→GET** → todo POST (login,
  `/recurring/run`) vira 405, mesmo com `/health` e o backend ok.
- `asyncpg` rejeita params libpq (`sslmode`, `channel_binding`) que o Neon manda
  na URL. `app/config.py` (`async_database_url` + `database_ssl_required`) e
  `alembic/env.py` removem esses params e ligam SSL via `connect_args`.
- `CORS_ORIGINS` deve ter a origem do frontend **sem barra final** (o `Origin`
  do navegador nunca tem barra), separada por vírgula do `localhost`. Hoje vale
  `https://norby.com.br,http://localhost:5173`.
- **IP blocking ligado no Brevo quebra a recuperação de senha em produção, e
  quebra em silêncio.** O Railway Hobby não tem IP de egresso fixo (é recurso do
  plano Pro), então autorizar IPs no Brevo recusa todo envio vindo de produção.
  E como `/auth/forgot-password` responde 202 exista ou não a conta, a falha não
  aparece para quem pediu o link: some no log do servidor. Manter DESLIGADO
  enquanto o egresso não for estático. Teto do plano gratuito: 300 e-mails/dia.
- **`DOCS_ENABLED` não existe em produção, e é assim de propósito.** O default
  do código é `false`, então esquecer a variável mantém `/docs`, `/redoc` e
  `/openapi.json` FECHADOS (issue #29). Criá-la com `true` no Railway publica
  todas as rotas, todos os campos e todos os formatos de erro da API. Em
  desenvolvimento ela vem ligada pelo `.env.example`, que é onde ela serve.
- **Ligar `PAYWALL_ENABLED` sem `VITE_FORNECEDOR_NOME` e `VITE_FORNECEDOR_CPF`
  na Vercel é cobrar com Termos incompletos.** O Decreto 7.962/2013, art. 2º, I
  exige nome e CPF/CNPJ do vendedor no site; sem as variáveis, a seção 2 dos
  Termos mostra só o e-mail. Elas ficam fora do código porque o repositório é
  público e histórico de git não se apaga, mas são **embutidas no build**: mudar
  exige REDEPLOY, igual à `VITE_API_URL`.

**`docker-compose.prod.yml` + `Caddyfile`:** rota **alternativa self-hosted (VPS)**,
**não usada** pelo deploy atual no Railway. Sobem backend + Postgres + Mongo num
único servidor, com Caddy fazendo HTTPS automático (Let's Encrypt). Mantidos como
caminho documentado para uma futura migração pra VPS — se um dia sair do Railway,
começar por eles.

## Escopo congelado — v1 (2026-06-23)

Entregue na v1: core financeiro, metas (SAVINGS/BUDGET), transações recorrentes
(weekly/monthly, materialização preguiçosa), auth + CRUD testados.

**Fora da v1 (congelado):** frequências de recorrência custom (anual, quinzenal,
intervalo livre), data-fim e scheduler no servidor; histórico de aportes de metas;
orçamento não-mensal; metas compartilhadas; notificações/push; multi-moeda; Open
Finance; anexos/recibos; export CSV/PDF; CRUD de categorias.

**Adiado p/ próximas semanas (não é "nunca"):** auditoria de segurança profunda;
i18n. UI permanece em português. (Deploy: **feito** — ver seção "Deploy".)
