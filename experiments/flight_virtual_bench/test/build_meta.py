Import("env")
# Deliberate containment at I0 STOP. Never release this from a user flag,
# local key file or a build command; a reviewed source change is required.
raise RuntimeError("I0 STOP: I1 target build HELD pending focused SA disposition; no upload/COM/reset")
