"""Quality control: measured facts in, rule findings and a PASS/WARN/FAIL report out.

``facts`` describes what was measured inside Blender, ``rules`` judges it against a ``profiles``
profile, ``engine`` assembles the report, ``autofix`` plans the safe repairs. Nothing in this
package imports Blender, so every rule is unit-tested on synthetic data.
"""

from forge_studio.qc import rules as rules
from forge_studio.qc.engine import run_qc
from forge_studio.qc.facts import AssetFacts
from forge_studio.qc.profiles import PROFILES, QcProfile, Severity, get_profile
from forge_studio.qc.report import QcReport, Status, render_markdown
from forge_studio.qc.rules import RULES, QcOptions

__all__ = [
    "PROFILES",
    "RULES",
    "AssetFacts",
    "QcOptions",
    "QcProfile",
    "QcReport",
    "Severity",
    "Status",
    "get_profile",
    "render_markdown",
    "run_qc",
]
