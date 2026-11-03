"""Only SYNTHETIC examples; exercise persistence, scope and evidence invariants."""
import hashlib
import sqlite3
from uuid import uuid4
import pytest
from chem_ai_poc.d1.db import initialize,open_db,migrate,backup,restore
from chem_ai_poc.d1.service import D1

@pytest.fixture
def env(tmp_path):
    org=str(uuid4()); path=tmp_path/'org.sqlite'; conn=initialize(path,org,'SYNTHETIC organization')
    service=D1(conn,org)
    yield service,path
    conn.close()

def evidence(s,site=None):
    source=s.add_source('SYNTHETIC evidence',b'SYNTHETIC source bytes',site)
    return s.add_locator(source,'Sheet1!A2')

def approved(s,name='SYN resin',supplier=None,site=None,loc=None):
    loc=loc or evidence(s,site); material=s.add_material(name,'mixture',supplier,site)
    revision=s.add_revision(material,1,'SYN specification')
    s.approve_revision(revision,loc,'SYN reviewer','SYN checked')
    return material,revision

def test_init_migration_and_org_validation(env):
    s,path=env
    assert s.conn.execute('PRAGMA foreign_keys').fetchone()[0]==1
    migrate(s.conn); assert s.conn.execute('SELECT count(*) FROM schema_migration').fetchone()[0]==1
    with pytest.raises(ValueError,match='organization mismatch'): open_db(path,str(uuid4()))
    with pytest.raises(FileExistsError): initialize(path,str(uuid4()),'x')

def test_backup_restore_new_path_integrity(env,tmp_path):
    s,path=env; material,_=approved(s)
    copy=tmp_path/'backup.sqlite'; restored=tmp_path/'restored.sqlite'
    backup(s.conn,copy); restore(copy,restored,s.org)
    c=open_db(restored,s.org); assert c.execute('SELECT material_id FROM material').fetchone()[0]==material
    assert c.execute('PRAGMA foreign_key_check').fetchall()==[]; c.close()
    with pytest.raises(FileExistsError): backup(s.conn,copy)
    with pytest.raises(ValueError): restore(copy,tmp_path/'wrong.sqlite',str(uuid4()))

def test_cross_organization_rejected_db_and_service(env,tmp_path):
    s,path=env; foreign=str(uuid4()); other=initialize(tmp_path/'other.sqlite',foreign,'SYN B'); t=D1(other,foreign)
    foreign_material,_=approved(t); local_evidence=evidence(s)
    with pytest.raises(sqlite3.IntegrityError): s.add_candidate('same','erp','scope',foreign_material,local_evidence)
    with pytest.raises(sqlite3.IntegrityError):
        s.conn.execute('INSERT INTO material(org_id,material_id,site_id,scope_key,supplier_id,name,kind) VALUES(?,?,NULL,?,?,?,?)',(foreign,str(uuid4()),'ORG',None,'x','unknown'))
    other.close()

def test_sites_and_organization_level_inheritance(env):
    s,_=env; a=s.add_site('A'); b=s.add_site('B'); global_supplier=s.add_supplier('SYN Global'); site_supplier=s.add_supplier('SYN local',a)
    s.add_material('SYN permitted','mixture',global_supplier,b)
    with pytest.raises(sqlite3.IntegrityError): s.add_material('SYN denied','mixture',site_supplier,b)
    with pytest.raises(sqlite3.IntegrityError): s.add_material('SYN denied','mixture',site_supplier,None)
    loc=evidence(s,a); mat=s.add_material('SYN A','mixture',site_id=a); rev=s.add_revision(mat,1,'SYN')
    with pytest.raises(sqlite3.IntegrityError): s.approve_revision(rev,evidence(s,b),'reviewer','reason')
    s.approve_revision(rev,loc,'reviewer','reason')
    with pytest.raises(sqlite3.IntegrityError): s.add_candidate('x','erp','c',mat,loc,b)

def test_identity_conflict_and_immutable_versions(env):
    s,_=env; supplier_a=s.add_supplier('SYN A'); supplier_b=s.add_supplier('SYN B')
    a,ra=approved(s,'same name',supplier_a); b,rb=approved(s,'same name',supplier_b)
    assert a!=b and ra!=rb
    s.add_external_id(a,'ERP','material','0007')
    with pytest.raises(sqlite3.IntegrityError): s.add_external_id(b,'ERP','material','0007')
    s.add_external_id(b,'ERP','material','7')
    with pytest.raises(sqlite3.IntegrityError): s.conn.execute('UPDATE material_revision SET specification=? WHERE revision_id=?',('changed',ra))
    rb2=s.add_revision(b,2,'SYN new spec',rb); assert rb2!=rb
    with pytest.raises(sqlite3.IntegrityError): s.add_revision(a,2,'SYN bad predecessor',rb)

def test_lot_requires_approved_revision_and_identity(env):
    s,_=env; material=s.add_material('SYN resin','mixture'); revision=s.add_revision(material,1,'SYN spec')
    with pytest.raises(sqlite3.IntegrityError): s.add_lot(revision,supplier_lot='LOT1')
    s.approve_revision(revision,evidence(s),'SYN user','reviewed')
    s.add_lot(revision,supplier_lot='LOT1')
    with pytest.raises(sqlite3.IntegrityError): s.add_lot(revision,supplier_lot='LOT1')
    with pytest.raises(sqlite3.IntegrityError): s.add_lot(revision)

def test_candidate_approval_revocation_and_history(env):
    s,_=env; loc=evidence(s); material,_=approved(s,loc=loc); candidate=s.add_candidate('别名','ERP','scope',material,loc)
    assert s.approved_aliases()==[]
    s.decide(candidate,'approve',loc,'SYN reviewer','SYN evidence checked'); active=s.approved_aliases(); assert len(active)==1
    timestamp=active[0]['valid_from']; s.decide(candidate,'revoke',loc,'SYN reviewer','SYN revoked')
    assert s.approved_aliases()==[] and s.approved_aliases(as_of=timestamp)[0]['material_id']==material
    s.decide(candidate,'approve',loc,'SYN reviewer','SYN rechecked'); assert len(s.approved_aliases())==1
    assert [r[0] for r in s.conn.execute('SELECT outcome FROM review_decision ORDER BY rowid')]==['approve','revoke','approve']

def test_unapproved_material_and_collision_roll_back(env):
    s,_=env; loc=evidence(s); unapproved=s.add_material('SYN unapproved','mixture'); s.add_revision(unapproved,1,'SYN spec')
    cand=s.add_candidate('same','ERP','scope',unapproved,loc)
    with pytest.raises(sqlite3.IntegrityError): s.decide(cand,'approve',loc,'reviewer','reason')
    assert s.conn.execute('SELECT count(*) FROM review_decision').fetchone()[0]==0 and s.approved_aliases()==[]
    material,_=approved(s,loc=loc); first=s.add_candidate('same','ERP','scope',material,loc); s.decide(first,'approve',loc,'reviewer','reason')
    second_material,_=approved(s,'SYN other',loc=loc); second=s.add_candidate('same','ERP','scope',second_material,loc)
    with pytest.raises(sqlite3.IntegrityError): s.decide(second,'approve',loc,'reviewer','reason')
    assert s.conn.execute('SELECT count(*) FROM review_decision WHERE candidate_id=?',(second,)).fetchone()[0]==0

def test_evidence_integrity_and_immutable_decisions(env):
    s,_=env; source=s.add_source('SYN source',b'actual synthetic bytes'); loc=s.add_locator(source,'Sheet1!A2')
    assert s.verify_source(source)
    row=s.conn.execute('SELECT sha256 FROM source_document WHERE source_id=?',(source,)).fetchone(); assert row[0]==hashlib.sha256(b'actual synthetic bytes').hexdigest()
    with pytest.raises(sqlite3.IntegrityError): s.conn.execute('UPDATE source_document SET content=? WHERE source_id=?',(b'other',source))
    material,_=approved(s,loc=loc); candidate=s.add_candidate('SYN','ERP','c',material,loc)
    with pytest.raises(ValueError): s.decide(candidate,'approve',str(uuid4()),'reviewer','reason')
    with pytest.raises(ValueError): s.decide(candidate,'approve',loc,'','reason')
    decision=s.decide(candidate,'approve',loc,'reviewer','reason')
    with pytest.raises(sqlite3.IntegrityError): s.conn.execute('DELETE FROM review_decision WHERE decision_id=?',(decision,))

def test_unknown_material_cannot_be_approved(env):
    s,_=env; m=s.add_material('unknown'); rev=s.add_revision(m,1,'unknown spec'); loc=evidence(s)
    with pytest.raises(sqlite3.IntegrityError): s.approve_revision(rev,loc,'reviewer','reason')

def test_same_lot_across_revision_is_not_duplicated(env):
    s,_=env; loc=evidence(s); m,r1=approved(s,loc=loc); r2=s.add_revision(m,2,'SYN updated',r1); s.approve_revision(r2,loc,'reviewer','reason')
    s.add_lot(r1,supplier_lot='SYN LOT')
    with pytest.raises(sqlite3.IntegrityError): s.add_lot(r2,supplier_lot='SYN LOT')

def test_revision_chain_and_unapproved_external_id(env):
    s,_=env; m=s.add_material('SYN A','mixture'); r=s.add_revision(m,1,'first')
    with pytest.raises(sqlite3.IntegrityError): s.add_external_id(m,'ERP','id','x')
    with pytest.raises(sqlite3.IntegrityError): s.add_revision(m,2,'missing predecessor')
    with pytest.raises(sqlite3.IntegrityError): s.add_revision(m,3,'gap',r)

def test_migration_checksum_and_transaction_rollback(env):
    s,_=env
    s.conn.execute('UPDATE schema_migration SET checksum=? WHERE version=1',('bad',))
    with pytest.raises(RuntimeError,match='changed'): migrate(s.conn)
    with pytest.raises(RuntimeError):
        with s.transaction():
            s.conn.execute('INSERT INTO supplier VALUES(?,?,?,?,?)',(str(uuid4()),s.org,None,'ORG','SYN transient'))
            raise RuntimeError('injected failure')
    assert s.conn.execute('SELECT count(*) FROM supplier').fetchone()[0]==0

def test_second_organization_uses_independent_codes(env,tmp_path):
    s,_=env; other_org=str(uuid4()); other=initialize(tmp_path/'second.sqlite',other_org,'SYN B'); t=D1(other,other_org)
    a,ra=approved(s); b,rb=approved(t)
    s.add_external_id(a,'ERP','material','0007'); t.add_external_id(b,'ERP','material','0007')
    s.add_lot(ra,supplier_lot='SYN SAME LOT'); t.add_lot(rb,supplier_lot='SYN SAME LOT')
    assert a!=b; other.close()

def test_as_of_requires_timezone(env):
    s,_=env
    with pytest.raises(ValueError,match='timezone'): s.approved_aliases(as_of='2026-01-01T00:00:00')

def test_migration_failure_rolls_back_schema(tmp_path,monkeypatch):
    import chem_ai_poc.d1.db as db
    c=db._connect(tmp_path/'failed.sqlite')
    monkeypatch.setattr(db,'migration_sql',lambda:'CREATE TABLE example(id INTEGER); THIS IS NOT SQL;')
    with pytest.raises(sqlite3.OperationalError): db.migrate(c)
    assert c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='example'").fetchone() is None
    assert c.execute('SELECT count(*) FROM schema_migration').fetchone()[0]==0
    c.close()

def test_direct_mapping_without_review_is_rejected(env):
    s,_=env; loc=evidence(s); m,_=approved(s,loc=loc); c=s.add_candidate('SYN alias','ERP','ctx',m,loc)
    with pytest.raises(sqlite3.IntegrityError):
        s.conn.execute('INSERT INTO alias_mapping VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',(str(uuid4()),s.org,c,str(uuid4()),m,'ORG','ERP','ctx','SYN alias','2026-11-03T00:00:00+00:00',None,None))
    assert not s.approved_aliases()
