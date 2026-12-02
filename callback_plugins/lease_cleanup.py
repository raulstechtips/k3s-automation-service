"""Delete the local SSH certificate files when the ansible-playbook process ends.

The playbooks write the leased SSH key and certificate into one fixed folder
(~/.k3s-automation/lease, the same path as k3s_lease_dir). A failed play stops
the playbook before its last play, so the playbooks cannot be sure to clean up
themselves. This callback removes the folder at the end of every run: after
success, after a failure, and after Ctrl-C (atexit).
"""

from __future__ import annotations

import atexit
import os
import shutil

from ansible.plugins.callback import CallbackBase

DOCUMENTATION = """
name: lease_cleanup
type: aggregate
short_description: Delete the leased SSH key and certificate at the end of the run
description:
  - Removes ~/.k3s-automation/lease when the playbook ends, also after a failure or Ctrl-C.
requirements:
  - Enable it in ansible.cfg with callbacks_enabled.
"""

LEASE_DIR = os.path.join(os.path.expanduser("~"), ".k3s-automation", "lease")


def _remove_lease_dir() -> None:
    shutil.rmtree(LEASE_DIR, ignore_errors=True)


class CallbackModule(CallbackBase):
    CALLBACK_VERSION = 2.0
    CALLBACK_TYPE = "aggregate"
    CALLBACK_NAME = "lease_cleanup"
    CALLBACK_NEEDS_ENABLED = True

    def __init__(self) -> None:
        super().__init__()
        atexit.register(_remove_lease_dir)

    def v2_playbook_on_stats(self, stats) -> None:
        _remove_lease_dir()
        if os.path.exists(LEASE_DIR):
            self._display.warning(f"Could not delete {LEASE_DIR}. Delete it by hand.")
        else:
            self._display.display(f"Deleted the local SSH certificate files ({LEASE_DIR}).")
