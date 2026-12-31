"""Run the whole notebook against the local stub, once per scenario.

These tests check logic only: schemas, tool execution, routing, retries and status reporting.
"""

import json
import os
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import nbformat
import pytest
from nbclient import NotebookClient

sys.path.insert(0, str(Path(__file__).parent))
from stub_azure_server import StubState, start  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = ROOT / "product_design_studio.ipynb"

GATEWAY_PATH = "/lab-gateway/deployments/stub-deployment"
SCENARIOS = {
    "revise_once": {},
    "never_approved": {"reviews": ("revise",)},
    "approved_after_invalid_report": {"reviews": ("approve",), "bad_first_report": True},
    "gateway": {"reviews": ("approve",)},
    "long_answers": {"reviews": ("approve",), "long_marker": "You are "},
    "agent_failure": {"reviews": ("approve",), "fail_marker": "You are a solution designer"},
}


def run(name, workdir):
    shutil.copy(ROOT / ".gitignore", workdir)
    state = StubState(**SCENARIOS[name])
    server = start(state)
    notebook = nbformat.read(NOTEBOOK, as_version=4)
    notebook.cells = [c for c in notebook.cells if not c.source.startswith("%pip")]
    endpoint = f"http://127.0.0.1:{server.server_port}"
    if name == "gateway":
        endpoint += GATEWAY_PATH + "/"
    env = {
        **os.environ,
        "AZURE_OPENAI_ENDPOINT": endpoint,
        "AZURE_OPENAI_API_KEY": "stub-key-value",
        "AZURE_OPENAI_API_VERSION": "2024-10-21",
        "AZURE_OPENAI_DEPLOYMENT": "stub-deployment",
        "NO_PROXY": "127.0.0.1,localhost",
        "no_proxy": "127.0.0.1,localhost",
    }
    try:
        client = NotebookClient(notebook, timeout=300, resources={"metadata": {"path": str(workdir)}})
        client.execute(env=env)
    finally:
        server.shutdown()
    results = json.loads((workdir / "outputs/stub/results.json").read_text())
    return {"results": results, "requests": state.requests, "notebook": nbformat.writes(notebook)}


@pytest.fixture(scope="session")
def runs(tmp_path_factory):
    folders = {name: tmp_path_factory.mktemp(name) for name in SCENARIOS}
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = {name: pool.submit(run, name, folder) for name, folder in folders.items()}
        return {name: future.result() for name, future in futures.items()}


def complete(results):
    return {task: all(checks.values()) for task, checks in results["task_status"].items()}


@pytest.mark.parametrize("name", ["revise_once", "never_approved", "approved_after_invalid_report", "gateway"])
def test_all_tasks_complete(runs, name):
    assert complete(runs[name]["results"]) == {f"Task {i}": True for i in range(1, 5)}


def test_one_revision_then_approval(runs):
    plan = runs["revise_once"]["results"]["final_plan"]
    assert plan["revision_count"] == 1
    assert plan["outcome"] == "Approved by review"


def test_revision_limit_stops_the_loop(runs):
    results = runs["never_approved"]["results"]
    assert results["final_plan"]["revision_count"] == 2
    assert results["final_plan"]["open_feedback"]
    assert results["workflow_path"].count("review_proposal") == 3


def test_invalid_report_is_retried(runs):
    requests = runs["approved_after_invalid_report"]["requests"]
    reports = [r for r in requests if isinstance(r["body"].get("tool_choice"), dict)
               and r["body"]["tool_choice"]["function"]["name"] == "ProductDiscoveryReport"]
    assert len(reports) == 2
    results = runs["approved_after_invalid_report"]["results"]
    assert len(results["discovery_report"]["user_personas"]) == 2
    assert results["final_plan"]["revision_count"] == 0


def test_tools_run_and_bad_arguments_are_reported(runs):
    calls = runs["revise_once"]["results"]["tool_calls"]
    assert [c["succeeded"] for c in calls] == [True, True, False]
    assert json.loads(calls[1]["result"])[0]["name"] == "B"


def test_long_answers_are_shortened_until_within_limit(runs):
    results = runs["long_answers"]["results"]
    assert all(a["shortened"] and a["within_limit"] for a in results["agents"])
    assert complete(results)["Task 3"]
    assert not any(a["shortened"] for a in runs["revise_once"]["results"]["agents"])


def test_agent_failure_is_reported(runs):
    results = runs["agent_failure"]["results"]
    status = {a["agent"]: a["status"] for a in results["agents"]}
    assert status["solution_design_agent"] == "failed"
    assert not complete(results)["Task 3"]
    adk = next(r for r in results["framework_ranking"] if r["Framework"] == "Google ADK")
    assert adk["Output produced"] is False


@pytest.mark.parametrize("name, base", [
    ("revise_once", "/openai/deployments/stub-deployment"),
    ("gateway", GATEWAY_PATH),
])
def test_every_request_is_addressed_correctly(runs, name, base):
    for request in runs[name]["requests"]:
        assert request["path"] == f"{base}/chat/completions?api-version=2024-10-21"
        assert request["api_key"] == "stub-key-value"
        # Reasoning models reject both of these
        assert not {"temperature", "max_tokens"} & set(request["body"])


def test_outputs_are_labelled_and_hide_the_key(runs):
    for outcome in runs.values():
        assert outcome["results"]["run"].startswith("STUBBED TEST RUN")
        assert "stub-key-value" not in outcome["notebook"]


def test_committed_notebook_has_no_stub_output():
    assert "STUB " not in json.dumps([c.get("outputs") for c in nbformat.read(NOTEBOOK, 4).cells])
