# workflow.py — the guided teardown. One list of steps, so that every session
# documents a device the same way and the next engineer can follow it.
#
# (key, needs_photo, share_photos_by_default)
STEPS = [
    ("safety", False, False),
    ("nameplate", True, False),   # serial numbers: private unless ticked
    ("outside", True, True),
    ("screws", True, True),
    ("open", True, True),
    ("boards", True, True),
    ("parts", False, False),
    ("diagnose", False, False),
    ("reassemble", True, True),
    ("test", False, False),
]
KEYS = [s[0] for s in STEPS]
PURPOSES = ("repair", "maintenance", "documentation", "harvest")


def steps_for(purpose: str) -> list:
    # Someone only documenting or harvesting has no fault to find or test.
    skip = {"documentation": {"diagnose", "test"}, "harvest": {"diagnose", "reassemble", "test"}}
    return [s for s in STEPS if s[0] not in skip.get(purpose, set())]
