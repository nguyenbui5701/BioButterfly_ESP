Import("env")
import sys
from pathlib import Path
sys.path.insert(0,str(Path(env.subst('$PROJECT_DIR'))/'test'/'obs_cr'))
from obs3_production import hook
role=env.subst('$PIOENV')
if role not in ('fcl_tx','fcl_rx'): raise RuntimeError('OBS3 role not authorized')
head=hook(role)
env.Append(CPPDEFINES=[('FC_BUILD_SHA','\\"'+head+'\\"')])
