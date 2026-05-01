# Insights — Interrupt 2026 Workshop

This repo accompanies the **Interrupt 2026** workshop on using the LangSmith Insights agent to surface customer-usage and product trends from agent traces. It contains a synthetic dataset of ACME "Ace" customer-support traces and the upload script used to seed them into your LangSmith workspace.

## Getting started

### 1. Clone the repo

```bash
git clone https://github.com/langchain-ai/interrupt26-insights.git
cd interrupt26-insights
```

### 2. Set up your environment file

Copy the example env file and fill in your LangSmith API key:

```bash
cp example.env .env
```

Grab an API key from [smith.langchain.com](https://smith.langchain.com) (Settings → API Keys), then open `.env` in your editor and paste it as the value for `LANGSMITH_API_KEY`:

```bash
open -e .env   # macOS — or: code .env / vim .env / nano .env
```

### 3. Install `uv`

If you don't already have `uv` installed:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

See the [uv install docs](https://docs.astral.sh/uv/getting-started/installation/) for other platforms.

### 4. Upload the traces

```bash
uv run upload_traces.py
```

This will create the `interrupt-insights-workshop` project in your LangSmith workspace and upload 100 synthetic ACME customer-support traces. You'll use these as the starting point for the workshop exercises.
