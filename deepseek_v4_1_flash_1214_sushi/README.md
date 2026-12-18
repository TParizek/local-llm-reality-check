# DeepSeek V4.1 Flash 1214 on Sushi

[Open the Czech report](report.html) · [Original prompt](../prompt.md) · [Test scripts](../benchmarks/sushi)

On 17 December 2026, the model produced a correct report after **1 h 04 min 09 s** and finished after **1 h 14 min 50 s**. The first build passed the independent financial checks. The final version also passed them after the model revised the template. The saved HTML and scripts are the model's unedited output. The Dataset link points to the original CSVs for rebuilding.

## Results

| Measure | Observed |
|---|---|
| Spending and monthly average | 585,410.53 Kč and 53,219.14 Kč |
| Transaction counts | 480 unique rows, 416 expense entries including refunds, 22 income entries, 42 own transfers |
| Checks | All 11 months, 16 categories, 176 matrix cells, 4 people, 3 unknown payments and 2 refunds matched the CSVs |
| Excluded transfers | Card repayments 245,463.42 Kč and savings transfers 115,826.15 Kč matched both ways |
| Offline Chrome | Five tables, zero external requests or JS errors. Selecting a category dims other rows, selecting a month highlights its column, and reset clears both. Totals stay fixed. |
| OpenCode | 52 completed steps, 58 tool calls, 29,688 output and 60,133 reasoning tokens in step events |
| Sushi | 100,908 generated tokens across 57 streamed requests including auxiliary work, 22.5 tokens/s over the full session |
| Context | Largest prompt 50,093 tokens. One generation stopped at the context limit. OpenCode continued with a shorter history. |

This single run took 2.16 times as long as ThinkingCap Qwen3.8-27B (34:36) and 9.04 times as long as ThinkingCap Qwen4-35B-A3B (8:17). Qwen3.8 also passed the numeric checks. Qwen4 had incorrect month labels. See the [earlier scorecard](../DETAILS.md#the-reports).

The timer ran from OpenCode launch through its exit, excluding download, server startup, warm-up and independent validation. The first build was already slower than both Qwen runs. The sandbox blocked some shell temporary files and the model's own Chrome profile access. This added retries, so the timings include harness overhead. Independent Chrome checks ran outside that sandbox with offline mode enabled.

## Model size

The [1214 checkpoint](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1214) has 763B parameters in total. The [architecture](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash) activates about 8B per input token and 16B per generated token. Sushi retained all 384 routed experts per layer. Six are selected per token alongside a shared expert. The 1.75-bit figure applies to routed expert weights. The comparison charts use OpenCode’s 89,821 tokens divided by 4,490 seconds, or 20.0 tokens/s.

## Setup

Apple M5 Max, 64 GB unified memory, OpenCode 2.4.0, [Sushi 1.10.0](https://github.com/beamivalice/sushi/releases/tag/v1.10.0), [STQ 1.75 bpw package](https://huggingface.co/beamster/DeepSeek-V4.1-Flash-1214-Sushi-STQ-1.75bpw). Sushi chose a 46 GiB streaming budget with 108 expert slots per layer. Thinking and DSpark were enabled, vision was off, and context was 65,536 tokens. Only the original prompt and a copy of Dataset were supplied to the agent.

From the repository root, verify the saved result with Python 3 and optionally Chrome.

```sh
report=deepseek_v4_1_flash_1214_sushi/report.html
python3 benchmarks/sushi/verify.py "$report"
npm install --prefix .local-test/browser --ignore-scripts playwright-core
node benchmarks/sushi/offline.cjs "$report"
python3 benchmarks/sushi/verify.py "$report" .local-test/rendered.json
```

The local installation, model, diagnostic logs, browser checks and trial are under the ignored .local-test directory. For another run, preserve this directory and use a fresh copy of the project with .local-test/bin pointing at the extracted arm64 release directory and .local-test/home containing the Sushi model store. Run `bash benchmarks/sushi/run.sh` from the root. The script pulls missing weights and refuses to overwrite an existing trial. It uses port 19417 on loopback.
