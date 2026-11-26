import sqlite3
from controller.auditoria_movimientos import ensure_schema, set_current_user

def test_auditoria_registra_cambio(tmp_path):
    p=tmp_path/'x.db'; c=sqlite3.connect(p)
    c.execute('create table Datcorr_database (id_Datcorr_database integer primary key, estado text, expediente text)')
    c.execute("insert into Datcorr_database values (1,'ABIERTO','E-1')")
    ensure_schema(c); set_current_user('ana'); c.execute("update Datcorr_database set estado='CERRADO' where id_Datcorr_database=1"); c.commit()
    row=c.execute('select estado_anterior,estado_nuevo,usuario_login from MovimientosEstado').fetchone(); assert row==('ABIERTO','CERRADO','ana')

def test_no_registra_si_no_cambia(tmp_path):
    p=tmp_path/'x.db'; c=sqlite3.connect(p); c.execute('create table Datcorr_database (id_Datcorr_database integer primary key, estado text)'); c.execute("insert into Datcorr_database values (1,'A')"); ensure_schema(c); c.execute("update Datcorr_database set estado='A' where id_Datcorr_database=1"); c.commit(); assert c.execute('select count(*) from MovimientosEstado').fetchone()[0]==0
