# DayAlign

DayAlign is a single-day planning assistant with a Persian-language chat interface. It proposes schedules from user requests and can call local tools to check for overlapping time blocks and verify task durations. It includes a command-line chat, a Streamlit web interface, and offline and live evaluations.

## Setup

Requires **Python 3.10 or newer**. Run all commands from the project root, the directory containing `chat.py`.

### Create a virtual environment

macOS or Linux:

```bash
cd DayAlign
python3 -m venv .venv
source .venv/bin/activate
```

Windows PowerShell:

```powershell
cd DayAlign
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### Install dependencies

For the CLI, evaluations, and tests:

```bash
python -m pip install -r requirements.txt
```

### Configure the model

Copy the example configuration to `.env`:

```bash
# macOS or Linux
cp .env.example .env
```

```powershell
# Windows PowerShell
Copy-Item .env.example .env
```

Edit `.env` and enter your provider credentials:

```dotenv
LLM_BASE_URL=https://api.openai.com/v1
LLM_API_KEY=
LLM_MODEL=gpt-4o-mini
LLM_TIMEOUT=30
```

Use an endpoint and model that support OpenAI-compatible Chat Completions and tool calling. `LLM_TIMEOUT` is in seconds. Do not commit `.env` or share your API key. Unit tests and offline replay do not require an API key.

## Run DayAlign

### Command-line chat

```bash
python chat.py
```

Enter `/exit` to quit. The conversation is kept in memory for the current session.

Example request: “I'm available from 09:00 to 17:00. Schedule 90 minutes for reviewing a paper (review) and 45 minutes for writing (writing). My meeting from 11:00 to 12:00 is fixed.”

### Streamlit web interface

```bash
python -m streamlit run ui/app.py
```

Open the URL printed in your terminal. Use the sidebar to switch between the chat and evaluation pages. On the evaluation page, select a suite and set the number of trials per case. You can also enter a case ID to run just that case.

## Run evaluations

### Offline duration replay

```bash
python -m evals.run evals/eval_duration_policy.jsonl --evaluator evals.duration_evaluator:make_replay
```

Replay scores the `recorded_plan` in each JSONL case without calling the model. Some recorded schedules are intentionally invalid, so `FAIL` is the expected evaluation result for those cases.

### Live duration evaluation

```bash
python -m evals.run evals/eval_duration_policy.jsonl --evaluator evals.duration_evaluator:make_live --trials 5
```

The live evaluator runs the model and scores the final JSON plan. The command above runs each case five times. If you have the separate `eval_duration_live.jsonl` file, place it in `evals/` and run:

```bash
python -m evals.run evals/eval_duration_live.jsonl --evaluator evals.duration_evaluator:make_live --trials 5
```

### Live duration baseline

The baseline case file is not bundled in the current project directory. Place your copy of `eval_duration_baseline.jsonl` in `evals/` before running the following command or selecting the baseline preset in Streamlit:

```bash
python -m evals.run evals/eval_duration_baseline.jsonl --evaluator evals.duration_evaluator:make_live --trials 5
```

**This command does not disable `check_durations`.** It only changes the case file. To measure the tool's effect, run the same cases with the same model settings, changing only whether the tool is available. Compare the final schedules and inspect the tool-call traces. A tool call alone does not show that the final plan improved.

### Live conflict-tool evaluation

```bash
python -m evals.run evals/eval_validation_tool.jsonl --evaluator evals.validation_evaluator:make_live --trials 5
```

This suite checks whether the model calls the conflict-checking tool when expected and avoids tool calls in control cases where none are needed.

### Run one case or show the CLI help

```bash
python -m evals.run evals/eval_duration_policy.jsonl --evaluator evals.duration_evaluator:make_replay --case explicit_duration_change
python -m evals.run --help
```

`--case` must match a JSONL case's `id` exactly. Without `--trials`, the runner executes each case once.

### Interpret the results

- **`PASS`**: The evaluator recorded no issues for this trial. It does not certify every aspect of the schedule.
- **`FAIL`**: The evaluator completed and recorded one or more issues. In duration evaluations, `duration_mismatch` flags an incorrect duration, `no_final_plan` means no final plan was delivered, and `invalid_response_format` means the response could not be processed in the expected format. The last two do not establish that any duration was wrong.
- **`ERROR`**: An exception interrupted the trial. The runner currently reports the exception type. Setup failures, such as a missing case file, are reported separately.

The runner exits with `0` when all trials pass, `1` when there is a failure but no error, and `2` when a trial raises an error or setup fails. Remove sensitive information before sharing conversation transcripts or traces.

## Project layout

- `chat.py`: Command-line chat entry point.
- `agent/config.py` and `agent/llm.py`: Model configuration and API integration.
- `agent/conversation.py` and `agent/tools.py`: Conversation state and tool execution. `Conversation.last_turn` holds the most recent turn's trace.
- `prompts/`: Model instructions.
- `src/scheduling.py`: Deterministic overlap checking used by `check_conflicts`.
- `src/durations.py`: Duration validation used by `check_durations`, including totals for tasks split across multiple blocks.
- `evals/`: JSONL cases, evaluator implementations, and the shared runner.
- `ui/`: Multi-page Streamlit interface.

## Scope and limitations

DayAlign plans one day at a time. It does not support multi-day planning, external calendar integration, calendar conversion, or retrieval-augmented generation (RAG). The model interprets requests and proposes schedules. The local tools validate only their specific rules; they do not guarantee that the schedule satisfies every user preference.
