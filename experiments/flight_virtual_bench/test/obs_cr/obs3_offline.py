"""Local, externally attested offline tool environment; no installer or build."""
import hashlib
import os
import shutil
import stat
import sys
from pathlib import Path
from obs3_admission import need, hexid

ENV_KEYS={'PATH','SYSTEMROOT','WINDIR','COMSPEC','TEMP','TMP','USERPROFILE','HOME','LOCALAPPDATA','APPDATA','PATHEXT','LANG','LC_ALL','SYSTEMDRIVE','PROCESSOR_ARCHITECTURE','NUMBER_OF_PROCESSORS'}
OVERRIDES={'PYTHONPATH','PYTHONHOME','CC','CXX','CPP','AR','AS','LD','CFLAGS','CPPFLAGS','CXXFLAGS','LDFLAGS','CPATH','C_INCLUDE_PATH','CPLUS_INCLUDE_PATH','LIBRARY_PATH','GCC_EXEC_PREFIX','COMPILER_PATH','LD_PRELOAD','LD_LIBRARY_PATH','DYLD_INSERT_LIBRARIES','DYLD_LIBRARY_PATH','SCONSFLAGS'}


def clean_env(path=None):
    env={k:v for k,v in os.environ.items() if k.upper() in ENV_KEYS}
    if path is not None:env['PATH']=os.pathsep.join(path)
    return env


def reject_overrides(core=None):
    allowed={'PLATFORMIO_SETTING_ENABLE_TELEMETRY':'no','PLATFORMIO_SETTING_CHECK_PLATFORMIO_INTERVAL':'0','GIT_OPTIONAL_LOCKS':'0'}
    for k,v in os.environ.items():
        u=k.upper()
        if u=='PLATFORMIO_CORE_DIR':
            need(core is not None and Path(v).resolve()==Path(core).resolve(),'unsupported PlatformIO core override');continue
        if u in allowed:need(v==allowed[u],'unsupported tool override '+u);continue
        need(u not in OVERRIDES and not u.startswith(('PLATFORMIO_','PIO_','SCONS_','GIT_')),'unsupported tool override '+u)


def alias_free(p):
    p=Path(p).absolute();need(p==p.resolve(),'path alias')
    for q in (p,*p.parents):
        if not q.exists() and not q.is_symlink():continue
        st=q.lstat();need(not q.is_symlink() and not (getattr(st,'st_file_attributes',0)&getattr(stat,'FILE_ATTRIBUTE_REPARSE_POINT',0x400)),'path alias')
    if p.is_file():need(p.stat().st_nlink==1,'hardlink path alias')
    return p


def file_pin(p):
    p=alias_free(p);need(p.is_file(),'pinned tool missing');h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(65536),b''):h.update(b)
    return dict(path=str(p),sha256=h.hexdigest())


def observe_tools(core,run):
    # Python isolated mode excludes caller PYTHONPATH, user site and project CWD.
    py=Path(sys.executable).resolve();g=shutil.which('git');need(g is not None,'git executable missing');g=Path(g).resolve()
    out=run([py,'-I','-B','-c','import importlib.util,importlib.metadata,json; s=importlib.util.find_spec("platformio"); print(json.dumps([s.origin,importlib.metadata.version("platformio")]))'])
    import json
    module,version=json.loads(out);need(isinstance(version,str) and bool(version),'PlatformIO distribution identity')
    pin=file_pin(module);need(Path(module).name=='__init__.py' and Path(module).parent.name=='platformio','PlatformIO module identity')
    # Hash the installed PlatformIO package, not only its version string.
    root=Path(module).parent;h=hashlib.sha256();n=0
    for f in sorted(root.rglob('*')):
        if '__pycache__' in f.parts or f.suffix=='.pyc':continue
        alias_free(f)
        if f.is_file():
            v=file_pin(f);h.update(f.relative_to(root).as_posix().encode()+b'\0'+bytes.fromhex(v['sha256']));n+=1
    need(n>0,'PlatformIO package empty')
    dirs=[py.parent,g.parent]
    if os.name=='nt':
        win=os.environ.get('SystemRoot') or os.environ.get('SYSTEMROOT');need(win is not None,'Windows system root');dirs.extend((Path(win)/'System32',Path(win)))
    else:dirs.extend((Path('/usr/bin'),Path('/bin').resolve()))
    dirs.extend(Path(core)/'packages'/x/'bin' for x in ('toolchain-xtensa-esp32','toolchain-riscv32-esp'))
    path=list(dict.fromkeys(str(alias_free(x.resolve())) for x in dirs));need(all(Path(x).is_dir() for x in path),'pinned tool PATH directory')
    return dict(python=file_pin(py),git=file_pin(g),platformio=dict(**pin,version=version,package_files=n,package_sha256=h.hexdigest()),path=path)


def collect_offline(root,head,core,read_json,run):
    """Owner's OS isolation and SDK ACL are external trust prerequisites.
    The exact policy record and observed tool pins are bound into admission.
    This module never claims to establish an OS firewall or ACL itself.
    """
    root=alias_free(root);core=alias_free(core);p=root/'OBS3_OFFLINE_ENV.json';need(p.is_file(),'offline prerequisite missing');alias_free(p);m=read_json(p)
    need(set(m)=={'schema','head','core','network_boundary','sdk_policy','policy_evidence_sha256','tools'} and m['schema']=='OBS3_OFFLINE_ENV_V1' and m['head']==head and m['core']==str(core),'offline contract identity')
    need(m['network_boundary']=='OWNER_ENFORCED_OS_EGRESS_DENY_ALL_PROCESS_TREE' and m['sdk_policy']=='OWNER_ENFORCED_SDK_READ_ONLY_NO_INSTALL_UPDATE','offline policy required')
    log=root/'OBS3_OFFLINE_POLICY.log';need(hexid(m['policy_evidence_sha256'],64) and file_pin(log)['sha256']==m['policy_evidence_sha256'],'offline policy evidence identity')
    need(m['tools']==observe_tools(core,run),'offline tool environment changed')
    return m
