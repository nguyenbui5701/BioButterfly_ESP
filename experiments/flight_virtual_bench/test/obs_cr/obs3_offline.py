"""OBS3 installed-only dependency policy; no OS-wide network or ACL requirement."""
import hashlib
import os
import shutil
import stat
import sys
from pathlib import Path
if __name__=='__main__':sys.path.insert(0,str(Path(__file__).resolve().parent))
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


def alias_free(p, *, allow_installed_hardlinks=False):
    p=Path(p).absolute();need(p==p.resolve(),'path alias')
    for q in (p,*p.parents):
        if not q.exists() and not q.is_symlink():continue
        st=q.lstat();need(not q.is_symlink() and not (getattr(st,'st_file_attributes',0)&getattr(stat,'FILE_ATTRIBUTE_REPARSE_POINT',0x400)),'path alias')
    if p.is_file() and not allow_installed_hardlinks:need(p.stat().st_nlink==1,'hardlink path alias')
    return p


# Installed binaries can be valid hardlinks (e.g. Git for Windows). They
# remain byte-pinned at every integrity boundary. Source, evidence and policy
# files retain the default strict single-link requirement; no symlink/reparse
# exception is granted anywhere.
def file_pin(p, *, allow_installed_hardlinks=False):
    p=alias_free(p,allow_installed_hardlinks=allow_installed_hardlinks);need(p.is_file(),'pinned tool missing');h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(65536),b''):h.update(b)
    return dict(path=str(p),sha256=h.hexdigest())


def observe_tools(core,run):
    # Python isolated mode excludes caller PYTHONPATH, user site and project CWD.
    py=Path(sys.executable).resolve();g=shutil.which('git');need(g is not None,'git executable missing');g=Path(g).resolve()
    out=run([py,'-I','-B','-c','import importlib.util,importlib.metadata,json; s=importlib.util.find_spec("platformio"); print(json.dumps([s.origin,importlib.metadata.version("platformio")]))'])
    import json
    module,version=json.loads(out);need(isinstance(version,str) and bool(version),'PlatformIO distribution identity')
    pin=file_pin(module,allow_installed_hardlinks=True);need(Path(module).name=='__init__.py' and Path(module).parent.name=='platformio','PlatformIO module identity')
    # Hash the installed PlatformIO package, not only its version string.
    root=Path(module).parent;h=hashlib.sha256();n=0
    for f in sorted(root.rglob('*')):
        if '__pycache__' in f.parts or (f.suffix=='.pyc' and f.with_suffix('.py').is_file()):continue
        alias_free(f,allow_installed_hardlinks=True)
        if f.is_file():
            v=file_pin(f,allow_installed_hardlinks=True);h.update(f.relative_to(root).as_posix().encode()+b'\0'+bytes.fromhex(v['sha256']));n+=1
    need(n>0,'PlatformIO package empty')
    dirs=[py.parent,g.parent]
    if os.name=='nt':
        win=os.environ.get('SystemRoot') or os.environ.get('SYSTEMROOT');need(win is not None,'Windows system root');dirs.extend((Path(win)/'System32',Path(win)))
    else:dirs.extend((Path('/usr/bin'),Path('/bin').resolve()))
    dirs.extend(Path(core)/'packages'/x/'bin' for x in ('toolchain-xtensa-esp32','toolchain-riscv32-esp'))
    path=list(dict.fromkeys(str(alias_free(x.resolve())) for x in dirs));need(all(Path(x).is_dir() for x in path),'pinned tool PATH directory')
    return dict(python=file_pin(py,allow_installed_hardlinks=True),git=file_pin(g,allow_installed_hardlinks=True),platformio=dict(**pin,version=version,package_files=n,package_sha256=h.hexdigest()),path=path)


# Reviewed PlatformIO Core sources, tags v6.1.18/v6.1.19. The
# installed-only adapter is deliberately not enabled for unknown resolver code.
POLICY='INSTALLED_ONLY_PIO_RESOLVER_V2'
CORE_PINS={
    'package/manager/_download.py':('bf844980eeb1e2a597ee32ad1699250c93446bb5',),
    'package/manager/_update.py':('353e9e45c085a8636bf6234d49143d662c2b6a48',),
    'package/manager/_registry.py':('4c339be8a70b84b32155045bf6aca6c0fb605b05','e990fb59fa1dcbcfb313ddc16f3e7bea8cced7c3'),
    'package/manager/_symlink.py':('33ff03f1bca566b67cab68090a475e31bef73be2',),
    'platform/factory.py':('42c3432bde2bd83ef95d859e1a91bf16cb6fd6f0',),
    'builder/tools/pioplatform.py':('f99a6ec5a827e7a282e92aeaf14f76465e9f4d3a',),
    'package/manager/_install.py':('12c116d1c863b9fc1a672f5e4cecd65b84b74094',),
    'package/manager/base.py':('a4ad07bafb4229c2e34e258461050c3dc48e00cf','9c2125ebd56713f1a8a9a4a8f12c18f28c0211cb'),
    'package/manager/platform.py':('4baafdc2c06f2a7b386c505651f3c05da9ccc3f9',),
    'package/manager/core.py':('f4e0f50ea456845b86195e4a8383e72ea976e713',),
    'platform/_run.py':('81d697f50d975a5a8de54242bbea653c1b500737',),
    'run/processor.py':('7746179467514b667ad778a107c52f277ef25ca0',),
    'maintenance.py':('45b4e5c95c98f690151b1399075f8b66d9e4e432',),
    'package/commands/install.py':('675c229c52bc17255f2e992ced54e8328555d89d','7d290e30830e043c5c12b4c8beb22ee6bfdd6ca6'),
}
REQUIRED=('framework-arduinoespressif32','tool-esptoolpy','toolchain-xtensa-esp32','toolchain-riscv32-esp','tool-scons')


def compatible_core(tools):
    from obs3_preflight import blob
    p=tools['platformio'];need(p['version'] in ('6.1.18','6.1.19'),'unsupported installed PlatformIO resolver version (no update allowed)')
    root=Path(p['path']).parent
    for name,ids in CORE_PINS.items():
        f=alias_free(root/name,allow_installed_hardlinks=True);need(f.is_file() and blob(f.read_bytes().replace(b'\r\n',b'\n')) in ids,'unsupported installed PlatformIO resolver source '+name)


def installed_roots(core):
    import json
    core=alias_free(core);platform=alias_free(core/'platforms/espressif32')
    need((platform/'platform.json').is_file(),'installed platform missing')
    names=set(REQUIRED)|set(json.loads((platform/'platform.json').read_bytes()).get('packages',{}))
    roots=[platform]
    for name in sorted(names):
        need(name and Path(name).name==name and name not in ('.','..'),'installed package name')
        p=core/'packages'/name
        if name in REQUIRED:need((p/'package.json').is_file(),'required installed dependency missing '+name)
        if p.exists():roots.append(alias_free(p))
    # Optional version-detached packages are not silently selected; the resolver
    # below only accepts admitted paths. Global library/board overrides are not
    # part of this fixed project build.
    for n in ('esp32dev','seeed_xiao_esp32c3'):
        need(not (core/'boards'/(n+'.json')).exists(),'global board override')
    lib=core/'lib';need(not lib.exists() or not any(lib.iterdir()),'global library input not admitted')
    return roots


def installed_fingerprints(core):
    out={}
    for root in installed_roots(core):
        h=hashlib.sha256();n=0;total=0
        def failed(_):raise ValueError('installed dependency inventory inaccessible')
        for folder,dirs,files in os.walk(root,followlinks=False,onerror=failed):
            dirs.sort();files.sort()
            for name in dirs:alias_free(Path(folder)/name)
            if '__pycache__' in dirs:dirs.remove('__pycache__')
            for name in files:
                f=Path(folder)/name;st=f.lstat()
                need(stat.S_ISREG(st.st_mode) and not getattr(st,'st_file_attributes',0)&0x400,'installed dependency alias/type')
                # Python cache bytecode is not a source input; the guarded
                # Python processes use a separate pycache prefix and -B.
                if f.suffix=='.pyc' and f.with_suffix('.py').is_file():continue
                h.update(f.relative_to(root).as_posix().encode()+b'\0')
                with f.open('rb') as fp:
                    v=hashlib.sha256()
                    for b in iter(lambda:fp.read(1024*1024),b''):v.update(b)
                h.update(v.digest());n+=1;total+=st.st_size
        need(n>0,'installed dependency empty');out[root.relative_to(core).as_posix()]={'files':n,'bytes':total,'sha256':h.hexdigest()}
    return out


def collect_offline(root,head,core,read_json,run):
    root=alias_free(root);core=alias_free(core);p=root/'OBS3_OFFLINE_ENV.json';need(p.is_file(),'installed-only prerequisite missing');alias_free(p);m=read_json(p)
    need(set(m)=={'schema','head','core','policy','policy_evidence_sha256','tools','installed'} and m['schema']=='OBS3_OFFLINE_ENV_V2' and m['head']==head and m['core']==str(core),'installed-only contract identity')
    need(m['policy']==POLICY,'installed-only policy required')
    log=root/'OBS3_OFFLINE_POLICY.log';need(hexid(m['policy_evidence_sha256'],64) and file_pin(log)['sha256']==m['policy_evidence_sha256'],'offline policy evidence identity')
    evidence=read_json(log);need(evidence.get('schema')=='OBS3_INSTALLED_ONLY_EVIDENCE_V2' and evidence.get('head')==head and evidence.get('policy')==POLICY and evidence.get('probe_exit')==0 and evidence.get('probe_roles')==['fcl_tx','fcl_rx'] and hexid(evidence.get('probe_sha256'),64),'installed-only probe evidence')
    tools=observe_tools(core,run);need(m['tools']==tools,'offline tool environment changed');compatible_core(tools)
    need(m['installed']==installed_fingerprints(core),'installed dependency integrity mismatch')
    return m


def install_only_guard(manager,platform_manager,roots,deny):
    """Actual PIO get_package performs version/owner resolution; never acquire."""
    allowed={Path(p).resolve() for p in roots};lookup=manager.get_package
    def get(self,*args,**kwargs):
        pkg=lookup(self,*args,**kwargs)
        if pkg is not None and Path(pkg.path).resolve() not in allowed:deny('unadmitted resolver path')
        return pkg
    seen=set()
    def resolve(self,spec,skip_dependencies=False,force=False,compatibility=None):
        if force:deny('forced install')
        pkg=self.get_package(spec)
        if pkg is None:deny('missing or incompatible installed dependency')
        key=Path(pkg.path).resolve()
        if not skip_dependencies and key not in seen:
            seen.add(key);self.install_dependencies(pkg,print_header=False)
        return pkg
    def blocked(*a,**kw):deny('package acquisition/update/remove')
    manager.get_package=get;manager.install=resolve;manager._install=resolve
    for name in ('install_from_uri','install_from_registry','install_symlink','_install_tmp_pkg','download','update','_update','uninstall'):
        need(callable(getattr(manager,name,None)),'unsupported resolver method '+name);setattr(manager,name,blocked)
    platform_manager.update=blocked;platform_manager.uninstall=blocked


def guarded_main(mode,core,args):
    # No installed files patched. The parent PIO and its SCons Python child
    # both receive the same process-local guards. Native compiler tools are
    # trusted pinned inputs, not an OS network sandbox.
    import runpy
    import importlib.util
    import importlib.metadata
    core=alias_free(core);os.environ['PLATFORMIO_CORE_DIR']=str(core)
    compatible_core({'platformio':{'version':importlib.metadata.version('platformio'),'path':importlib.util.find_spec('platformio').origin}})
    violations=[]
    def deny(reason):
        violations.append(reason);print('OBS3_ACQUISITION_DENIED='+reason,flush=True);raise RuntimeError('OBS3 installed-only: '+reason)
    def audit(event,_):
        if event in ('socket.connect','socket.getaddrinfo','socket.gethostbyname','socket.sendto'):deny('Python network acquisition')
    sys.addaudithook(audit)
    from platformio import proc, maintenance
    from platformio.package.manager.base import BasePackageManager
    from platformio.package.manager.platform import PlatformPackageManager
    install_only_guard(BasePackageManager,PlatformPackageManager,installed_roots(core),deny)
    # Suppress PIO's automatic maintenance upgrade/check paths, not the build.
    maintenance.after_upgrade=lambda ctx:None
    maintenance.check_platformio_upgrade=lambda:None
    maintenance.check_prune_system=lambda:None
    script=Path(__file__).resolve();scons=core/'packages/tool-scons/scons.py'
    # Isolate Python bytecode reads from mutable installed caches.
    cache=Path(os.environ['OBS3_GUARD_CACHE']);need(cache.is_dir() and not any(cache.iterdir()),'guard cache not empty')
    sys.pycache_prefix=str(cache);sys.dont_write_bytecode=True
    original=proc.exec_command
    def exec_guard(argv,*a,**kw):
        if isinstance(argv,(list,tuple)) and len(argv)>1 and Path(str(argv[1])).resolve()==scons:
            argv=[sys.executable,'-I','-B','-X','pycache_prefix='+str(cache),str(script),'scons',str(core),*argv[2:]]
        return original(argv,*a,**kw)
    proc.exec_command=exec_guard
    print('OBS3_INSTALLED_ONLY_GUARD_ACTIVE='+mode,flush=True)
    if mode=='scons':
        need(scons.is_file(),'installed SCons missing');sys.argv=[str(scons),*args];sys.path.insert(0,str(scons.parent))
        try:runpy.run_path(str(scons),run_name='__main__');rc=0
        except SystemExit as e:rc=e.code or 0
    elif mode=='probe':
        from platformio.platform.factory import PlatformFactory
        from platformio.package.manager.core import get_core_package_dir
        need(len(args)==1,'probe arguments');os.chdir(args[0])
        for role in ('fcl_tx','fcl_rx'):
            p=PlatformFactory.from_env(role,autoinstall=False);need(Path(p.get_dir()).resolve()==core/'platforms/espressif32','installed platform resolution')
            for n,options in p.packages.items():
                if not options.get('optional'):
                    need(p.get_package(n) is not None,'required installed role dependency missing '+n);p.pm.install(p.get_package_spec(n))
            print('OBS3_INSTALLED_RESOLUTION_PASS='+role,flush=True)
        need(Path(get_core_package_dir('tool-scons',auto_install=False) or '.').resolve()==scons.parent,'installed SCons resolution');rc=0
    elif mode=='fcf-v1-build':
        from platformio.__main__ import main
        need(len(args)==4 and args[:3]==['run','-v','-e'] and args[3] in ('fcl_tx','fcl_rx'),'unsupported FCF build CLI')
        need(hexid(os.environ.get('FCF_V1_BUILD_HEAD'),40) and Path(os.environ.get('FCF_V1_BUILD_RECEIPT','')).is_file(),'FCF build lease missing')
        rc=main(['platformio',*args])
    else:
        from platformio.__main__ import main
        need((len(args)==4 and args[:3]==['run','-v','-e'] or len(args)==4 and args[:3]==['pkg','list','-e']) and args[3]=='fcl_rx','unsupported guarded CLI (RX1 only)')
        if args[0]=='run':need(hexid(os.environ.get('OBS3_LEASE'),64),'missing role lease')
        rc=main(['platformio',*args])
    return 1 if violations else rc


if __name__=='__main__':
    raise SystemExit(guarded_main(sys.argv[1],Path(sys.argv[2]),sys.argv[3:]))
