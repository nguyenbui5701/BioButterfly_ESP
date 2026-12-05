Import("env")
import sys
import os
from pathlib import Path
sys.path.insert(0,str(Path(env.subst('$PROJECT_DIR'))/'test'/'obs_cr'))
from obs3_production import hook
role=env.subst('$PIOENV')
if role not in ('fcl_tx','fcl_rx'): raise RuntimeError('OBS3 role not authorized')
if os.environ.get('FCF_V1_BUILD_HEAD'):
    sys.path.insert(0,str(Path(env.subst('$PROJECT_DIR'))/'test'/'fcf_v1'))
    from build_guard import hook as fcf_hook
    head=fcf_hook(env.subst('$PROJECT_DIR'),role)
else:
    head=hook(role)
env.Append(CPPDEFINES=[('FC_BUILD_SHA','\\"'+head+'\\"')])
