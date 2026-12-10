"""Helpers shared by the OneLake orphan file scripts (onelake_remove_orphan_files.py, onelake_orphan_files_replay.py)."""

import subprocess

import duckdb

CATALOG_URI = "https://onelake.table.fabric.microsoft.com/iceberg"


def literal(value):
    return "'" + value.replace("'", "''") + "'"


def check(condition, message):
    if not condition:
        raise AssertionError(message)
    print(f"ok   {message}")


def storage_token():
    """A storage.azure.com token of the az cli login. Fails loudly when az fails."""
    token = subprocess.run(
        [
            "az",
            "account",
            "get-access-token",
            "--resource",
            "https://storage.azure.com",
            "--query",
            "accessToken",
            "-o",
            "tsv",
        ],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    if not token:
        raise RuntimeError("az account get-access-token returned an empty token")
    return token


def connect(extension):
    con = duckdb.connect(config={"allow_unsigned_extensions": "true"})
    # core_nightly: the azure extension of DuckDB 2.0.1 fails any listing that meets OneLake's sparse _delta_log
    # entry (duckdb-azure#226, fixed in #227)
    con.execute("INSTALL azure FROM core_nightly; LOAD azure")
    con.execute(f"LOAD {literal(extension)}")
    con.execute("SET azure_transport_option_type = 'curl'")
    return con


def attach_onelake(con, warehouse, name="onelake"):
    """Attach the OneLake Iceberg catalog. The catalog takes a storage.azure.com bearer token; the files use the az
    cli login, with the same identity."""
    con.execute(f"CREATE SECRET onelake_catalog (TYPE iceberg, TOKEN {literal(storage_token())})")
    con.execute("CREATE SECRET onelake_files (TYPE azure, PROVIDER credential_chain, CHAIN 'cli')")
    con.execute(
        f"ATTACH {literal(warehouse)} AS {name} (TYPE iceberg, URI {literal(CATALOG_URI)}, "
        "SECRET onelake_catalog, ACCESS_DELEGATION_MODE 'none')"
    )
