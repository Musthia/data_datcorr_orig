import tempfile, sqlite3
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))
from database.conexion import get_conn

def test_wal_archivo_real(tmp_path=None):
    import tempfile
    from pathlib import Path
    if tmp_path is None:
        tmp_path = Path(tempfile.mkdtemp())
    db = tmp_path / "test.db"
    with get_conn(str(db)) as conn:
        mode = conn.execute("PRAGMA journal_mode;").fetchone()[0]
        assert mode.lower() == "wal", f"no wal {mode}"
        conn.execute("CREATE TABLE t(id INTEGER PRIMARY KEY, v TEXT)")
        conn.execute("INSERT INTO t(v) VALUES ('a')")
        conn.commit()
    # reabrir y verificar persiste y múltiples conexiones
    with get_conn(str(db)) as c1, get_conn(str(db)) as c2:
        assert c1.execute("PRAGMA journal_mode;").fetchone()[0].lower()=="wal"
        assert c2.execute("SELECT count(*) FROM t").fetchone()[0]==1
        c1.execute("INSERT INTO t(v) VALUES ('b')"); c1.commit()
        assert c2.execute("SELECT count(*) FROM t").fetchone()[0]==2
    # concurrencia 2 lectores +1 escritor
    import threading
    def writer():
        with get_conn(str(db)) as c: 
            for i in range(20):
                c.execute("INSERT INTO t(v) VALUES (?)", (f"w{i}",)); c.commit()
    def reader():
        with get_conn(str(db)) as c:
            for _ in range(20): c.execute("SELECT count(*) FROM t").fetchone()
    ths = [threading.Thread(target=writer), threading.Thread(target=reader), threading.Thread(target=reader)]
    for t in ths: t.start()
    for t in ths: t.join()
    with get_conn(str(db)) as c:
        cnt=c.execute("SELECT count(*) FROM t").fetchone()[0]
        assert cnt==22, cnt
        assert c.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
    print("test_wal_archivo_real OK", db)

if __name__ == "__main__":
    test_wal_archivo_real()
    print("FASE1 WAL verde")
