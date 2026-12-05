"""Read-only Git source collector for a HELD review; never launches a build.
The actual SDK/private identity and Owner receipt are separate, not fabricated.
"""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path
from obs3_admission import E, G, F, SOURCE_PATHS, HOST_PATHS, ROLE_PATHS, need, hexid

BASE='291211fc53dced0ddf6be13ce5130a0954c5f4d3'
FROZEN={G+'include/gp_protocol.h':'5790b6d8ac7d491854e6dde23ba9ff3189390db1',G+'src/gp_protocol.cpp':'722400d7c10c090066aa4107857bd64334ec20c8',F+'include/fc_safety.h':'a2631d2bf22db4d39238dbc90cd8b9290156fc42',F+'src/fc_safety.cpp':'bc6100fc5269e0bd35c71832e772ac9367c4d551',E+'include/fc_link.h':'def6794c76d8c20c5950b10a34b75198e22d6c8e',E+'src/fc_link.cpp':'f1b4a28c0ceca3d9e02b374f01d5f8ed84067a4b',E+'src/fc_crypto.cpp':'807deb14b6cdd40c75ee23003c6ac7e7f9fc74dd'}


def blob(raw):return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()


def collect(repo, head, baseline=BASE, frozen=FROZEN):
    repo=Path(repo).resolve()
    need(hexid(head,40) and hexid(baseline,40),'exact source identity')
    def git(*args):return subprocess.check_output(['git','-C',str(repo),*args],stderr=subprocess.PIPE,timeout=30)
    def identity():
        need(Path(git('rev-parse','--show-toplevel').decode().strip()).resolve()==repo,'repository root')
        need(git('rev-parse','HEAD').decode().strip()==head,'HEAD mismatch')
        need(not git('status','--porcelain','--untracked-files=all'),'dirty checkout')
    identity();git('merge-base','--is-ancestor',baseline,head)
    def read_pin(ref,path):
        sha=git('rev-parse',ref+':'+path).decode().strip();data=git('show',ref+':'+path)
        need(hexid(sha,40) and blob(data)==sha,'Git blob mismatch '+path);return sha
    def local_pin(path):
        p=repo/path;need(p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(repo),'invalid source path '+path)
        sha=read_pin(head,path);need(blob(p.read_bytes())==sha,'checkout blob mismatch '+path);return sha
    source={p:local_pin(p) for p in SOURCE_PATHS};host={p:local_pin(p) for p in HOST_PATHS}
    for p,h in frozen.items():need(source[p]==read_pin(baseline,p)==h,'frozen identity '+p)
    tree=git('rev-parse',head+'^{tree}').decode().strip();identity()
    return dict(schema='OBS3_SOURCE_REVIEW_V1',status='HELD',head=head,tree=tree,baseline=baseline,roles={k:list(v) for k,v in ROLE_PATHS.items()},source=source,host=host,frozen=frozen,private_identity='NOT_CHECKED',sdk_identity='NOT_CHECKED',owner_authorization='NONE',target_builds=0,hardware_operations=0)


def main():
    p=argparse.ArgumentParser();p.add_argument('--head',required=True);p.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[4]);args=p.parse_args()
    try:print(json.dumps(collect(args.repo,args.head),indent=2));return 2
    except (ValueError,OSError,subprocess.SubprocessError,KeyError) as e:print('STOP: source review preflight: '+str(e));return 1


if __name__=='__main__':raise SystemExit(main())
