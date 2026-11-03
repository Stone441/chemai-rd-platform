"""Transactional APIs for synthetic master data, evidence and human decisions."""
from contextlib import contextmanager
from datetime import datetime,timezone
import hashlib
import sqlite3
from uuid import uuid4


def _id(): return str(uuid4())
def _now(): return datetime.now(timezone.utc).isoformat(timespec='microseconds')
def _required(value,label):
    if not isinstance(value,str) or not value.strip(): raise ValueError(f'{label} required')
    return value

def _scope(site_id): return 'SITE:'+site_id if site_id else 'ORG'

class D1:
    def __init__(self,conn,org_id):
        self.conn=conn; self.org=org_id
        if conn.execute('PRAGMA foreign_keys').fetchone()[0]!=1: raise ValueError('foreign keys required')
        row=conn.execute('SELECT org_id FROM organization WHERE singleton=1').fetchone()
        if row is None or row[0]!=org_id: raise ValueError('Database organization mismatch')

    @contextmanager
    def transaction(self):
        self.conn.execute('BEGIN IMMEDIATE')
        try: yield
        except BaseException:
            self.conn.rollback(); raise
        else: self.conn.commit()

    def add_site(self,name):
        value=_id()
        with self.transaction(): self.conn.execute('INSERT INTO site VALUES(?,?,?)',(value,self.org,_required(name,'name')))
        return value

    def add_supplier(self,name,site_id=None):
        value=_id()
        with self.transaction(): self.conn.execute('INSERT INTO supplier VALUES(?,?,?,?,?)',(value,self.org,site_id,_scope(site_id),_required(name,'name')))
        return value

    def add_material(self,name,kind='unknown',supplier_id=None,site_id=None):
        value=_id()
        with self.transaction(): self.conn.execute('INSERT INTO material VALUES(?,?,?,?,?,?,?)',(value,self.org,site_id,_scope(site_id),supplier_id,_required(name,'name'),kind))
        return value

    def add_revision(self,material_id,revision_no,specification,previous_revision_id=None):
        m=self._row('material','material_id',material_id); value=_id()
        with self.transaction(): self.conn.execute('INSERT INTO material_revision VALUES(?,?,?,?,?,?,?,?,?)',(value,self.org,m['site_id'],m['scope_key'],material_id,revision_no,_required(specification,'specification'),previous_revision_id,_now()))
        return value

    def add_source(self,name,content,site_id=None):
        if not isinstance(content,bytes): raise TypeError('synthetic content must be bytes')
        value=_id(); digest=hashlib.sha256(content).hexdigest()
        with self.transaction(): self.conn.execute('INSERT INTO source_document VALUES(?,?,?,?,?,?,?,?,?)',(value,self.org,site_id,_scope(site_id),'SYNTHETIC',_required(name,'name'),content,digest,_now()))
        return value

    def verify_source(self,source_id):
        row=self._row('source_document','source_id',source_id)
        if hashlib.sha256(row['content']).hexdigest()!=row['sha256']: raise ValueError('Source integrity mismatch')
        return True

    def add_locator(self,source_id,location):
        source=self._row('source_document','source_id',source_id); self.verify_source(source_id); value=_id()
        with self.transaction(): self.conn.execute('INSERT INTO source_locator VALUES(?,?,?,?,?,?,?)',(value,self.org,source_id,source['site_id'],source['scope_key'],_required(location,'location'),_now()))
        return value

    def _verify_locator(self,locator_id):
        loc=self._row('source_locator','locator_id',locator_id); self.verify_source(loc['source_id']); return loc

    def approve_revision(self,revision_id,locator_id,actor,reason):
        self._verify_locator(locator_id); value=_id()
        with self.transaction(): self.conn.execute('INSERT INTO material_approval VALUES(?,?,?,?,?,?,?)',(value,self.org,revision_id,locator_id,_required(actor,'actor'),_required(reason,'reason'),_now()))
        return value

    def add_lot(self,revision_id,supplier_lot=None,internal_lot=None,supplier_id=None,site_id=None):
        value=_id()
        with self.transaction(): self.conn.execute('INSERT INTO material_lot VALUES(?,?,?,?,?,?,?,?,?)',(value,self.org,site_id,_scope(site_id),revision_id,supplier_id,supplier_lot,internal_lot,_now()))
        return value

    def add_external_id(self,material_id,source_system,namespace,raw_value,site_id=None):
        value=_id()
        with self.transaction(): self.conn.execute('INSERT INTO external_identifier VALUES(?,?,?,?,?,?,?,?,?,?)',(value,self.org,site_id,_scope(site_id),material_id,_required(source_system,'source_system'),_required(namespace,'namespace'),_required(raw_value,'raw_value'),'identity-v1','active'))
        return value

    def add_candidate(self,alias,source_system,context_key,material_id,locator_id,site_id=None):
        self._verify_locator(locator_id); value=_id()
        with self.transaction(): self.conn.execute('INSERT INTO alias_candidate VALUES(?,?,?,?,?,?,?,?,?,?)',(value,self.org,site_id,_scope(site_id),_required(alias,'alias'),_required(source_system,'source_system'),_required(context_key,'context_key'),material_id,locator_id,_now()))
        return value

    def decide(self,candidate_id,outcome,locator_id,actor,reason):
        if outcome not in ('approve','reject','revoke'): raise ValueError('unknown decision')
        self._verify_locator(locator_id); actor=_required(actor,'actor'); reason=_required(reason,'reason')
        with self.transaction():
            candidate=self._row('alias_candidate','candidate_id',candidate_id)
            current=self.conn.execute('SELECT * FROM alias_mapping WHERE org_id=? AND candidate_id=? AND valid_to IS NULL',(self.org,candidate_id)).fetchone()
            if outcome=='revoke' and current is None: raise ValueError('No active approval to revoke')
            if outcome in ('approve','reject') and current is not None: raise ValueError('Active approval must be revoked first')
            last=self.conn.execute('SELECT decision_id FROM review_decision WHERE org_id=? AND candidate_id=? ORDER BY rowid DESC LIMIT 1',(self.org,candidate_id)).fetchone()
            predecessor=current['approval_decision_id'] if outcome=='revoke' else (last['decision_id'] if last else None)
            when=_now(); decision_id=_id()
            self.conn.execute('INSERT INTO review_decision VALUES(?,?,?,?,?,?,?,?,?)',(decision_id,self.org,candidate_id,outcome,actor,reason,locator_id,when,predecessor))
            if outcome=='approve':
                self.conn.execute('INSERT INTO alias_mapping VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',(_id(),self.org,candidate_id,decision_id,candidate['proposed_material_id'],candidate['scope_key'],candidate['source_system'],candidate['context_key'],candidate['alias'],when,None,None))
            elif outcome=='revoke': self.conn.execute('UPDATE alias_mapping SET valid_to=?,revoke_decision_id=? WHERE org_id=? AND mapping_id=?',(when,decision_id,self.org,current['mapping_id']))
        return decision_id

    def approved_aliases(self,site_id=None,as_of=None):
        query='SELECT * FROM alias_mapping WHERE org_id=? AND scope_key=?'; args=[self.org,_scope(site_id)]
        if as_of is None: query+=' AND valid_to IS NULL'
        else:
            instant=datetime.fromisoformat(as_of.replace('Z','+00:00'))
            if instant.tzinfo is None: raise ValueError('as_of must include timezone')
            instant=instant.astimezone(timezone.utc).isoformat(timespec='microseconds')
            query+=' AND valid_from<=? AND (valid_to IS NULL OR valid_to>?)'; args.extend([instant,instant])
        return [dict(row) for row in self.conn.execute(query,args)]

    def _row(self,table,key,value):
        # Internal fixed identifiers only; never pass user-controlled table names.
        row=self.conn.execute(f'SELECT * FROM {table} WHERE org_id=? AND {key}=?',(self.org,value)).fetchone()
        if row is None: raise ValueError(f'{table} not found in organization')
        return row
