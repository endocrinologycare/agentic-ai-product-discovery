# AI Product Discovery and Planning Assistant

Course-end project for *Foundations of AI and Agentic AI*. One notebook, [`product_design_studio.ipynb`](product_design_studio.ipynb), turns a single business requirement into a product discovery report, a reviewed product plan, specialist agent outputs and a framework comparison.

> **Status:** the committed notebook contains a live Azure OpenAI run with all four tasks validated. The product is Discovery Accelerator, and LangGraph is the recommended framework. The [project report](docs/project_report.md) has the full results.

## What it does

| Task | Framework | Output |
|---|---|---|
| 1 | LangChain | Discovery report with one product name, two personas and five prioritized features, plus a tool-calling agent |
| 2 | LangGraph | Product plan from an eight-node workflow that revises or finalizes the proposal, with at most two revisions |
| 3 | Google ADK and a Microsoft-style serial review | Three specialist agents, then a reviewer that hands over to a strategy agent |
| 4 | All of the above | Framework scores, ranking, recommendation, best-practice coverage and project summary |

Each task ends with a validation table, and Tasks 2 and 3 will not start until the task before them has passed. The design is described in the [project report](docs/project_report.md).

## Setup

You need an Azure OpenAI deployment. The project was tested with Python 3.13.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # Windows: copy .env.example .env
```

Fill in `.env`:

| Setting | Value |
|---|---|
| `AZURE_OPENAI_ENDPOINT` | Either the resource endpoint, such as `https://my-resource.openai.azure.com`, or the full address from a course lab or API gateway, ending in `/deployments/<name>` |
| `AZURE_OPENAI_API_KEY` | A key for that resource |
| `AZURE_OPENAI_API_VERSION` | The API version supplied with the deployment, such as `2024-12-01-preview` |
| `AZURE_OPENAI_DEPLOYMENT` | The deployment name, which can differ from the model name |
| `AZURE_OPENAI_REASONING_EFFORT` | Optional; see below |

`.env` is ignored by Git. Do not commit it or show it in a screenshot.

**Choosing a model:** the notebook uses the Chat Completions API with tool calling. Microsoft documents that some newer reasoning models accept tools there only when the reasoning effort is `none`, and that a few accept tools only through the Responses API, which this notebook does not use. If tool calls are rejected, set `AZURE_OPENAI_REASONING_EFFORT=none` or use another deployment. See [Microsoft's reasoning model guide](https://learn.microsoft.com/en-my/Azure/foundry/openai/how-to/reasoning).

## Run

Open the folder in Visual Studio Code, open the notebook, select the `.venv` kernel and choose **Run All**. To run it from a terminal and keep the outputs:

```bash
jupyter nbconvert --to notebook --execute --inplace product_design_studio.ipynb
```

A run makes about 20 model calls and took roughly 15 minutes on `gpt-5-mini`. A course lab address may only work from inside the lab. Results are saved to `outputs/live/results.json`.

## Test without Azure

```bash
pip install -r requirements-dev.txt
pytest tests
```

The tests run the whole notebook against a local stand-in for the Azure API. They cover revision and approval, the revision limit, retry after an invalid report, tool errors, over-long answers and a failed agent. They say nothing about the quality of real model output. Stubbed runs are labelled in the notebook and saved to `outputs/stub/`, which Git ignores.

## Files

| Path | Contents |
|---|---|
| `product_design_studio.ipynb` | The project notebook |
| `outputs/live/results.json` | Saved results of the live run |
| `docs/project_report.md` | Project report |
| `docs/screenshots/` | Screenshots for submission |
| `tests/` | Stub server and tests |
