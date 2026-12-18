"""PEPATCH/1: canonical, bounded, deterministic recipes. No disc or native imports."""
from dataclasses import asdict
from hashlib import sha256
import json

from .data import VERSION
from .plan import generate
from .settings import Invalid, canonical, envelope, parse_envelope, require

FORMAT = "pepatch/1"
WRITER = "ff7-us-raw2352-single/1"
MAX_CONFIG = 65536
MAX_PATCH = MAX_CONFIG + 1024
MIME = "application/vnd.planetsechoes.patch+json"


def _encode(value):
    return canonical(value).encode("utf-8")


def _unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "Duplicate field")
    return result


def decode(data, limit=MAX_CONFIG):
    require(type(data) is bytes and 0 < len(data) <= limit, "Invalid document size")
    try:
        obj = json.loads(data.decode("utf-8"), object_pairs_hook=_unique)
        require(type(obj) is dict and len(_encode(obj)) <= limit, "Invalid document")
        return obj
    except (ValueError, RecursionError) as exc:
        raise Invalid("Invalid JSON document") from exc


def _compile(config):
    require(type(config) is dict and set(config) == {"format","version","seed","settings"},
            "Expected a PE2 seed export")
    seed, settings = parse_envelope(config)
    config = envelope(seed, settings)
    require(len(_encode(config)) <= MAX_CONFIG, "Seed export too large")
    plan = generate(seed, settings)  # Includes independent verification of the spheres.
    # Bind all decisions, including the order of maps the disc writer iterates.
    decisions = asdict(plan)
    for name, value in vars(plan).items():
        if isinstance(value, dict) and name != "o":
            decisions[name] = list(decisions[name].items())
    commitment = sha256(_encode([FORMAT, WRITER, config, decisions])).hexdigest()
    recipe = dict(format=FORMAT, version=VERSION, writer=WRITER, seal=plan.seal,
                  race=plan.o["race"], plan_sha256=commitment)
    # A public race receipt must not expose the seed, plando, or mystery settings.
    if not recipe["race"]:
        recipe["configuration"] = config
    data = _encode(recipe)
    require(len(data) <= MAX_PATCH, "Patch too large")
    return data, plan, settings


def compile_patch(config):
    """The input is a PE2 envelope. The result is directly downloadable."""
    return _compile(config)[0]


def replay(data, *, race_config=None):
    """Reproduce the server's plan offline. Never execute instructions from JSON."""
    doc = decode(data, MAX_PATCH)
    require(doc.get("format") == FORMAT and doc.get("writer") == WRITER
            and doc.get("version") == VERSION, "Incompatible patch")
    if doc.get("race") is True:
        require(race_config is not None, "Race patch needs the private local configuration")
        config = race_config
    else:
        require(race_config is None, "Unexpected race configuration")
        config = doc.get("configuration")
    expected, plan, settings = _compile(config)
    require(expected == data, "Patch or plan mismatch")
    return plan, settings
