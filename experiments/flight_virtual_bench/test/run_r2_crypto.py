"""Host-only ABI fixture. Native Debian libmbedcrypto, not ESP SDK or target build."""
from pathlib import Path
import tempfile, subprocess, hashlib, hmac, json
ROOT=Path(__file__).resolve().parents[1]
def run(args,expected=0):
    print('COMMAND '+json.dumps([str(x) for x in args]),flush=True)
    p=subprocess.run([str(x) for x in args],capture_output=True,text=True,cwd=ROOT)
    print(p.stdout,end='');print(p.stderr,end='');print('EXIT='+str(p.returncode),flush=True)
    if p.returncode!=expected: raise RuntimeError('unexpected exit')
    return p.stdout,p.stderr
with tempfile.TemporaryDirectory(prefix='r2_abi_') as tmp:
    t=Path(tmp); (t/'mbedtls').mkdir()
    # Declaration-only ABI shim: identical compare signature and lack of C++ guard
    # from pinned SDK header; native library enum differs from SDK, intentionally.
    (t/'mbedtls/constant_time.h').write_text('#include <stddef.h>\nint mbedtls_ct_memcmp(const void*,const void*,size_t);\n')
    (t/'mbedtls/md.h').write_text('#include <stddef.h>\nextern "C" {\nstruct mbedtls_md_info_t;\nconst mbedtls_md_info_t* mbedtls_md_info_from_type(int);\nint mbedtls_md_hmac(const mbedtls_md_info_t*,const unsigned char*,size_t,const unsigned char*,size_t,unsigned char*);\n}\n#define MBEDTLS_MD_SHA256 9\n')
    lib='/lib/x86_64-linux-gnu/libmbedcrypto.so.16'
    run(['g++','--version']);run(['sha256sum',lib]);run(['openssl','version'])
    source=ROOT/'src/fc_crypto.cpp';s=source.read_text(); wrapped='extern "C" {\n#include <mbedtls/constant_time.h>\n}'
    assert s.count(wrapped)==1
    old=t/'old.cpp';old.write_text(s.replace(wrapped,'#include <mbedtls/constant_time.h>'))
    assert hashlib.sha1(b'blob '+str(old.stat().st_size).encode()+b'\0'+old.read_bytes()).hexdigest()=='523d51464cc55fa435d180c1b89fa985bd72221f'
    flags=['g++','-std=c++11','-Wall','-Wextra','-Werror','-pedantic','-O2','-Iinclude','-I../gamepad_input/include','-I'+tmp]
    for label,src in [('old',old),('corrected',source)]:
        obj=t/(label+'.o');run(flags+['-DARDUINO','-c',src,'-o',obj]);out,_=run(['nm','-u',obj]);
        assert ('_Z17mbedtls_ct_memcmp' in out) if label=='old' else (' U mbedtls_ct_memcmp\n' in out and '_Z17mbedtls_ct_memcmp' not in out)
        exe=t/label
        if label=='old':
            _,err=run(flags+['test/test_r2_crypto.cpp',obj,lib,'-o',exe],1);assert 'mbedtls_ct_memcmp' in err;continue
        run(flags+['test/test_r2_crypto.cpp',obj,lib,'-o',exe]);target,_=run([exe])
    exe=t/'host';run(flags+['-DFCL_HOST',source,'test/test_r2_crypto.cpp','-lcrypto','-o',exe]);host,_=run([exe])
    key=bytes(range(1,33));a=bytes([2,1,2,3,4,5]);b=bytes([2,6,7,8,9,10]);prefix=bytes((i*3+1)&255 for i in range(80));
    oracle=[hmac.new(k,b'FC_LINK_V1'+x+y+prefix,hashlib.sha256).hexdigest()[:32] for k,x,y in [(key,a,b),(key,b,a),(bytes([key[0]^1])+key[1:],a,b)]]
    assert target.splitlines()==host.splitlines()==oracle+['checks=260']
    print('PASS: expected old link failure, corrected unmangled link, 260 checks per backend, 3 independent Python HMAC tags per backend')
