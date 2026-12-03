"""TEST HARNESS: throwaway PostgreSQL+PostGIS cluster with the Supabase stub, all migrations, policies and seeds."""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def pg_bin() -> Path | None:
    base = Path("/usr/lib/postgresql")
    if os.environ.get("PGBIN"):
        return Path(os.environ["PGBIN"])
    if not base.exists():
        return None
    vers = sorted((p for p in base.iterdir() if (p / "bin" / "initdb").exists()), key=lambda p: [int(x) for x in p.name.split(".") if x.isdigit()])
    # Prefer the newest server version that actually has PostGIS installed (runners may carry several versions).
    with_postgis = [v for v in vers if Path(f"/usr/share/postgresql/{v.name}/extension/postgis.control").exists()]
    pick = (with_postgis or vers)
    return pick[-1] / "bin" if pick else None


class Cluster:
    def __init__(self, port: int = 55441):
        self.bin = pg_bin()
        if not self.bin or not shutil.which("psql"):
            raise RuntimeError("PostgreSQL server binaries / psql not available")
        self.port = port
        self.data = Path(tempfile.mkdtemp(prefix="aether-pg-"))
        self.runas = ["sudo", "-u", "postgres"] if os.geteuid() == 0 else []
        if self.runas:
            shutil.chown(self.data, "postgres")
        self.dsn = f"postgresql://postgres@localhost:{port}/postgres"

    def _run(self, *args: str) -> None:
        subprocess.run([*self.runas, *args], check=True, capture_output=True)

    def start(self) -> Cluster:
        self._run(str(self.bin / "initdb"), "-D", str(self.data), "-U", "postgres", "-A", "trust")
        self._run(str(self.bin / "pg_ctl"), "-D", str(self.data), "-o", f"-p {self.port} -k /tmp", "-l", str(self.data / "log"), "-w", "start")
        env = os.environ | {"DATABASE_URL": self.dsn, "PGOPTIONS": "-c client_min_messages=warning"}
        subprocess.run(["psql", self.dsn, "-v", "ON_ERROR_STOP=1", "-q", "-f", str(ROOT / "database/tests/supabase_stub.sql")], check=True, env=env, capture_output=True)
        subprocess.run([str(ROOT / "scripts/db-apply.sh")], check=True, env=env, capture_output=True)
        return self

    def psql(self, sql_text: str) -> None:
        subprocess.run(["psql", self.dsn, "-v", "ON_ERROR_STOP=1", "-q", "-c", sql_text], check=True, capture_output=True)

    def stop(self) -> None:
        subprocess.run([*self.runas, str(self.bin / "pg_ctl"), "-D", str(self.data), "-m", "immediate", "stop"], capture_output=True)
        shutil.rmtree(self.data, ignore_errors=True)


def main() -> None:
    """CLI for scripts: `python pgcluster.py start <port> <seed.sql>` prints DSN and DATA dir; `stop <datadir>`."""
    import sys
    if sys.argv[1] == "start":
        c = Cluster(port=int(sys.argv[2])).start()
        if len(sys.argv) > 3:
            subprocess.run(["psql", c.dsn, "-v", "ON_ERROR_STOP=1", "-q", "-f", sys.argv[3]], check=True, capture_output=True)
        print(c.dsn)
        print(c.data)
    elif sys.argv[1] == "stop":
        runas = ["sudo", "-u", "postgres"] if os.geteuid() == 0 else []
        bin_ = pg_bin()
        subprocess.run([*runas, str(bin_ / "pg_ctl"), "-D", sys.argv[2], "-m", "immediate", "stop"], capture_output=True)
        shutil.rmtree(sys.argv[2], ignore_errors=True)


if __name__ == "__main__":
    main()
