import atexit
import os
import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

# Charge les variables d'environnement depuis le fichier .env
load_dotenv()

_pool: ConnectionPool | None = None


def get_conninfo() -> str:
    """Construit la chaîne de connexion PostgreSQL à partir des variables d'environnement."""
    return psycopg.conninfo.make_conninfo(
        host=os.getenv("PGHOST", "localhost"),
        port=int(os.getenv("PGPORT", "5432")),
        dbname=os.getenv("PGDATABASE", "CGDB"),
        user=os.getenv("PGUSER", "postgres"),
        password=os.getenv("PGPASSWORD", "TCmac5353!?1"),
    )


def get_pool() -> ConnectionPool:
    """Retourne l'instance unique du pool de connexions (initialisation paresseuse)."""
    global _pool
    if _pool is None or _pool.closed:
        _pool = ConnectionPool(
            conninfo=get_conninfo(),
            min_size=int(os.getenv("PGPOOL_MIN_SIZE", "1")),
            max_size=int(os.getenv("PGPOOL_MAX_SIZE", "10")),
            timeout=float(os.getenv("PGPOOL_TIMEOUT", "30.0")),
            max_idle=float(os.getenv("PGPOOL_MAX_IDLE", "300.0")),
            kwargs={"row_factory": dict_row},
            open=True,
        )
    return _pool


def close_pool() -> None:
    """Ferme proprement toutes les connexions du pool."""
    global _pool
    if _pool is not None and not _pool.closed:
        _pool.close()
        _pool = None


# Assure la fermeture propre du pool à l'arrêt du processus Python
atexit.register(close_pool)


def get_connexion():
    """
    Fournit une connexion issue du pool sous forme de gestionnaire de contexte.
    Usage standard :
        with get_connexion() as conn:
            with conn.cursor() as cur:
                cur.execute(...)
    """
    return get_pool().connection()