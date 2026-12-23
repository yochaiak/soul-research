"""Apply the frozen COMPRESS-015 nomination to four-field axis layouts."""

import importlib.util
from pathlib import Path


_PRIOR_PATH = Path(__file__).resolve().parents[1] / "soul-compress-015" / "nomination.py"
_prior_spec = importlib.util.spec_from_file_location("compress016_frozen_nomination", _PRIOR_PATH)
_prior = importlib.util.module_from_spec(_prior_spec)
_prior_spec.loader.exec_module(_prior)

ENGINE_BINARY = _prior.ENGINE_BINARY
ENGINE_REVISION = _prior.ENGINE_REVISION
ENGINE_SHA256 = _prior.ENGINE_SHA256
ENGINE_BYTES = _prior.ENGINE_BYTES
MAX_LAYOUTS = _prior.MAX_LAYOUTS
MAX_PREFIX = _prior.MAX_PREFIX
verify_engine_binary = _prior.verify_engine_binary


def rank(transformed, *, engine_bin=ENGINE_BINARY):
    """Rank the same opaque candidate bytes with the released and direct fits.

    A sorted ordinal lets the existing nomination perform the same tie-break
    without passing the layout fields to either fitter.
    """
    if not 1 <= len(transformed) <= MAX_LAYOUTS:
        raise ValueError("invalid axis layout candidate count")
    if not all(isinstance(layout, tuple) and len(layout) == 4
               and all(type(part) is int and 0 <= part <= 65_535 for part in layout)
               for layout in transformed):
        raise ValueError("invalid axis layout descriptor")
    original = {(0, index, 0): layout for index, layout in enumerate(sorted(transformed))}
    measured = _prior.rank({candidate: transformed[layout] for candidate, layout in original.items()},
                           engine_bin=engine_bin)
    for arm in ("engine", "direct", "order0"):
        result = measured[arm]
        result["ranked"] = [original[candidate] for candidate in result["ranked"]]
        for candidate in result["candidates"]:
            candidate["layout"] = original[candidate["layout"]]
    return measured
