#!/usr/bin/env python3
"""I1 containment after the focused host acceptance STOP. No secret or hardware access."""
import sys
print('I1 BLOCKED: I0 supplemental test STOP. No key provisioning, build, or hardware action performed.', file=sys.stderr)
raise SystemExit(2)
