import uuid
from datetime import datetime, timedelta, timezone

import jwt  # PyJWT. Os dois testes abaixo são de caracterização: foram escritos e
# passaram com o python-jose antes da troca, e têm de continuar passando aqui.
import pytest

from app.config import get_settings

REG = {
    "name": "Alice",
    "email": "alice@test.com",
    "password": "secret123",
    "accept_privacy": True,
}


@pytest.mark.asyncio
async def test_register_returns_token_and_user(client):
    res = await client.post("/auth/register", json=REG)
    assert res.status_code == 201
    body = res.json()
    assert body["access_token"]
    assert body["user"]["email"] == "alice@test.com"
    assert "password" not in body["user"] and "password_hash" not in body["user"]


@pytest.mark.asyncio
@pytest.mark.parametrize("senha", ["123", "curta1", "semnumero", "12345678"])
async def test_register_weak_password_422(client, senha):
    # Senha precisa ter >=8 chars, ao menos uma letra e um número.
    # accept_privacy vai preenchido de propósito: sem ele o 422 viria do
    # consentimento e o teste deixaria de exercitar a regra da senha.
    res = await client.post(
        "/auth/register",
        json={
            "name": "Weak",
            "email": "weak@test.com",
            "password": senha,
            "accept_privacy": True,
        },
    )
    assert res.status_code == 422


@pytest.mark.asyncio
async def test_register_strong_password_ok(client):
    res = await client.post(
        "/auth/register",
        json={
            "name": "Strong",
            "email": "strong@test.com",
            "password": "senha1234",
            "accept_privacy": True,
        },
    )
    assert res.status_code == 201


@pytest.mark.asyncio
async def test_register_duplicate_email_400(client):
    await client.post("/auth/register", json=REG)
    res = await client.post("/auth/register", json=REG)
    assert res.status_code == 400


@pytest.mark.asyncio
async def test_closed_signup_refuses_new_accounts_and_keeps_login(client, monkeypatch):
    await client.post("/auth/register", json=REG)
    monkeypatch.setattr(get_settings(), "signup_enabled", False)

    novo = await client.post("/auth/register", json={**REG, "email": "bob@test.com"})
    assert novo.status_code == 403
    # Nada foi criado: a conta recusada não consegue entrar.
    bob = await client.post("/auth/login", json={"email": "bob@test.com", "password": REG["password"]})
    assert bob.status_code == 401

    # Quem já tem conta precisa entrar para exportar os dados.
    alice = await client.post("/auth/login", json={"email": REG["email"], "password": REG["password"]})
    assert alice.status_code == 200


@pytest.mark.asyncio
async def test_login_ok(client):
    await client.post("/auth/register", json=REG)
    res = await client.post(
        "/auth/login", json={"email": REG["email"], "password": REG["password"]}
    )
    assert res.status_code == 200
    assert res.json()["access_token"]


@pytest.mark.asyncio
async def test_login_wrong_password_401(client):
    await client.post("/auth/register", json=REG)
    res = await client.post(
        "/auth/login", json={"email": REG["email"], "password": "wrong"}
    )
    assert res.status_code == 401


@pytest.mark.asyncio
async def test_me_requires_token(client):
    res = await client.get("/auth/me")
    assert res.status_code == 401


@pytest.mark.asyncio
async def test_me_with_invalid_token_401(client):
    res = await client.get("/auth/me", headers={"Authorization": "Bearer not.a.jwt"})
    assert res.status_code == 401


@pytest.mark.asyncio
async def test_expired_access_token_is_rejected(client):
    s = get_settings()
    token = jwt.encode(
        {"sub": str(uuid.uuid4()), "exp": datetime.now(timezone.utc) - timedelta(minutes=1)},
        s.secret_key,
        algorithm=s.algorithm,
    )
    res = await client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 401


@pytest.mark.asyncio
async def test_token_signed_with_another_key_is_rejected(client):
    s = get_settings()
    token = jwt.encode(
        {"sub": str(uuid.uuid4()), "exp": datetime.now(timezone.utc) + timedelta(minutes=5)},
        "outra-chave-que-nao-e-a-do-servidor",
        algorithm=s.algorithm,
    )
    res = await client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 401


@pytest.mark.asyncio
async def test_me_with_valid_token(client):
    reg = await client.post("/auth/register", json=REG)
    token = reg.json()["access_token"]
    res = await client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    assert res.json()["email"] == REG["email"]


@pytest.mark.asyncio
async def test_token_without_an_epoch_claim_is_accepted_for_a_fresh_user(client, db_session):
    # #156: compat com token antigo. Um token assinado sem o claim `ep` (como
    # todos antes desta feature) precisa continuar valendo para quem nunca
    # sofreu bump — get_current_user trata claim ausente como epoch 0, que é
    # também o default da coluna para conta nova.
    from sqlalchemy import select
    from app.models.sql_models import User

    reg = await client.post("/auth/register", json=REG)
    user = await db_session.scalar(select(User).where(User.email == REG["email"]))
    assert user.token_epoch == 0

    s = get_settings()
    token_sem_ep = jwt.encode(
        {"sub": str(user.id), "exp": datetime.now(timezone.utc) + timedelta(minutes=5)},
        s.secret_key,
        algorithm=s.algorithm,
    )
    res = await client.get("/auth/me", headers={"Authorization": f"Bearer {token_sem_ep}"})
    assert res.status_code == 200


@pytest.mark.asyncio
async def test_login_runs_bcrypt_even_for_unknown_email(client, monkeypatch):
    # Sem o hash dummy, e-mail inexistente retorna sem passar por bcrypt: a
    # diferença de tempo (~200ms) revela quais e-mails estão cadastrados.
    import app.routers.auth as auth_router

    calls = []
    real = auth_router.verify_and_upgrade

    def spy(plain, hashed):
        calls.append(hashed)
        return real(plain, hashed)

    monkeypatch.setattr(auth_router, "verify_and_upgrade", spy)

    res = await client.post(
        "/auth/login", json={"email": "ninguem@test.com", "password": "secret123"}
    )
    assert res.status_code == 401
    assert res.json()["detail"] == "Credenciais inválidas"
    assert calls, "bcrypt precisa rodar também quando o e-mail não existe"


@pytest.mark.asyncio
async def test_register_requires_privacy_consent(client):
    # Consentimento validado só no frontend não é consentimento: sem o campo,
    # o cadastro não pode ser aceito.
    res = await client.post(
        "/auth/register",
        json={"name": "Carol", "email": "carol@test.com", "password": "secret123"},
    )
    assert res.status_code == 422


@pytest.mark.asyncio
async def test_register_rejects_declined_consent(client):
    res = await client.post(
        "/auth/register",
        json={
            "name": "Carol",
            "email": "carol@test.com",
            "password": "secret123",
            "accept_privacy": False,
        },
    )
    assert res.status_code == 422


@pytest.mark.asyncio
async def test_register_persists_consent_timestamp(client, db_session):
    from sqlalchemy import select
    from app.models.sql_models import User

    res = await client.post(
        "/auth/register",
        json={
            "name": "Carol",
            "email": "carol@test.com",
            "password": "secret123",
            "accept_privacy": True,
        },
    )
    assert res.status_code == 201, res.text

    user = (
        await db_session.execute(select(User).where(User.email == "carol@test.com"))
    ).scalar_one()
    assert user.privacy_accepted_at is not None


@pytest.mark.asyncio
async def test_register_grants_a_seven_day_ai_trial(client, db_session):
    # ADR 0001: o trial é conceito do Norby, não Subscription do Stripe — senão
    # todo cadastro criaria Customer e Subscription lá, inclusive de quem nunca
    # paga. Assertivo no banco pelo mesmo motivo do teste de consentimento
    # acima: o campo não é exposto no UserResponse, e expor agora pré-decidiria
    # a issue #20, que é quem escolhe como o frontend descobre o plano.
    from datetime import datetime, timedelta, timezone

    from sqlalchemy import select
    from app.models.sql_models import User

    antes = datetime.now(timezone.utc)
    res = await client.post(
        "/auth/register",
        json={
            "name": "Dani",
            "email": "dani@test.com",
            "password": "secret123",
            "accept_privacy": True,
        },
    )
    assert res.status_code == 201, res.text

    user = (
        await db_session.execute(select(User).where(User.email == "dani@test.com"))
    ).scalar_one()
    # Janela em vez de igualdade exata: o cadastro roda bcrypt no meio.
    assert antes + timedelta(days=7) <= user.ai_trial_ends_at <= datetime.now(timezone.utc) + timedelta(days=7)
    # E o trial não pode vazar para o teto de carteiras.
    assert user.premium_until is None


@pytest.mark.asyncio
async def test_register_rejects_password_over_72_bytes(client):
    # bcrypt trunca em 72 bytes. Sem o teto, o sufixo seria ignorado e a senha
    # longa se comportaria como uma senha de 72 bytes disfarçada.
    res = await client.post("/auth/register", json={
        "name": "Dave", "email": "dave@test.com",
        "password": "A" * 72 + "1", "accept_privacy": True,
    })
    assert res.status_code == 422
    assert any("72 bytes" in error["msg"] for error in res.json()["detail"])


@pytest.mark.asyncio
async def test_register_counts_password_bytes_not_characters(client):
    # 36 caracteres acentuados mais A1 ocupam 74 bytes e ultrapassam o limite
    # real do bcrypt apesar de passarem no max_length=128 do Pydantic.
    res = await client.post("/auth/register", json={
        "name": "Erin", "email": "erin@test.com",
        "password": "á" * 36 + "A1", "accept_privacy": True,
    })
    assert res.status_code == 422
    assert any("72 bytes" in error["msg"] for error in res.json()["detail"])


@pytest.mark.asyncio
async def test_new_passwords_use_bcrypt_sha256(client, db_session):
    from sqlalchemy import select
    from app.models.sql_models import User

    await client.post("/auth/register", json={
        "name": "Fay", "email": "fay@test.com",
        "password": "secret123", "accept_privacy": True,
    })
    user = (await db_session.execute(
        select(User).where(User.email == "fay@test.com")
    )).scalar_one()
    assert user.password_hash.startswith("$bcrypt-sha256$")


def test_verify_and_upgrade_rehashes_legacy_bcrypt():
    import bcrypt

    from app.services.auth_service import verify_and_upgrade

    # bcrypt direto, sem passlib (#102). Continua gerando o MESMO formato
    # legado que existe no banco, que é o ponto do teste.
    legacy = bcrypt.hashpw(b"secret123", bcrypt.gensalt(12)).decode("ascii")
    ok, upgraded = verify_and_upgrade("secret123", legacy)
    assert ok is True
    assert upgraded is not None and upgraded.startswith("$bcrypt-sha256$")

    ok, upgraded = verify_and_upgrade("senha-errada", legacy)
    assert ok is False
    assert upgraded is None


@pytest.mark.asyncio
async def test_login_persists_upgraded_legacy_bcrypt_hash(client, db_session):
    import bcrypt

    from app.models.sql_models import User

    user = User(
        name="Gus",
        email="gus@test.com",
        password_hash=bcrypt.hashpw(b"secret123", bcrypt.gensalt(12)).decode("ascii"),
    )
    db_session.add(user)
    await db_session.commit()

    response = await client.post(
        "/auth/login", json={"email": "gus@test.com", "password": "secret123"}
    )
    assert response.status_code == 200

    await db_session.refresh(user)
    assert user.password_hash.startswith("$bcrypt-sha256$")


@pytest.mark.asyncio
async def test_delete_account_rate_limit_is_per_user(client, mongo):
    from app.limiter import limiter

    async def register(name, email):
        response = await client.post("/auth/register", json={
            "name": name, "email": email,
            "password": "secret123", "accept_privacy": True,
        })
        assert response.status_code == 201, response.text
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    attacker = await register("Mal", "mal@test.com")
    victim = await register("Vic", "vic@test.com")

    # A fixture global desliga o limiter. Religamos só depois do cadastro para
    # medir exclusivamente o balde do DELETE /auth/me.
    limiter.reset()
    limiter.enabled = True
    try:
        for _ in range(3):
            response = await client.request(
                "DELETE", "/auth/me", headers=attacker,
                json={"confirm": True, "password": "errada"},
            )
            assert response.status_code == 401

        response = await client.request(
            "DELETE", "/auth/me", headers=victim,
            json={"confirm": True, "password": "secret123"},
        )
        assert response.status_code == 204
    finally:
        limiter.enabled = False
        limiter.reset()

@pytest.mark.asyncio
async def test_update_me_ignores_explicit_null(make_auth_client):
    ac = await make_auth_client("Alice")
    antes = (await ac.get("/auth/me")).json()

    res = await ac.put("/auth/me", json={"name": None})
    assert res.status_code == 200
    assert res.json()["name"] == antes["name"]


@pytest.mark.asyncio
async def test_update_me_rejects_long_name(make_auth_client):
    # UserRegister limita o nome a 100 chars, UserUpdate não limitava nada:
    # o valor batia no String(100) da coluna e virava 500.
    ac = await make_auth_client("Alice")
    res = await ac.put("/auth/me", json={"name": "x" * 300})
    assert res.status_code == 422


@pytest.mark.asyncio
async def test_update_me_rejects_empty_name(make_auth_client):
    ac = await make_auth_client("Alice")
    res = await ac.put("/auth/me", json={"name": ""})
    assert res.status_code == 422


@pytest.mark.asyncio
async def test_update_me_changes_name(make_auth_client):
    # Caminho feliz: a rota não tinha nenhum teste antes desta fase.
    ac = await make_auth_client("Alice")
    res = await ac.put("/auth/me", json={"name": "Nome Novo"})
    assert res.status_code == 200
    assert res.json()["name"] == "Nome Novo"


@pytest.mark.asyncio
async def test_update_me_enforces_the_same_floor_as_register(make_auth_client):
    # O cadastro exige 2 caracteres. Se o update aceitasse 1, ele viraria uma
    # porta dos fundos para um nome que o cadastro recusaria.
    ac = await make_auth_client("Alice")
    res = await ac.put("/auth/me", json={"name": "A"})
    assert res.status_code == 422

    ok = await ac.put("/auth/me", json={"name": "Al"})
    assert ok.status_code == 200


# --- Step-up de senha na troca de e-mail (issue #153) -----------------------


@pytest.mark.asyncio
async def test_update_me_email_change_without_password_401(make_auth_client):
    ac = await make_auth_client("Alice")
    antes = (await ac.get("/auth/me")).json()

    res = await ac.put("/auth/me", json={"email": "novo@test.com"})
    assert res.status_code == 401
    assert res.json()["detail"] == "Senha incorreta"

    # Linha intacta: sem senha, o e-mail não pode ter mudado no banco.
    depois = (await ac.get("/auth/me")).json()
    assert depois["email"] == antes["email"]


@pytest.mark.asyncio
async def test_update_me_email_change_wrong_password_401(make_auth_client):
    ac = await make_auth_client("Alice")
    antes = (await ac.get("/auth/me")).json()

    res = await ac.put(
        "/auth/me",
        json={"email": "novo@test.com", "current_password": "senha-errada"},
    )
    assert res.status_code == 401
    assert res.json()["detail"] == "Senha incorreta"

    depois = (await ac.get("/auth/me")).json()
    assert depois["email"] == antes["email"]


@pytest.mark.asyncio
async def test_update_me_email_change_wrong_password_does_not_leak_duplicate_email(
    make_auth_client,
):
    # Issue #160: a checagem de senha vem ANTES da consulta de e-mail
    # duplicado. Se viesse depois, "senha errada" em cima de um e-mail já
    # cadastrado ainda responderia 400 (e não 401), um oráculo de enumeração
    # de graça, sem gastar tentativa nenhuma de senha.
    dona = await make_auth_client("Dona")
    email_ja_usado = (await dona.get("/auth/me")).json()["email"]

    atacante = await make_auth_client("Mal")
    res = await atacante.put(
        "/auth/me",
        json={"email": email_ja_usado, "current_password": "senha-errada"},
    )
    assert res.status_code == 401
    assert res.json()["detail"] == "Senha incorreta"


@pytest.mark.asyncio
async def test_update_me_email_change_ok_revokes_refresh_tokens_and_notifies_old_address(
    make_auth_client, db_session, monkeypatch,
):
    import app.routers.auth as auth_router
    from sqlalchemy import select
    from app.models.sql_models import RefreshToken

    caixa = []

    async def _fake_enviar(*, para, assunto, html):
        caixa.append({"para": para, "assunto": assunto, "html": html})
        return "msg-1"

    monkeypatch.setattr(auth_router, "enviar_email", _fake_enviar)

    ac = await make_auth_client("Alice")
    antes = (await ac.get("/auth/me")).json()
    old_email = antes["email"]

    res = await ac.put(
        "/auth/me",
        json={"email": "novo@test.com", "current_password": "secret123"},
    )
    assert res.status_code == 200
    assert res.json()["email"] == "novo@test.com"

    tokens = (
        await db_session.execute(
            select(RefreshToken).where(RefreshToken.user_id == antes["id"])
        )
    ).scalars().all()
    assert tokens  # o cadastro em make_auth_client já emite um refresh token
    assert all(t.revoked for t in tokens)

    assert caixa and caixa[-1]["para"] == old_email


@pytest.mark.asyncio
async def test_update_me_email_change_ok_even_if_notice_email_fails(
    make_auth_client, monkeypatch,
):
    # Brevo ausente em dev/teste não pode desfazer uma troca já commitada.
    import app.routers.auth as auth_router
    from app.services.email_service import EmailNotConfigured

    async def _fake_enviar(*, para, assunto, html):
        raise EmailNotConfigured()

    monkeypatch.setattr(auth_router, "enviar_email", _fake_enviar)

    ac = await make_auth_client("Alice")
    res = await ac.put(
        "/auth/me",
        json={"email": "novo2@test.com", "current_password": "secret123"},
    )
    assert res.status_code == 200
    assert res.json()["email"] == "novo2@test.com"


@pytest.mark.asyncio
async def test_a_notice_skipped_for_a_missing_brevo_key_is_logged(
    make_auth_client, monkeypatch, caplog,
):
    # #165: a troca de e-mail não tem o pre-check de chave que a recuperação
    # de senha tem (503 antes de agendar), então sem BREVO_API_KEY o aviso ao
    # endereço antigo sumia sem deixar rastro — a troca concluía e ninguém
    # sabia que o aviso de segurança nunca saiu. Sem mock do enviar_email: é
    # o caminho real que precisa logar.
    import logging

    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "brevo_api_key", "")
    ac = await make_auth_client("Alice")
    antigo = (await ac.get("/auth/me")).json()["email"]

    with caplog.at_level(logging.ERROR, logger="norby.email"):
        res = await ac.put(
            "/auth/me",
            json={"email": "novo3@test.com", "current_password": "secret123"},
        )

    assert res.status_code == 200
    registros = [r for r in caplog.records if r.name == "norby.email"]
    assert any("BREVO_API_KEY" in r.getMessage() for r in registros)
    # Endereço nunca vai para o log, nem o antigo nem o novo.
    assert not any(antigo in r.getMessage() or "novo3@" in r.getMessage() for r in registros)


@pytest.mark.asyncio
async def test_update_me_email_change_invalidates_the_old_access_token(make_auth_client):
    # #156: a revogação de refresh (teste acima) não derruba o access token
    # da aba atual, que segue assinado e válido até expirar sozinho. O bump
    # de token_epoch fecha essa janela — a MESMA aba que trocou o e-mail
    # perde acesso na próxima chamada, e só um login novo (que emite um token
    # com o epoch atual) volta a funcionar.
    ac = await make_auth_client("Alice")

    res = await ac.put(
        "/auth/me",
        json={"email": "novo4@test.com", "current_password": "secret123"},
    )
    assert res.status_code == 200

    # `ac` ainda carrega o token ANTIGO: update_me não devolve um novo.
    ainda_com_token_velho = await ac.get("/auth/me")
    assert ainda_com_token_velho.status_code == 401

    login_novo = await ac.post(
        "/auth/login", json={"email": "novo4@test.com", "password": "secret123"}
    )
    assert login_novo.status_code == 200
    ac.headers["Authorization"] = f"Bearer {login_novo.json()['access_token']}"
    funciona = await ac.get("/auth/me")
    assert funciona.status_code == 200


@pytest.mark.asyncio
async def test_email_change_cascades_over_a_predecessor_still_inside_the_rotation_grace(
    make_auth_client,
):
    # Revisão do #156: mesmo buraco do teste equivalente em
    # test_password_reset.py, mas pelo lado da troca de e-mail. A query
    # antiga da cascata (`revoked IS false`) não tocava um sucessor
    # rotacionado há menos de ROTATION_REUSE_GRACE — ele já está com
    # revoked=True, e seu revoked_at recente sobrevivia à troca. Determinístico:
    # só precisa rotacionar uma vez antes do PUT.
    cookie = get_settings().refresh_cookie_name
    ac = await make_auth_client("Alice")
    r0 = ac.cookies.get(cookie)
    await ac.post("/auth/refresh")  # rotaciona r0 -> r1; r0.revoked_at fica recente

    res = await ac.put(
        "/auth/me",
        json={"email": "novo6@test.com", "current_password": "secret123"},
    )
    assert res.status_code == 200

    ac.cookies.clear()
    ac.cookies.set(cookie, r0)
    ressuscitado = await ac.post("/auth/refresh")
    assert ressuscitado.status_code == 401


@pytest.mark.asyncio
async def test_update_me_name_only_needs_no_password(make_auth_client):
    ac = await make_auth_client("Alice")
    res = await ac.put("/auth/me", json={"name": "Nome Novo"})
    assert res.status_code == 200
    assert res.json()["name"] == "Nome Novo"


@pytest.mark.asyncio
async def test_update_me_case_only_email_change_needs_no_password(make_auth_client):
    # Fix round 1: "mudou" tem que ser comparado NORMALIZADO, o mesmo
    # critério que a checagem de duplicado já usa (func.lower()). Sem isso,
    # só corrigir a CAIXA do próprio e-mail (Alice@x.com -> alice@x.com)
    # exigia senha, revogava toda sessão e mandava um aviso de segurança à
    # toa — nada mudou de fato.
    ac = await make_auth_client("Alice")
    antes = (await ac.get("/auth/me")).json()
    # Só a PARTE LOCAL em caixa alta: o `EmailStr` do Pydantic sempre grava o
    # domínio em minúsculas (case-insensitive por definição de DNS), então
    # forçar caixa alta ali não sobreviveria à validação e quebraria a
    # asserção de "armazenamento mantido" abaixo por um motivo alheio a
    # este teste.
    local, dominio = antes["email"].split("@")
    so_caixa = f"{local.upper()}@{dominio}"

    res = await ac.put("/auth/me", json={"email": so_caixa})
    assert res.status_code == 200
    # Comportamento de armazenamento mantido: a caixa nova digitada é a que
    # fica gravada — só o critério de "precisa de senha" ignora caixa.
    assert res.json()["email"] == so_caixa


@pytest.mark.asyncio
async def test_update_me_email_change_failure_rolls_back_email_and_revocation_together(
    make_auth_client, db_session, monkeypatch,
):
    # Fix round 1: a troca de e-mail e a revogação de refresh tokens têm que
    # estar na MESMA transação. Com dois commits separados, o primeiro
    # (troca de e-mail) podia ter sucesso e o segundo (revogação) falhar,
    # deixando o e-mail já trocado com os refresh tokens ainda vivos — o
    # estado exato que o #153 existe para evitar. Forçamos o ÚNICO commit da
    # rota a falhar e provamos que as duas escritas desaparecem JUNTAS.
    from sqlalchemy import select
    from sqlalchemy.exc import IntegrityError
    from sqlalchemy.ext.asyncio import AsyncSession
    from app.models.sql_models import RefreshToken

    ac = await make_auth_client("Alice")
    antes = (await ac.get("/auth/me")).json()

    async def _boom(self):
        raise IntegrityError("UPDATE users SET email=... (simulado)", {}, Exception("simulado"))

    monkeypatch.setattr(AsyncSession, "commit", _boom)

    res = await ac.put(
        "/auth/me",
        json={"email": "novo@test.com", "current_password": "secret123"},
    )
    assert res.status_code == 400
    assert res.json()["detail"] == "Email já cadastrado"

    # Restaura o commit real ANTES de consultar: as chamadas abaixo (via `ac`
    # e via `db_session`) precisam de um commit/select funcionando de verdade.
    monkeypatch.undo()

    depois = await ac.get("/auth/me")
    assert depois.json()["email"] == antes["email"]

    tokens = (
        await db_session.execute(
            select(RefreshToken).where(RefreshToken.user_id == antes["id"])
        )
    ).scalars().all()
    assert tokens and not any(t.revoked for t in tokens)


@pytest.mark.asyncio
async def test_update_me_rate_limit_is_per_user(make_auth_client):
    # Issue #160: sem teto, uma conta testava uma wordlist inteira de e-mails
    # movendo o próprio e-mail pra frente e pra trás, à velocidade do HTTP.
    from app.limiter import limiter

    ac = await make_auth_client("Alice")

    # A fixture global desliga o limiter. Religamos só depois do cadastro para
    # medir exclusivamente o balde do PUT /auth/me.
    limiter.reset()
    limiter.enabled = True
    try:
        for _ in range(10):
            res = await ac.put("/auth/me", json={"name": "Nome Novo"})
            assert res.status_code == 200

        estourou = await ac.put("/auth/me", json={"name": "Nome Novo"})
        assert estourou.status_code == 429
    finally:
        limiter.enabled = False
        limiter.reset()

