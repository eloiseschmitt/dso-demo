"""Contrat de déploiement de dso-demo, contrôlé hors cluster."""
import re
from decimal import Decimal
from pathlib import Path

import pytest
import yaml

DEPLOY = Path(__file__).resolve().parents[1] / "deploy"


def resource(filename, kind):
    obj = yaml.safe_load((DEPLOY / filename).read_text(encoding="utf-8"))
    assert obj["kind"] == kind, filename
    assert obj["metadata"]["name"] == "dso-demo", filename
    assert obj["metadata"]["namespace"] == "dev", filename
    return obj


@pytest.fixture(scope="module")
def pod():
    spec = resource("deployment.yaml", "Deployment")["spec"]["template"]["spec"]
    assert any(c["name"] == "dso-demo" for c in spec["containers"])
    return spec


def containers(pod):
    return [*pod["containers"], *pod.get("initContainers", [])]


def contexts(pod):
    for container in containers(pod):
        yield container["name"], container.get("securityContext") or {}


def test_k8s_001_non_root(pod):
    base = pod.get("securityContext") or {}
    for name, context in contexts(pod):
        effective = base | context
        assert effective.get("runAsNonRoot") is True, name
        uid = effective.get("runAsUser")
        assert type(uid) is int and uid > 0, name


def test_k8s_002_no_escalation(pod):
    for name, context in contexts(pod):
        assert context.get("allowPrivilegeEscalation") is False, name


def test_k8s_003_drop_capabilities(pod):
    for name, context in contexts(pod):
        caps = context.get("capabilities") or {}
        assert "ALL" in (caps.get("drop") or []), name
        assert not caps.get("add"), name


def test_k8s_004_read_only_root(pod):
    for name, context in contexts(pod):
        assert context.get("readOnlyRootFilesystem") is True, name


def test_k8s_005_not_privileged(pod):
    for name, context in contexts(pod):
        assert context.get("privileged") is False, name


def test_k8s_006_positive_limits(pod):
    # Formats retenus ici : CPU en coeurs ou millicores, RAM en Ki/Mi/Gi.
    for container in containers(pod):
        limits = (container.get("resources") or {}).get("limits") or {}
        for key, unit in (("cpu", "m?"), ("memory", "[KMG]i")):
            value = str(limits.get(key, ""))
            match = re.fullmatch(r"([0-9]+(?:[.][0-9]+)?)" + unit, value)
            assert match and Decimal(match[1]) > 0, (container["name"], key, value)


def test_k8s_007_dedicated_account(pod):
    account = resource("serviceaccount.yaml", "ServiceAccount")
    assert pod.get("serviceAccountName") == account["metadata"]["name"]


def test_k8s_008_no_token_automount(pod):
    account = resource("serviceaccount.yaml", "ServiceAccount")
    assert account.get("automountServiceAccountToken") is False
    assert pod.get("automountServiceAccountToken") is False


def test_k8s_009_runtime_default(pod):
    base = pod.get("securityContext") or {}
    for name, context in contexts(pod):
        profile = (base | context).get("seccompProfile") or {}
        assert profile.get("type") == "RuntimeDefault", name
