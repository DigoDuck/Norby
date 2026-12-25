import pytest


async def make_wallet(ac, name="Main", balance=100):
    res = await ac.post("/wallets/", json={"name": name, "balance": balance})
    assert res.status_code == 201, res.text
    return res.json()


@pytest.mark.asyncio
async def test_export_contains_own_data_only(make_auth_client, mongo):
    alice = await make_auth_client("Alice")
    bob = await make_auth_client("Bob")
    await make_wallet(alice, name="Carteira Alice")
    await make_wallet(bob, name="Carteira Bob")

    res = await alice.get("/auth/me/export")
    assert res.status_code == 200
    assert "attachment" in res.headers.get("content-disposition", "")

    data = res.json()
    names = [w["name"] for w in data["wallets"]]
    assert "Carteira Alice" in names
    assert "Carteira Bob" not in names  # não vaza dado de outro usuário
    assert data["profile"]["email"]
    # estrutura esperada do dump
    for key in ("transactions", "recurring_transactions", "goals", "ai_insights", "chat_history"):
        assert key in data


@pytest.mark.asyncio
async def test_export_rate_limit_is_per_user(make_auth_client, mongo):
    from app.limiter import limiter

    alice = await make_auth_client("Alice")

    # A fixture global desliga o limiter. Religamos só depois do cadastro para
    # medir exclusivamente o balde do GET /auth/me/export (issue #158).
    limiter.reset()
    limiter.enabled = True
    try:
        for _ in range(5):
            res = await alice.get("/auth/me/export")
            assert res.status_code == 200

        res = await alice.get("/auth/me/export")
        assert res.status_code == 429
    finally:
        limiter.enabled = False
        limiter.reset()


@pytest.mark.asyncio
async def test_delete_requires_confirmation(make_auth_client):
    alice = await make_auth_client("Alice")
    res = await alice.request(
        "DELETE", "/auth/me", json={"confirm": False, "password": "secret123"}
    )
    assert res.status_code == 400


@pytest.mark.asyncio
async def test_delete_requires_password_field(make_auth_client):
    # Só o access token não basta: sem senha a requisição nem é aceita.
    alice = await make_auth_client("Alice")
    res = await alice.request("DELETE", "/auth/me", json={"confirm": True})
    assert res.status_code == 422


@pytest.mark.asyncio
async def test_delete_rejects_wrong_password(make_auth_client, mongo):
    alice = await make_auth_client("Alice")
    res = await alice.request(
        "DELETE", "/auth/me", json={"confirm": True, "password": "senhaerrada1"}
    )
    assert res.status_code == 401
    # A conta continua viva.
    assert (await alice.get("/auth/me")).status_code == 200


@pytest.mark.asyncio
async def test_delete_account_wipes_postgres_and_mongo(make_auth_client, client, mongo):
    alice = await make_auth_client("Alice")
    me = (await alice.get("/auth/me")).json()
    user_id, email = me["id"], me["email"]

    await make_wallet(alice)
    await mongo["chat_history"].insert_one(
        {"user_id": user_id, "session_id": "s1", "messages": []}
    )
    await mongo["ai_insights"].insert_one(
        {"user_id": user_id, "reference_month": "2026-06"}
    )

    res = await alice.request(
        "DELETE", "/auth/me", json={"confirm": True, "password": "secret123"}
    )
    assert res.status_code == 204

    # Mongo: nada do usuário permanece.
    assert await mongo["chat_history"].count_documents({"user_id": user_id}) == 0
    assert await mongo["ai_insights"].count_documents({"user_id": user_id}) == 0

    # Postgres: a conta sumiu → login com as mesmas credenciais falha.
    login = await client.post("/auth/login", json={"email": email, "password": "secret123"})
    assert login.status_code == 401


@pytest.mark.asyncio
async def test_delete_account_also_removes_the_failed_login_counter(
    make_auth_client, client, db_session, mongo
):
    # login_throttles não tem vínculo com a conta: a cascata não chega lá.
    from sqlalchemy import select
    from app.models.sql_models import LoginThrottle
    from app.services.throttle_service import email_key_hash

    alice = await make_auth_client("Alice")
    email = (await alice.get("/auth/me")).json()["email"]
    linha = select(LoginThrottle.id).where(LoginThrottle.key_hash == email_key_hash(email))
    await client.post("/auth/login", json={"email": email, "password": "senhaerrada1"})
    assert await db_session.scalar(linha) is not None

    res = await alice.request(
        "DELETE", "/auth/me", json={"confirm": True, "password": "secret123"}
    )

    assert res.status_code == 204
    assert await db_session.scalar(linha) is None


async def _dar_assinatura(client, db_session, ac, subscription_id="sub_1"):
    """Marca o usuário autenticado como assinante, direto no banco."""
    from sqlalchemy import select
    from app.models.sql_models import User

    me = (await ac.get("/auth/me")).json()
    user = (await db_session.execute(select(User).where(User.id == me["id"]))).scalar_one()
    user.stripe_customer_id = "cus_1"
    user.stripe_subscription_id = subscription_id
    await db_session.commit()
    return me


@pytest.mark.asyncio
async def test_export_includes_the_subscription_data(make_auth_client, db_session, mongo, monkeypatch):
    # A política lista estes dados como coletados e promete cópia completa.
    async def _sem_stripe(user, db):
        return False

    monkeypatch.setattr("app.dependencies.reconcile_subscription", _sem_stripe)
    alice = await make_auth_client("Alice")
    await _dar_assinatura(None, db_session, alice, "sub_da_alice")

    perfil = (await alice.get("/auth/me/export")).json()["profile"]

    assert perfil["stripe_subscription_id"] == "sub_da_alice"
    assert perfil["stripe_customer_id"] == "cus_1"
    assert perfil["privacy_accepted_at"]
    for campo in ("subscription_status", "premium_until", "ai_trial_ends_at", "stripe_event_at"):
        assert campo in perfil


@pytest.mark.asyncio
async def test_deleting_a_subscriber_cancels_at_stripe_first(make_auth_client, db_session, mongo, monkeypatch):
    import app.services.account_service as acc

    alice = await make_auth_client("Alice")
    await _dar_assinatura(None, db_session, alice, "sub_da_alice")

    cancelados = []

    async def _falso_cancel(subscription_id):
        cancelados.append(subscription_id)

    monkeypatch.setattr(acc, "cancel_subscription", _falso_cancel)

    res = await alice.request(
        "DELETE", "/auth/me", json={"confirm": True, "password": "secret123"}
    )
    assert res.status_code == 204
    assert cancelados == ["sub_da_alice"]


@pytest.mark.asyncio
async def test_a_refusal_from_stripe_aborts_the_whole_deletion(make_auth_client, client, db_session, mongo, monkeypatch):
    # Assimetria dos modos de falha: exclusão que falhou é recuperável, basta
    # tentar de novo; cartão cobrado por conta que não existe mais vira
    # chargeback e a pessoa não tem nem onde clicar para cancelar.
    import app.services.account_service as acc
    from app.services.billing_service import GatewayCancelFailed

    alice = await make_auth_client("Alice")
    me = await _dar_assinatura(None, db_session, alice)
    user_id, email = me["id"], me["email"]
    await mongo["chat_history"].insert_one({"user_id": user_id, "session_id": "s1", "messages": []})

    async def _cancel_que_falha(subscription_id):
        # GatewayCancelFailed é o contrato da fronteira: o cancel_subscription
        # real embrulha qualquer erro do Stripe nele. Um stub que levanta outra
        # coisa estaria testando um contrato que não existe.
        raise GatewayCancelFailed("stripe fora do ar")

    monkeypatch.setattr(acc, "cancel_subscription", _cancel_que_falha)

    res = await alice.request(
        "DELETE", "/auth/me", json={"confirm": True, "password": "secret123"}
    )
    assert res.status_code == 502

    # NADA foi apagado: nem o Mongo (que vem primeiro no fluxo antigo)...
    assert await mongo["chat_history"].count_documents({"user_id": user_id}) == 1
    # ...nem o Postgres.
    login = await client.post("/auth/login", json={"email": email, "password": "secret123"})
    assert login.status_code == 200


def _stripe_que_recusa_cancelar(monkeypatch, status_da_assinatura):
    """Stripe falso no TRANSPORTE: o SDK e o cancel_subscription são os de verdade.

    Cancelar o que já terminou é um 404 no Stripe, e ler a mesma assinatura
    continua funcionando. `None` faz a leitura falhar também.
    """
    import json
    import stripe
    from app.config import get_settings

    recusa = {"error": {"type": "invalid_request_error", "code": "resource_missing",
                        "message": "No such subscription: 'sub_1'", "param": "id"}}

    class _Transporte(stripe.HTTPClient):
        name = "norby-test"

        async def request_async(self, method, url, headers, post_data=None):
            if method == "get" and status_da_assinatura:
                corpo = {"id": "sub_1", "object": "subscription", "status": status_da_assinatura}
                return json.dumps(corpo).encode(), 200, {}
            return json.dumps(recusa).encode(), 404, {}

    monkeypatch.setattr(stripe, "default_http_client", _Transporte())
    monkeypatch.setattr(get_settings(), "stripe_secret_key", "sk_test_transport_only")


@pytest.mark.asyncio
async def test_an_already_ended_subscription_does_not_block_the_deletion(
    make_auth_client, client, db_session, mongo, monkeypatch
):
    # Quem já cancelou pelo Portal ficava preso: o Stripe recusa cancelar de
    # novo, a recusa abortava a exclusão, e tentar outra vez dava no mesmo.
    alice = await make_auth_client("Alice")
    me = await _dar_assinatura(None, db_session, alice)
    _stripe_que_recusa_cancelar(monkeypatch, "canceled")

    res = await alice.request(
        "DELETE", "/auth/me", json={"confirm": True, "password": "secret123"}
    )
    assert res.status_code == 204, res.text

    login = await client.post("/auth/login", json={"email": me["email"], "password": "secret123"})
    assert login.status_code == 401


@pytest.mark.asyncio
@pytest.mark.parametrize("status_no_stripe", ["active", "past_due", "trialing", None])
async def test_a_subscription_that_may_still_charge_blocks_the_deletion(
    make_auth_client, client, db_session, mongo, monkeypatch, status_no_stripe
):
    # Sem a prova de que terminou, a conta fica: ainda pode haver cobrança.
    alice = await make_auth_client("Alice")
    me = await _dar_assinatura(None, db_session, alice)
    _stripe_que_recusa_cancelar(monkeypatch, status_no_stripe)

    res = await alice.request(
        "DELETE", "/auth/me", json={"confirm": True, "password": "secret123"}
    )
    assert res.status_code == 502

    login = await client.post("/auth/login", json={"email": me["email"], "password": "secret123"})
    assert login.status_code == 200


@pytest.mark.asyncio
async def test_deleting_a_user_without_a_subscription_calls_no_gateway(make_auth_client, mongo, monkeypatch):
    import app.services.account_service as acc

    alice = await make_auth_client("Alice")

    async def _nao_deveria_ser_chamado(subscription_id):
        raise AssertionError("usuário sem assinatura não pode falar com o Stripe")

    monkeypatch.setattr(acc, "cancel_subscription", _nao_deveria_ser_chamado)

    res = await alice.request(
        "DELETE", "/auth/me", json={"confirm": True, "password": "secret123"}
    )
    assert res.status_code == 204


@pytest.mark.asyncio
async def test_export_includes_transfers(make_auth_client, mongo):
    ac = await make_auth_client()
    conta = (await ac.post("/wallets/", json={"name": "Conta", "balance": "100.00"})).json()
    cartao = (await ac.post("/wallets/", json={"name": "Cartão", "kind": "CREDIT_CARD"})).json()
    res = await ac.post(
        "/transfers/",
        json={"from_wallet_id": conta["id"], "to_wallet_id": cartao["id"], "amount": "40.00", "date": "2026-09-01"},
    )
    assert res.status_code == 201, res.text

    dump = (await ac.get("/auth/me/export")).json()
    assert len(dump["transfers"]) == 1
    assert float(dump["transfers"][0]["amount"]) == 40.0
