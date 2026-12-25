import importlib.util
from pathlib import Path
from types import SimpleNamespace


spec = importlib.util.spec_from_file_location(
    "build_privacy", Path(__file__).resolve().parents[1] / "packaging" / "build_privacy.py"
)
privacy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(privacy)


def test_sanitized_sysconfig_keeps_runtime_settings():
    source = "build_time_vars = " + repr({
        "prefix": "/home/example/python",
        "CONFIG_ARGS": "--prefix=/Users/builder/python --enable-shared",
        "SIZEOF_VOID_P": 8,
        "SOABI": "cpython-314-x86_64-linux-gnu",
    })
    namespace = {}
    exec(privacy.sanitize_sysconfig(source, "/home/example"), namespace)
    settings = namespace["build_time_vars"]
    assert settings["prefix"] == "/opt/build/python"
    assert settings["CONFIG_ARGS"] == "--prefix=/opt/build/python --enable-shared"
    assert settings["SIZEOF_VOID_P"] == 8
    assert settings["SOABI"] == "cpython-314-x86_64-linux-gnu"


def test_analysis_replaces_source_and_invalidates_cached_original(tmp_path):
    source = tmp_path / "original.py"
    source.write_text("build_time_vars = {'prefix': '/home/example/python'}")
    analysis = SimpleNamespace(pure=[("_sysconfigdata_example", str(source), "PYMODULE")])
    cache = {"_sysconfigdata_example": compile(source.read_text(), str(source), "exec")}
    privacy.sanitize_analysis(analysis, str(tmp_path), {id(analysis.pure): cache})
    assert "_sysconfigdata_example" not in cache
    name, filename, kind = analysis.pure[0]
    assert "/home/example" not in Path(filename).read_text()
    assert source.read_text() == "build_time_vars = {'prefix': '/home/example/python'}"
