"""Unlock the verification commands for one test at a time.

The CLI locks them in the default extract mode. Setting the variable when a
module is imported would leak into every other module of a discovery run, and
tests of the lock itself would pass or fail by import order.
"""

from __future__ import annotations

import os
import unittest
from unittest import mock

from exact_design_spec.mode import MODE_ENV


def unlock_verify_mode(case: unittest.TestCase) -> None:
    patcher = mock.patch.dict(os.environ, {MODE_ENV: "verify"})
    patcher.start()
    case.addCleanup(patcher.stop)
