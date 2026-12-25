# LGPD — Base legal e tratamento de dados (Norby)

> Documentação técnica de conformidade. Rascunho de projeto de portfólio — **não
> substitui revisão jurídica**. Mantido versionado no repo porque `docs/` é
> ignorado pelo git (ver `.gitignore`).

Controlador: **Norby** · Contato do titular: `privacidade@norby.com.br`

## 1. Inventário de dados e base legal

| Dado | Onde fica | Finalidade | Base legal (LGPD art. 7º) |
|------|-----------|------------|---------------------------|
| Nome, e-mail | PostgreSQL `users` | Identificação e contato | Execução de contrato (V) |
| Senha (hash `bcrypt_sha256`; hashes `bcrypt` antigos migram no próximo login) | PostgreSQL `users.password_hash` | Autenticação | Execução de contrato (V) |
| Aceite dos termos (timestamp) | PostgreSQL `users.privacy_accepted_at` | Prova do consentimento | Cumprimento de obrigação legal (II) |
| Refresh tokens (hash) | PostgreSQL `refresh_tokens` | Manter sessão / segurança | Execução de contrato (V) + legítimo interesse na segurança (IX) |
| Tentativas de login erradas (HMAC do e-mail, contagem, horário) | PostgreSQL `login_throttles` | Segurança do login | Legítimo interesse (IX) |
| Carteiras, transações, recorrentes, metas, transferências entre carteiras | PostgreSQL | Funcionalidade do organizador | Execução de contrato (V) |
| Mensagens do chat e insights de IA | MongoDB `chat_history`, `ai_insights` | Gerar análises e responder no assistente | **Consentimento** (I) |
| Foto de perfil | PostgreSQL `users.photo` | Identificação no app | Execução de contrato (V) |
| Assinatura (ids do Stripe, situação, datas) | PostgreSQL `users`, `stripe_webhook_events` | Saber se o Premium vale e não aplicar o mesmo aviso duas vezes | Execução de contrato (V) |
| Ações da administração (e-mail da conta, ação, data, id da assinatura cancelada) | PostgreSQL `admin_actions` | Registro das operações do controlador (art. 37) | Obrigação legal (II) |

Nenhum dado sensível (art. 5º, II) é tratado intencionalmente. O usuário não deve
inserir dados de saúde, biometria etc. nos campos livres.

O aceite dos Termos e da Política é **validado no servidor** e persistido no
cadastro (`UserRegister.accept_privacy` → `users.privacy_accepted_at`, migration
`b2c3d4e5f6a7`). Contas criadas antes dessa migration têm o campo nulo, e **nulo
significa "aceite não registrado", nunca "aceitou"**.

## 2. Compartilhamento com terceiros (operadores)

- **Google Gemini (IA):** recebe o contexto financeiro e a mensagem do usuário
  para gerar respostas/insights. Acionado apenas nos recursos de IA — base de
  **consentimento**.
  Também recebe o arquivo de fatura ou extrato que a pessoa anexa no chat, só
  para ler os lançamentos. O arquivo não é guardado pelo Norby nem entra no
  histórico da conversa. Junto vai o nome cadastrado do titular da conta, só
  para distinguir transferências entre contas próprias.
- **Brevo (e-mail transacional):** recebe o endereço do destinatário e o texto da
  recuperação de senha e do aviso de troca de e-mail.
- **Stripe (pagamento):** recebe os dados de quem assina, digitados no ambiente
  dela. O Norby guarda só identificadores, datas e a situação da assinatura.
- **Infraestrutura de hospedagem** (banco e backend): processamento necessário à
  prestação do serviço.

Não há venda de dados nem uso para publicidade.

## 3. Direitos do titular e como são atendidos no produto

| Direito (art. 18) | Como o usuário exerce | Implementação |
|-------------------|------------------------|---------------|
| Acesso / portabilidade | Configurações → "Exportar meus dados" | `GET /auth/me/export` → JSON com todos os dados (PG + Mongo) |
| Eliminação | Configurações → "Excluir minha conta" (digitar EXCLUIR) | `DELETE /auth/me` → remove Mongo (`delete_many`) + `User` no PG (cascade) |
| Correção | Configurações → Perfil | `PUT /auth/me` |
| Revogação de consentimento | Deixar de usar os recursos de IA | Dados de IA podem ser apagados via exclusão da conta |

A exclusão é **definitiva e real**: apaga de `ai_insights` e `chat_history` no
MongoDB e do PostgreSQL (o `ondelete=CASCADE` em wallets/transactions/recurring/
goals/transferências/refresh_tokens garante que nada fica órfão). Ver
`backend/app/services/account_service.py`.

## 4. Retenção

Dados retidos enquanto a conta existir. Após a exclusão, não há backup de
recuperação no escopo atual do projeto. Sobram duas tabelas, sem purga e fora da
exportação: `admin_actions` e `stripe_webhook_events` (esta sem nome nem e-mail).

## 5. Pendências conhecidas (futuro)

- Política formal de retenção de logs.
- DPO/encarregado nomeado (art. 41) — não aplicável a um projeto de portfólio.
