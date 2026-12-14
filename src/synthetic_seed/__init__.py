"""synthetic-seed: Schema-driven local test data & adversarial edge-case generator.

SPDX-License-Identifier: MIT
Provenance: AKG-OSS-2026
"""

from __future__ import annotations

from synthetic_seed.generator import SeedGenerator, adversarial_vectors

__version__ = "0.1.0"
__provenance__ = "AKG-OSS-2026"
__all__ = ["__version__", "__provenance__", "SeedGenerator", "adversarial_vectors"]
