import sys
from pathlib import Path

import psycopg

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from src.core.config import obter_database_url

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"


def garantir_tabela_controle(conexao: psycopg.Connection) -> None:
    with conexao.cursor() as cursor:
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                versao VARCHAR(120) PRIMARY KEY,
                aplicada_em TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
            """
        )
    conexao.commit()


def listar_versoes_aplicadas(conexao: psycopg.Connection) -> set[str]:
    with conexao.cursor() as cursor:
        cursor.execute("SELECT versao FROM schema_migrations")
        return {linha[0] for linha in cursor.fetchall()}


def executar_migracoes(database_url: str | None = None) -> list[str]:
    url = database_url or obter_database_url()
    arquivos = sorted(MIGRATIONS_DIR.glob("*.sql"))
    aplicadas_agora: list[str] = []

    with psycopg.connect(url, prepare_threshold=None) as conexao:
        garantir_tabela_controle(conexao)
        ja_aplicadas = listar_versoes_aplicadas(conexao)

        for arquivo in arquivos:
            versao = arquivo.name
            if versao in ja_aplicadas:
                continue
            sql = arquivo.read_text(encoding="utf-8")
            with conexao.transaction():
                with conexao.cursor() as cursor:
                    cursor.execute(sql)
                    cursor.execute(
                        "INSERT INTO schema_migrations (versao) VALUES (%s)",
                        (versao,),
                    )
            aplicadas_agora.append(versao)

    return aplicadas_agora


if __name__ == "__main__":
    resultado = executar_migracoes()
    if resultado:
        print(f"Migrações aplicadas: {', '.join(resultado)}")
    else:
        print("Nenhuma migração pendente.")
