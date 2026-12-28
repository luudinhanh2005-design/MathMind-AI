import sys, types, pathlib
root = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root))
pkg = types.ModuleType("scripts"); pkg.__path__ = [str(root / "scripts")]; sys.modules["scripts"] = pkg
import pytest
raise SystemExit(pytest.main(["tests", "-q", "-o", "addopts=", "-p", "no:cacheprovider", "-W", "ignore", "--tb=line"]))
