"""OBS3-only local admission, independent prehook and one-use build path.
No receipt is issued by this module. The separate exact SA/Owner release record
must be installed by the trusted local Owner after source freeze. No device API.
"""
import argparse
import hashlib
import importlib.util
import json
import os
import re
import secrets
import subprocess
import sys
from pathlib import Path, PurePosixPath
from obs3_admission import E, G, F, ROLES, GATES, PRIVATE, ROLE_PATHS, SOURCE_PATHS, HOST_PATHS, RX1_HOST_PATHS, need, digest, hexid
from obs3_preflight import BASE, blob
from obs3_offline import alias_free, clean_env, reject_overrides, collect_offline

MANIFEST_SHA='de450c739d91b3c45aca83ffbbd7d5d0f8e2e9df95c4cc3eae279cd6718d5294'
PRIOR_APPS={'tx':(821088,'56cd2fbe6f1ded1b564e966bab1486d000006ac039b565346299f0babf38cf22'),'rx':(799536,'ce09406e0fedba1da29f7b020817b65a2de816198c557f11266afcc987e88f23')}
PKGS={'framework-arduinoespressif32':'3.20017.0','tool-esptoolpy':'1.40501.0','toolchain-xtensa-esp32':'8.4.0+2021r2-patch5','toolchain-riscv32-esp':'8.4.0+2021r2-patch5','tool-scons':'4.40801.0'}
CHIPS={'fcl_tx':('esp32','toolchain-xtensa-esp32','xtensa-esp32-elf'),'fcl_rx':('esp32c3','toolchain-riscv32-esp','riscv32-esp-elf')}
from obs3_mem1_predecessor import OLD_HEAD, OLD_TREE, OLD_ADMISSION, collect_predecessor
import obs3_rx1_lineage as rx1
from obs3_rx1_lineage import NAMESPACE, RELEASE, RECEIPT, ADMISSION_DIR, TX_HEAD, TX_TREE, TX_ADMISSION, SCOPE, OWNER_PREFIX, RX_ROLE


def sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda:f.read(65536),b''):h.update(b)
    return h.hexdigest()


def read_json(p):
    p=Path(p);need(p.is_file() and not p.is_symlink() and p.stat().st_size<=8*1024*1024,'invalid local JSON')
    def unique(pairs):
        out={}
        for k,v in pairs:need(k not in out,'duplicate local JSON key');out[k]=v
        return out
    return json.loads(p.read_bytes(),object_pairs_hook=unique)


def exclusive(p,d):
    with Path(p).open('x',encoding='utf-8') as f:
        json.dump(d,f,sort_keys=True);f.write('\n');f.flush();os.fsync(f.fileno())


def command(args):
    env=dict(clean_env(),GIT_OPTIONAL_LOCKS='0',PYTHONDONTWRITEBYTECODE='1',PLATFORMIO_SETTING_ENABLE_TELEMETRY='no',PLATFORMIO_SETTING_CHECK_PLATFORMIO_INTERVAL='0')
    p=subprocess.run([str(a) for a in args],capture_output=True,text=True,timeout=30,check=False,env=env)
    need(p.returncode==0,'read-only tool exit');return p.stdout


def collect_sdk(core,run=command):
    core=Path(core).resolve();packages=core/'packages';framework=packages/'framework-arduinoespressif32'
    need(read_json(core/'platforms/espressif32/platform.json')['version']=='6.9.0','platform version')
    identities={'platform':sha(core/'platforms/espressif32/platform.json'),'packages':{}}
    for n,v in PKGS.items():
        p=packages/n/'package.json';need(read_json(p)['version']==v,'package version '+n);identities['packages'][n]=sha(p)
    identities['pio']=run([sys.executable,'-I','-B','-m','platformio','--version']).strip();need(identities['pio'].startswith('PlatformIO Core, version '),'PIO identity')
    exe='.exe' if os.name=='nt' else ''
    for role,(chip,tool,prefix) in CHIPS.items():
        sdk=framework/'tools/sdk'/chip;header=sdk/'include/mbedtls/mbedtls/include/mbedtls/constant_time.h';archive=sdk/'lib/libmbedcrypto.a';version=sdk/'include/esp_common/include/esp_idf_version.h';nm=packages/tool/'bin'/(prefix+'-nm'+exe);cc=packages/tool/'bin'/(prefix+'-g++'+exe)
        paths={'header':header,'archive':archive,'version':version,'nm':nm,'compiler':cc}
        need(all(p.is_file() for p in paths.values()),'SDK input missing '+role)
        need(re.search(rb'int\s+mbedtls_ct_memcmp\s*\(\s*const void\s*\*\s*\w+\s*,\s*const void\s*\*\s*\w+\s*,\s*size_t\s+\w+\s*\)\s*;',header.read_bytes()) is not None,'SDK declaration '+role)
        for k,v in (('MAJOR',4),('MINOR',4),('PATCH',7)):
            need(re.search(rb'^\s*#\s*define\s+ESP_IDF_VERSION_'+k.encode()+rb'\s+'+str(v).encode()+rb'\b',version.read_bytes(),re.M) is not None,'SDK 4.4.7 '+role)
        need(re.search(r'^\s*[0-9a-fA-F]+\s+T\s+mbedtls_ct_memcmp\s*$',run([nm,'-g','--defined-only',archive]),re.M) is not None,'SDK C symbol '+role)
        ccversion=run([cc,'--version']).splitlines()[0];need('8.4.0' in ccversion,'compiler version '+role)
        identities[role]={'files':{k:{'path':str(p.resolve()),'sha256':sha(p)} for k,p in paths.items()},'version':ccversion}
    return identities


def git(repo,*args):return command(['git','-C',repo,*args]).strip()
def common(repo):return Path(git(repo,'rev-parse','--path-format=absolute','--git-common-dir')).resolve()


def collect_source(repo,head):
    repo=alias_free(repo);need(hexid(head,40) and Path(git(repo,'rev-parse','--show-toplevel')).resolve()==repo,'source root')
    need(git(repo,'rev-parse','HEAD')==head and not git(repo,'status','--porcelain','--untracked-files=all'),'source changed/dirty')
    remote=git(repo,'remote','get-url','origin').lower().removesuffix('.git');need(remote in ('https://github.com/nguyenbui5701/biobutterfly_esp','git@github.com:nguyenbui5701/biobutterfly_esp'),'repository identity')
    command(['git','-C',repo,'merge-base','--is-ancestor',BASE,head])
    def tree(ref):
        result={}
        for line in git(repo,'ls-tree','-r',ref).splitlines():
            meta,path=line.split('\t',1);mode,kind,identity=meta.split();result[path]=(mode,kind,identity)
        return result
    current,old=tree(head),tree(BASE);frozen={p:v[2] for p,v in old.items() if v[1]=='blob' and ((p.startswith('experiments/') and not p.startswith(E)) or p in (E+'include/fc_link.h',E+'src/fc_link.cpp',E+'src/fc_crypto.cpp'))}
    need(len(frozen)==132 and all(current.get(p)==old[p] for p in frozen),'frozen132 identity')
    scope={p:v for p,v in current.items() if p.startswith(E) or p in frozen}
    historical=tuple(p for p in HOST_PATHS if p not in RX1_HOST_PATHS) if head==TX_HEAD else HOST_PATHS
    need(set(SOURCE_PATHS+historical)<=set(scope),'compile/host closure missing')
    for p,(mode,kind,identity) in scope.items():
        f=alias_free(repo/p);need(kind=='blob' and mode in ('100644','100755') and f.is_file() and not f.is_symlink() and f.resolve().is_relative_to(repo),'unsafe tracked source path')
        need(blob(f.read_bytes())==identity,'checkout blob mismatch '+p)
    compile_dirs={p for p in current if p.startswith(E+'include/') or p.startswith(E+'src/')}
    need(compile_dirs=={p for p in SOURCE_PATHS if p.startswith(E+'include/') or p.startswith(E+'src/')},'unexpected tracked compile input')
    need(not any(p.startswith(E+'lib/') for p in current),'unexpected local library')
    # Inspect the filesystem as well as Git's ignored inventory: an ignored
    # library, empty alias directory or frozen upstream shadow can alter inputs.
    roots=tuple(prefix+d for prefix in (E,G,F) for d in ('include','src'))+(E+'test',E+'lib')
    allowed=set(current)|{E+p for p in PRIVATE}
    for root in roots:
        path=repo/root
        if not path.exists() and not path.is_symlink():continue
        alias_free(path);need(path.is_dir(),'compile root identity')
        for folder,dirs,files in os.walk(path,followlinks=False):
            for name in dirs+files:
                f=alias_free(Path(folder)/name)
                if name in files:need(f.relative_to(repo).as_posix() in allowed,'extra ignored build input')
    project=repo/E
    for item in project.iterdir():
        alias_free(item)
        if item.suffix.lower()=='.ini':need(item.name=='platformio.ini','PIO override')
        if item.is_file():need(item.relative_to(repo).as_posix() in current,'unsupported project root input')
    for name in ('.pio','.pio/build','.pio/build/fcl_tx','.pio/build/fcl_rx'):
        q=project/name
        if q.exists() or q.is_symlink():alias_free(q);need(q.is_dir(),'build directory identity')
    libdeps=project/'.pio/libdeps'
    if libdeps.exists() or libdeps.is_symlink():
        alias_free(libdeps);need(libdeps.is_dir(),'unsupported local libdeps')
        for folder,dirs,files in os.walk(libdeps,followlinks=False):
            for name in dirs:alias_free(Path(folder)/name)
            need(not files,'unsupported local libdeps')
    ignored=git(repo,'ls-files','--others','--ignored','--exclude-standard','-z','--',*roots)
    need(set(x for x in ignored.split('\0') if x)<={E+p for p in PRIVATE},'extra ignored build input')
    need(git(repo,'rev-parse','HEAD')==head and not git(repo,'status','--porcelain','--untracked-files=all'),'source changed during collection')
    return dict(head=head,tree=git(repo,'rev-parse',head+'^{tree}'),source={p:v[2] for p,v in scope.items()},frozen=frozen,roles={k:list(v) for k,v in ROLE_PATHS.items()},common=str(common(repo)),repo=str(repo))


def array(data,name,n):
    m=re.search(rb'\b'+name.encode()+rb'\s*\[\s*(?:'+str(n).encode()+rb')?\s*\]\s*=\s*\{([^{}]*)\}',data)
    need(m is not None,'private array schema');t=m.group(1).strip().rstrip(b',').split(b',')
    need(len(t)==n and all(re.fullmatch(rb'\s*(?:0[xX][0-9a-fA-F]{1,2}|[0-9]{1,3})\s*',x) for x in t),'private array shape')
    v=[int(x.strip(),16 if x.strip().lower().startswith(b'0x') else 10) for x in t];need(all(0<=x<=255 for x in v),'private array range');return bytes(v)


def collect_private(repo,prior,original,core,allow_unstaged=False):
    repo,prior,original=map(lambda p:Path(p).resolve(),(repo,prior,original));need(len({repo,prior,original})==3 and common(repo)==common(prior)==common(original),'historical worktree identity')
    need(git(prior,'rev-parse','HEAD')==BASE,'prior built HEAD');old=prior/E;root=repo/E;local=old/'evidence/local/I1_R2';receipt=read_json(local/'receipt.json');manifest=read_json(local/'manifest.json');ledger=read_json(common(repo)/'task004_private/I1_R2_ONE_USE.json')
    need(sha(local/'manifest.json')==MANIFEST_SHA and manifest['head']==receipt['head']==ledger['head']==BASE and manifest['status']=='DUAL_BUILD_EXIT_ZERO_ARTIFACT_REVIEW_REQUIRED' and manifest['hardware_actions']==0,'prior artifact manifest')
    need(receipt['status']=='CONSUMED_BUILD_EXIT_ZERO' and receipt['next_role'] is None and receipt['tx_collection_pass'] is True and receipt['owner_approval']==ledger['owner_approval']=='I1_R2_BUILD_GO '+BASE and ledger['scope']=='I1_R2 offline build only','prior receipt/ledger')
    need(receipt['admission_sha256']==sha(old/'evidence/r2/admission.json'),'prior admission')
    for role in ROLES:need((local/(role+'.consumed')).read_text().strip()==BASE,'prior role marker')
    need(set(receipt['private_hashes'])==set(PRIVATE),'prior private inventory')
    present=[(root/p).exists() or (root/p).is_symlink() for p in PRIVATE];staged=all(present)
    need(staged or (allow_unstaged and not any(present)),'candidate private staging incomplete')
    for p,h in receipt['private_hashes'].items():
        for base in ((old,root) if staged else (old,)):
            f=base/p;need(f.is_file() and not f.is_symlink() and sha(f)==h,'private identity')
        command(['git','-C',repo,'check-ignore','-q',E+p])
    need((old/PRIVATE[0]).read_bytes()==(original/G/'include/local_config.h').read_bytes(),'historical TASK002 pair')
    data=(old/PRIVATE[0]).read_bytes();keydata=(old/PRIVATE[1]).read_bytes();tx,rx,pmk,lmk=[array(data,k,n) for k,n in (('tx_mac',6),('rx_mac',6),('pmk',16),('lmk',16))];key=array(keydata,'fc_app_key',32)
    need(tx!=rx and all(any(v) for v in (tx,rx,pmk,lmk,key)) and all(key[i:i+16] not in (pmk,lmk) for i in (0,16)),'private pair/key validity')
    boot=Path(core).resolve()/'packages/framework-arduinoespressif32/tools/partitions/boot_app0.bin'
    for name,(size,h) in PRIOR_APPS.items():
        item=manifest['roles'][name];need(item['build_exit']==0,'prior build exit');d=old/'.pio/build'/('fcl_'+name);files=item['artifacts'];need(set(files)=={'firmware.bin','bootloader.bin','partitions.bin','firmware.elf','firmware.map','boot_app0.bin'},'prior artifact inventory')
        for n,x in files.items():
            p=boot if n=='boot_app0.bin' else d/n;need(p.is_file() and p.stat().st_size==x['bytes'] and sha(p)==x['sha256'],'prior artifact identity')
        need(files['firmware.bin']=={'bytes':size,'sha256':h},'prior accepted app identity')
    # These hashes stay inside the local context/receipt, never in console output.
    return dict(candidate_private_staged=staged,private=receipt['private_hashes'],prior_receipt_sha256=sha(local/'receipt.json'),prior_manifest_sha256=sha(local/'manifest.json'),prior_ledger_sha256=sha(common(repo)/'task004_private/I1_R2_ONE_USE.json'),prior_sdk=receipt['sdk_symbol_preflight'])


def collect_gates(repo,head,gatefile):
    m=read_json(gatefile);need(set(m)=={'schema','head','gates'} and m['schema']=='OBS3_GATE_EVIDENCE_V1' and m['head']==head and set(m['gates'])==set(GATES),'gate evidence inventory')
    for g,x in m['gates'].items():
        need(set(x)=={'status','command','exit','log','sha256'} and x['status']=='PASS' and type(x['exit']) is int and x['exit']==0 and type(x['command']) is str and bool(x['command']),'gate evidence status '+g)
        need(type(x['log']) is str,'gate log path');rel=PurePosixPath(x['log']);need(not rel.is_absolute() and '..' not in rel.parts and rel.as_posix()==x['log'] and x['log'].startswith(E+'evidence/local/OBS3_QUAL/'),'gate log path')
        p=alias_free(Path(repo)/x['log']);need(p.is_file() and hexid(x['sha256'],64) and sha(p)==x['sha256'],'gate log identity '+g)
        command(['git','-C',repo,'check-ignore','-q',x['log']])
    return m


class LocalContext:
    def __init__(self,repo,head,prior,original,core,gatefile=None):
        self.repo=alias_free(repo);self.head=head;self.prior=alias_free(prior);self.original=alias_free(original);self.core=alias_free(core);self.gatefile=alias_free(gatefile) if gatefile is not None else None
        self.root=common(self.repo)/'task004_private'
    def inputs(self,allow_unstaged=False):
        reject_overrides(self.core);source=collect_source(self.repo,self.head);sdk=collect_sdk(self.core);private=collect_private(self.repo,self.prior,self.original,self.core,allow_unstaged=allow_unstaged)
        for role in ROLES:
            prior_sdk=private['prior_sdk'][role[4:]]
            need(prior_sdk['defined_external_c_symbol'] is True and all(sdk[role]['files'][k]['sha256']==prior_sdk[k+'_sha256'] for k in ('header','archive')),'prior SDK mismatch')
        return dict(source=source,sdk=sdk,private=private)
    def offline(self):
        # Retain the actual accepted MEM1 resolver proof, not a fabricated new probe.
        root=self.root/'OBS3_MEM1_ADMISSION';need(root.is_dir(),'installed-only prerequisite missing')
        return collect_offline(root,TX_HEAD,self.core,read_json,command)
    def observe(self):
        need(self.gatefile is not None,'release gate evidence required');offline=self.offline();gates=collect_gates(self.repo,self.head,self.gatefile)
        need(self.head not in (OLD_HEAD,TX_HEAD) and self.gatefile==self.root/ADMISSION_DIR/'OBS3_GATE_EVIDENCE.json','RX1 exact successor gate/source required')
        x=self.inputs();pred=collect_predecessor(self.root,read_json=read_json,sha=sha,digest=digest,git=git,common=common,alias_free=alias_free,need=need,hexid=hexid)
        need(pred['prior_receipt_sha256']==x['private']['prior_receipt_sha256'],'MEM1 predecessor prior receipt mismatch')
        need(not (self.repo/E/'.pio/build/fcl_tx').exists(),'RX1 TX build namespace forbidden')
        tx=rx1.collect_tx(self,x,gates,offline,pred,sys.modules[__name__])
        host=collect_rx1_host(self.root/ADMISSION_DIR,self.head,x['source']['tree'])
        return dict(**x,gates=gates,offline=offline,predecessor=pred,tx_lineage=tx,rx1_host=host)
    def review(self):
        # Read-only preflight is deliberately not an admission snapshot.
        # Missing candidate private files are reported, never copied.
        x=self.inputs(allow_unstaged=True);gates='NOT_SUPPLIED_RELEASE_HELD'
        if self.gatefile is not None:collect_gates(self.repo,self.head,self.gatefile);gates='LOCALLY_VERIFIED_RELEASE_HELD'
        return dict(schema='OBS3_READ_ONLY_REVIEW_V1',status='COLLECTOR_PASS_RELEASE_HELD',head=x['source']['head'],tree=x['source']['tree'],frozen=len(x['source']['frozen']),sdk_roles=list(ROLES),prior_artifacts='VERIFIED_12_OF_12',prior_private_identity='VERIFIED',candidate_private_staged=x['private']['candidate_private_staged'],gates=gates,target_builds=0,hardware_operations=0,receipt_issued=False)
    def settings(self):return dict(repo=str(self.repo),head=self.head,prior=str(self.prior),original=str(self.original),core=str(self.core),gatefile=str(self.gatefile))


def collect_rx1_host(folder,head,tree):
    folder=alias_free(folder);p=alias_free(folder/'RX1_HOST_EVIDENCE.json');m=read_json(p)
    need(set(m)=={'schema','head','tree','command','exit','tests','log_sha256'} and m['schema']=='OBS3_MEM1_RX1_HOST_V1' and m['head']==head and m['tree']==tree and m['command']=='python -I -B -X utf8 test_obs3_rx1.py' and m['exit']==0 and type(m['tests']) is int and m['tests']==28,'RX1 focused host evidence')
    log=alias_free(folder/'RX1_HOST_FOCUSED.log');need(sha(log)==m['log_sha256'],'RX1 host log identity')
    b=log.read_bytes();need(b'RX1_FOCUSED_EXIT=0' in b and ('RX1_TESTS='+str(m['tests'])).encode() in b,'RX1 host log status')
    return m

def approval_schema(snapshot):
    s=snapshot['source'];return dict(schema='OBS3_EXTERNAL_RELEASE_V1',scope=SCOPE,head=s['head'],tree=s['tree'],admission_sha256=digest(snapshot),sa_disposition='D01_D11_B1_B2_B3_ACCEPTED',owner_go=OWNER_PREFIX+s['head']+' '+digest(snapshot))


def validate(snapshot,receipt,approval):
    # Owner release is an independent local trust anchor, not created by this
    # launcher; no receipt can self-authorize. Local filesystem administration
    # is the trust boundary (not a cryptographic signature protocol).
    pred=snapshot['predecessor'];need(snapshot['source']['head'] not in (OLD_HEAD,TX_HEAD) and pred['head']==OLD_HEAD and pred['tree']==OLD_TREE and pred['admission_sha256']==OLD_ADMISSION and pred['status']=='CONSUMED_STOP','RX1 predecessor binding')
    tx=snapshot['tx_lineage'];need(tx['head']==TX_HEAD and tx['tree']==TX_TREE and tx['admission_sha256']==TX_ADMISSION and tx['terminal_sha256']==rx1.TX_TERMINAL and tx['artifacts']==rx1.artifact_pins() and tx['memory']==rx1.MEMORY and tx['collection']['ok'] is True,'RX1 retained TX binding')
    need(type(approval) is dict and set(approval)==set(approval_schema(snapshot))|{'sa_review_url'} and all(approval[k]==v for k,v in approval_schema(snapshot).items()),'external exact Owner/SA release')
    need(re.fullmatch(r'https://github\.com/nguyenbui5701/BioButterfly_ESP/pull/4#issuecomment-[0-9]+',approval['sa_review_url']) is not None,'SA review identity')
    s=snapshot['source'];expected=dict(schema='OBS3_ONE_USE_V1',status='NEW',scope=SCOPE,head=s['head'],tree=s['tree'],admission_sha256=digest(snapshot),release_sha256=digest(approval),roles=[RX_ROLE],prior_receipt_sha256=snapshot['private']['prior_receipt_sha256'])
    need(receipt==expected,'receipt mismatch')


def trusted_root(ctx):
    root=Path(ctx.root);need(root.is_dir() and not root.is_symlink(),'canonical ledger root');return root


def prehook(ctx,role,lease):
    rx1.require_rx(role)
    root=trusted_root(ctx);p=root/NAMESPACE
    need(p.is_dir() and not p.is_symlink() and not (p/'STOP.json').exists() and not (p/'PASS.json').exists(),'no active OBS3 lease')
    receipt=read_json(p/'receipt.json');need(receipt==read_json(root/RECEIPT),'RX1 canonical receipt');approval=read_json(root/RELEASE);snapshot=ctx.observe();validate(snapshot,receipt,approval)
    need(read_json(p/'context.json')==ctx.settings(),'lease context mismatch')
    issued=read_json(p/(role+'.lease'));need(issued==dict(role=role,head=receipt['head'],lease=lease) and hexid(lease,64),'wrong role/lease')
    rx1.reject_legacy_lease(snapshot,lease)
    need(not any(x.name.startswith('fcl_tx.') for x in p.iterdir()),'RX1 TX dispatch forbidden')
    exclusive(p/(role+'.consumed'),issued);return receipt['head']


def launch(ctx,receipt,driver):
    root=trusted_root(ctx);need(receipt==read_json(root/RECEIPT),'RX1 canonical receipt');approval=read_json(root/RELEASE);snapshot=ctx.observe();validate(snapshot,receipt,approval)
    p=root/NAMESPACE;p.mkdir(exist_ok=False)
    try:
        exclusive(p/'receipt.json',receipt);exclusive(p/'context.json',ctx.settings())
        for role in (RX_ROLE,):
            need(ctx.observe()==snapshot and read_json(root/RELEASE)==approval,'identity changed before role')
            exclusive(p/(role+'.integrity_before_build'),dict(admission_sha256=digest(snapshot)))
            lease=secrets.token_hex(32);rx1.reject_legacy_lease(snapshot,lease);exclusive(p/(role+'.lease'),dict(role=role,head=receipt['head'],lease=lease))
            rc=driver.build(role,lease,p);exclusive(p/(role+'.exit'),dict(exit=rc));need(type(rc) is int and rc==0 and (p/(role+'.consumed')).is_file(),'build or prehook failure')
            need(ctx.observe()==snapshot,'identity changed after role build')
            exclusive(p/(role+'.integrity_after_build'),dict(admission_sha256=digest(snapshot)))
            result=driver.collect(role,p);need(type(result) is dict and result.get('ok') is True,'artifact collection failure')
            need(ctx.observe()==snapshot,'identity changed during role collection')
            exclusive(p/(role+'.integrity_after_collection'),dict(admission_sha256=digest(snapshot)));exclusive(p/(role+'.collection'),result)
        need(ctx.observe()==snapshot,'identity changed after build');exclusive(p/'PASS.json',dict(status='RX1_BUILD_EXIT_ZERO_ARTIFACT_REVIEW_REQUIRED'));return True
    except BaseException:
        if not (p/'STOP.json').exists():exclusive(p/'STOP.json',dict(status='CONSUMED_STOP'))
        raise


class OfflineDriver:
    def __init__(self,ctx,process=subprocess.run):self.ctx=ctx;self.process=process;self._policy=None
    def environment(self,lease=None):
        reject_overrides(self.ctx.core)
        if self._policy is None:self._policy=self.ctx.offline()
        env=clean_env(self._policy['tools']['path'])
        env.update(PLATFORMIO_CORE_DIR=str(self.ctx.core),PYTHONDONTWRITEBYTECODE='1',PLATFORMIO_SETTING_ENABLE_TELEMETRY='no',PLATFORMIO_SETTING_CHECK_PLATFORMIO_INTERVAL='0')
        if lease is not None:env['OBS3_LEASE']=lease
        return env
    def run(self,log,args,lease=None,timeout=60):
        env=self.environment(lease);args=[str(a) for a in args]
        if args[1:5]==['-I','-B','-m','platformio']:
            cache=Path(log).parent/'guard_pycache';cache.mkdir(exist_ok=True);need(not any(cache.iterdir()),'guard cache not empty');env['OBS3_GUARD_CACHE']=str(cache)
            args=[sys.executable,'-I','-B','-X','pycache_prefix='+str(cache),str(Path(__file__).with_name('obs3_offline.py')),'cli',str(self.ctx.core),*args[5:]]
        args=rx1.utf8_argv(args,sys.executable,lease,timeout)
        with Path(log).open('xb') as out:
            rc=self.process(args,cwd=self.ctx.repo/E,env=env,stdout=out,stderr=subprocess.STDOUT,timeout=timeout,check=False).returncode
        if 'OBS3_GUARD_CACHE' in env and rc==0:
            raw=Path(log).read_bytes();need(b'OBS3_INSTALLED_ONLY_GUARD_ACTIVE=cli' in raw and b'OBS3_ACQUISITION_DENIED=' not in raw,'installed-only guard evidence failure')
            if lease is not None and rc==0:need(b'OBS3_INSTALLED_ONLY_GUARD_ACTIVE=scons' in raw,'SCons guard evidence missing')
        return rc
    def build(self,role,lease,ledger):
        rx1.require_rx(role);need(hexid(lease,64),'offline build role/lease')
        return self.run(ledger/(role+'.build.log'),[sys.executable,'-I','-B','-m','platformio','run','-v','-e',role],lease,1800)
    def collect(self,role,ledger):
        rx1.require_rx(role);chip,tool,prefix=CHIPS[role];packages=self.ctx.core/'packages';framework=packages/'framework-arduinoespressif32';esptool=packages/'tool-esptoolpy/esptool.py';part=framework/'tools/gen_esp32part.py';exe='.exe' if os.name=='nt' else '';nm=packages/tool/'bin'/(prefix+'-nm'+exe);size=packages/tool/'bin'/(prefix+'-size'+exe)
        root=self.ctx.repo/E/'.pio/build'/role;files={n:root/n for n in ('firmware.bin','bootloader.bin','partitions.bin','firmware.elf','firmware.map')};files['boot_app0.bin']=framework/'tools/partitions/boot_app0.bin'
        need(all(p.is_file() and p.stat().st_size>0 for p in files.values()) and all(p.is_file() for p in (esptool,part,nm,size)),'missing build artifacts/tools')
        calls={'packages':[sys.executable,'-I','-B','-m','platformio','pkg','list','-e',role],'app_image':[sys.executable,'-E','-s','-B',esptool,'--chip',chip,'image_info',files['firmware.bin']],'boot_image':[sys.executable,'-E','-s','-B',esptool,'--chip',chip,'image_info',files['bootloader.bin']],'partition':[sys.executable,'-E','-s','-B',part,files['partitions.bin']],'nm':[nm,'-g','--defined-only',files['firmware.elf']],'nm_demangled':[nm,'-C','--defined-only',files['firmware.elf']],'size':[size,'-A',files['firmware.elf']]}
        logs={}
        for name,args in calls.items():
            path=ledger/(role+'.'+name+'.log');rc=self.run(path,args);need(rc==0 and path.stat().st_size>0,'artifact collection command '+name);logs[name]={'exit':rc,'sha256':sha(path)}
        raw=(ledger/(role+'.nm.log')).read_text(encoding='utf-8',errors='replace');need(re.search(r'^\s*[0-9a-fA-F]+\s+T\s+mbedtls_ct_memcmp\s*$',raw,re.M) is not None,'linked C symbol missing')
        memlog=ledger/(role+'.mem1_nm_size.log')
        need(self.run(memlog,[nm,'-S','-C','--defined-only',files['firmware.elf']])==0,'RX1 linked memory symbol inspection')
        memory=rx1.memory_qualification(files['firmware.map'],files['firmware.elf'],memlog,sys.modules[__name__])
        return dict(ok=True,artifacts={n:dict(bytes=p.stat().st_size,sha256=sha(p)) for n,p in files.items()},logs=logs,memory=memory,artifact_review='I2_F01_F02_HELD')


def hook(role):
    rx1.require_rx(role)
    repo=Path(__file__).resolve().parents[4];root=common(repo)/'task004_private';p=root/NAMESPACE
    need(p.is_dir() and not p.is_symlink(),'OBS3_BUILD_HELD: no active ledger')
    settings=read_json(p/'context.json');need(Path(settings['repo']).resolve()==repo,'wrong worktree lease')
    return prehook(LocalContext(**settings),role,os.environ.get('OBS3_LEASE',''))


def role_artifact_identities(repo,head):
    """Read-only I2/I3 identity admission; never grants deployment authority."""
    rx1.normalize_process()
    repo=alias_free(Path(repo));root=common(repo)/'task004_private';ld=alias_free(root/NAMESPACE)
    need(ld.is_dir() and not (ld/'STOP.json').exists() and read_json(ld/'PASS.json')=={'status':'RX1_BUILD_EXIT_ZERO_ARTIFACT_REVIEW_REQUIRED'},'RX1 completed ledger required')
    need(not any(p.name.startswith('fcl_tx.') for p in ld.iterdir()),'RX1 unexpected TX record')
    ctx=LocalContext(**read_json(ld/'context.json'));need(ctx.repo==repo and ctx.head==head and ctx.root==root,'RX1 artifact context')
    snapshot=ctx.observe();receipt=read_json(ld/'receipt.json');approval=read_json(root/RELEASE);validate(snapshot,receipt,approval);need(receipt==read_json(root/RECEIPT),'RX1 canonical receipt')
    need(read_json(ld/'fcl_rx.exit')=={'exit':0},'RX1 RX exit')
    for name in ('before_build','after_build','after_collection'):need(read_json(ld/('fcl_rx.integrity_'+name))=={'admission_sha256':digest(snapshot)},'RX1 RX integrity')
    lease=read_json(ld/'fcl_rx.lease');need(set(lease)=={'role','head','lease'} and lease['role']==RX_ROLE and lease['head']==head and hexid(lease['lease'],64) and read_json(ld/'fcl_rx.consumed')==lease,'RX1 RX lease')
    rx1.reject_legacy_lease(snapshot,lease['lease'])
    c=read_json(ld/'fcl_rx.collection');need(c['ok'] is True and c['artifact_review']=='I2_F01_F02_HELD' and set(c['logs'])==set(rx1.LOGS),'RX1 RX collection')
    rx1.verify_artifacts(repo,ctx.core,RX_ROLE,c['artifacts'],sys.modules[__name__])
    for n,v in c['logs'].items():need(v['exit']==0 and sha(alias_free(ld/('fcl_rx.'+n+'.log')))==v['sha256'],'RX1 RX collection log mutation')
    folder=repo/E/'.pio/build'/RX_ROLE
    need(c['memory']==rx1.memory_qualification(folder/'firmware.map',folder/'firmware.elf',ld/'fcl_rx.mem1_nm_size.log',sys.modules[__name__]),'RX1 memory identity')
    return {'TX':{'build_sha':TX_HEAD,'binary_sha256':snapshot['tx_lineage']['artifacts']['firmware.bin']['sha256']},'RX':{'build_sha':head,'binary_sha256':c['artifacts']['firmware.bin']['sha256']}}


def main():
    rx1.normalize_process()
    p=argparse.ArgumentParser();p.add_argument('--head',required=True);p.add_argument('--prior',required=True);p.add_argument('--original',required=True);p.add_argument('--core',required=True);p.add_argument('--gates');p.add_argument('--receipt');a=p.parse_args()
    try:
        ctx=LocalContext(Path(__file__).resolve().parents[4],a.head,a.prior,a.original,a.core,a.gates)
        if a.receipt is None:
            print(json.dumps(ctx.review(),indent=2));return 2
        # A receipt is read from the canonical private root only; no release file
        # is generated here. No invocation is released under current source GO.
        need(a.gates is not None,'release gate evidence required');receipt=Path(a.receipt);need(not receipt.is_symlink() and receipt.resolve()==ctx.root/RECEIPT,'canonical receipt path')
        need(not (ctx.repo/E/'.pio').exists(),'candidate build namespace already exists')
        launch(ctx,read_json(receipt),OfflineDriver(ctx));return 0
    except (ValueError,KeyError,OSError,subprocess.SubprocessError,TypeError):
        print('OBS3_STOP_OR_HELD: local source/authorization/qualification failure (private details withheld)');return 1
if __name__=='__main__':raise SystemExit(main())
