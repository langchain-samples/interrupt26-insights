# Insights — Interrupt 2026 Workshop

This repo accompanies the **Interrupt 2026** workshop on using the LangSmith Insights agent to surface customer-usage and product trends from agent traces. It contains a synthetic dataset of ACME "Ace" customer-support traces and the upload script used to seed them into your LangSmith workspace.

> **Note for live workshop attendees:** If you're attending the **live** Interrupt 2026 workshop in-person, **do not** follow the setup steps below. You'll be added to a separate workshop organization on the day, with the data in this repo pre-seeded for you. These instructions are intended only for those following the **pre-recorded** version of the workshop.

## Getting started

### 1. Clone the repo

```bash
git clone https://github.com/langchain-samples/interrupt26-insights.git
cd interrupt26-insights
```

### 2. Set up your environment file

Copy the example env file and fill in your LangSmith API key:

```bash
cp example.env .env
```

Grab an API key from [smith.langchain.com](https://smith.langchain.com) (Settings → API Keys), then open `.env` in your editor and paste it as the value for `LANGSMITH_API_KEY`:

```bash
nano .env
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
