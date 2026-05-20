from shared_layer.package_info import PACKAGE_NAME, PUBLIC_MODULES, package_summary


def test_package_summary_exposes_install_smoke_metadata():
    summary = package_summary()

    assert summary["package"] == PACKAGE_NAME
    assert summary["version"]
    assert "shared_layer.logging" in PUBLIC_MODULES
    assert "shared_layer.repositories" in PUBLIC_MODULES
    assert "shared_layer.utils" in PUBLIC_MODULES
