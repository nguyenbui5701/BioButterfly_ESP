Import("env")
import sys
from pathlib import Path
sys.path.insert(0,str(Path(env.subst('$PROJECT_DIR'))/'test'))
from i1_r2_guard import admit_role
role=env.subst('$PIOENV')
if role not in ('fcl_tx','fcl_rx'): raise RuntimeError('I1 role not authorized')
head=admit_role(role)
env.Append(CPPDEFINES=[('FC_BUILD_SHA','\\"'+head+'\\"')])
