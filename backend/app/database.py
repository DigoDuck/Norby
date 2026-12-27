from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import DeclarativeBase
from motor.motor_asyncio import AsyncIOMotorClient
from app.config import get_settings

settings = get_settings()

# PostgreSQL
# Provedores gerenciados (Neon) exigem SSL; ligamos via connect_args porque o
# param `sslmode` foi removido da URL (o asyncpg não o entende). Local: sem SSL.
connect_args = {"ssl": True} if settings.database_ssl_required else {}

engine = create_async_engine(
    settings.async_database_url,  # normaliza para o driver asyncpg (ver config.py)
    echo=False,  # True em desenvolvimento pra ver SQL no terminal para debugar
    pool_size=15,  # o dashboard dispara 14 pedidos juntos, e abrir conexão custa ~20 idas ao banco
    max_overflow=15,
    # O Neon gratuito dorme com 5 minutos sem uso e fecha as conexões do lado dele. Trocar as
    # que passaram de 4 evita o 500 no primeiro pedido depois do sono. O `pool_pre_ping`
    # também evitaria, mas soma três idas ao banco a cada pedido.
    pool_recycle=240,
    connect_args=connect_args,
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

class Base(DeclarativeBase):
    pass

# MongoDB
mongo_client = AsyncIOMotorClient(settings.mongodb_url)
mongo_db = mongo_client["norby_db"]

# Collections
ai_insights_collection = mongo_db["ai_insights"]
chat_history_collection = mongo_db["chat_history"]