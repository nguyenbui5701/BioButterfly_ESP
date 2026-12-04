"""Read-only verification of the private fake archive; never opens device ports."""
import json
from pathlib import Path
from obs_runtime import ROLES, MAX_STREAM, MAX_EVENTS, index_archive_v2, need, sha

MAX_JOURNAL_BYTES = 16 * 1024 * 1024

def reopen(folder, expected_builds, complete=True):
    root=Path(folder)
    need(root.is_dir() and not root.is_symlink(),'archive directory')
    files={r+'_'+d+'.raw':(r,d) for r in ROLES for d in ('in','out')}
    need(set(x.name for x in root.iterdir())==set(files)|{'journal.json'},'archive inventory')
    def read(name,limit):
        p=root/name
        need(p.is_file() and not p.is_symlink() and p.stat().st_size<=limit,'archive file bound')
        with p.open('rb') as f: data=f.read(limit+1)
        need(len(data)<=limit,'archive file bound');return data
    def unique(pairs):
        obj={}
        for k,v in pairs:
            need(k not in obj,'duplicate JSON key');obj[k]=v
        return obj
    meta=json.loads(read('journal.json',MAX_JOURNAL_BYTES),object_pairs_hook=unique)
    need(type(meta) is dict and set(meta)=={'streams','events','builds','stopped'},'archive manifest schema')
    need(meta['builds']==expected_builds and type(meta['stopped']) is bool,'archive identity')
    need(type(meta['events']) is list and len(meta['events'])<=MAX_EVENTS,'journal bound')
    need(type(meta['streams']) is dict and set(meta['streams'])==set(files),'stream manifest')
    need(not complete or not meta['stopped'],'terminal archive cannot qualify')
    streams={}
    for name,key in files.items():
        item=meta['streams'][name];raw=read(name,MAX_STREAM)
        need(type(item) is dict and set(item)=={'bytes','sha256'} and type(item['bytes']) is int and item['bytes']==len(raw) and item['sha256']==sha(raw),'archive stream identity')
        streams[key]=raw
    result=index_archive_v2(streams,meta['events'],expected_builds,complete)
    result['archived_stop']=meta['stopped']
    return result
