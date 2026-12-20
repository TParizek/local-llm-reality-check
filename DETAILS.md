# Local LLM reality check: the details

The [summary](README.md) covers twelve selected runs. This page includes their reports, the scorecard, and the test setup.

**Jump to:** [All reports](#the-reports) · [How the test worked](#how-the-test-worked) · [The wrong answer](#2-the-one-wrong-answer-was-a-sign-bug) · [Speed and tokens](#3-local-is-slow-for-two-reasons-not-one) · [Hardware](#4-bigger-hardware-buys-less-than-you-think) · [SSD streaming](#5-deepseek-on-a-64-gb-macbook) · [Context size](#6-long-context-halves-the-speed) · [Harnesses](#7-mostly-the-model-partly-the-harness) · [Tuning Qwen4](#8-tuning-qwen4-on-the-same-macbook) · [NemoChonk](#9-nemochonk-nano-95b-a7b-in-lm-studio) · [Fine print](#fine-print)

## The reports

Every model built its page from scratch. **Click a screenshot to open the real thing.** The text is in Czech because the prompt asked for it.

<table>
<tr>
<td width="33%" valign="top"><a href="https://tparizek.github.io/local-llm-reality-check/gpt_6_2_astra_med_fast/report.html"><img src="assets/screenshots/gpt_6_2_astra_med_fast.png" alt="GPT-6.2-Astra · fast mode report"></a><br><b>GPT-6.2-Astra · fast mode</b><br>☁️ 1:03 · ✅ exact</td>
<td width="33%" valign="top"><a href="https://tparizek.github.io/local-llm-reality-check/sonnet_5_5_med/report.html"><img src="assets/screenshots/sonnet_5_5_med.png" alt="Claude Sonnet 5.5 report"></a><br><b>Claude Sonnet 5.5</b><br>☁️ 1:30 · ✅ exact</td>
<td width="33%" valign="top"><a href="https://tparizek.github.io/local-llm-reality-check/gpt_6_2_sol_med_fast/report.html"><img src="assets/screenshots/gpt_6_2_sol_med_fast.png" alt="GPT-6.2-Sol · fast mode report"></a><br><b>GPT-6.2-Sol · fast mode</b><br>☁️ 2:32 · ✅ exact</td>
</tr>
<tr>
<td valign="top"><a href="https://tparizek.github.io/local-llm-reality-check/gpt_6_2_astra_med/report.html"><img src="assets/screenshots/gpt_6_2_astra_med.png" alt="GPT-6.2-Astra report"></a><br><b>GPT-6.2-Astra</b><br>☁️ 2:36 · ✅ exact</td>
<td valign="top"><a href="https://tparizek.github.io/local-llm-reality-check/fable_5_2_med/report.html"><img src="assets/screenshots/fable_5_2_med.png" alt="Claude Fable 5.2 report"></a><br><b>Claude Fable 5.2</b><br>☁️ 2:39 · ✅ exact</td>
<td valign="top"><a href="https://tparizek.github.io/local-llm-reality-check/opus_5_5_med/report.html"><img src="assets/screenshots/opus_5_5_med.png" alt="Claude Opus 5.5 report"></a><br><b>Claude Opus 5.5</b><br>☁️ 2:47 · ✅ exact</td>
</tr>
<tr>
<td valign="top"><a href="https://tparizek.github.io/local-llm-reality-check/gpt_sol_6_2_med/report.html"><img src="assets/screenshots/gpt_sol_6_2_med.png" alt="GPT-6.2-Sol report"></a><br><b>GPT-6.2-Sol</b><br>☁️ 3:40 · ✅ exact</td>
<td valign="top"><a href="https://tparizek.github.io/local-llm-reality-check/thinkingcap_qwen_4_35b_a3b/report.html"><img src="assets/screenshots/thinkingcap_qwen_4_35b_a3b.png" alt="ThinkingCap Qwen4-35B-A3B report"></a><br><b>ThinkingCap Qwen4-35B-A3B</b><br>💻 8:17 · ⚠️ numbers exact, months mislabeled</td>
<td valign="top"><a href="https://tparizek.github.io/local-llm-reality-check/qwen_3_6_35b_a3b/report.html"><img src="assets/screenshots/qwen_3_6_35b_a3b.png" alt="Qwen3.6-35B-A3B report"></a><br><b>Qwen3.6-35B-A3B</b><br>💻 8:20 · ❌ total off by 4,278 Kč</td>
</tr>
<tr>
<td valign="top"><a href="nemochonk_nano_95b_a7b/report.html"><img src="assets/screenshots/nemochonk_nano_95b_a7b.png" alt="NemoChonk Nano 95B A7B report"></a><br><b>NemoChonk Nano 95B A7B</b><br>💻 17:30 · ⚠️ numbers and months exact, one recipient mislabeled</td>
<td valign="top"><a href="https://tparizek.github.io/local-llm-reality-check/thinkingcap_qwen_3_8_27b_dwq/report.html"><img src="assets/screenshots/thinkingcap_qwen_3_8_27b_dwq.png" alt="ThinkingCap Qwen3.8-27B report"></a><br><b>ThinkingCap Qwen3.8-27B</b><br>💻 34:36 · ✅ exact</td>
<td valign="top"><a href="https://tparizek.github.io/local-llm-reality-check/deepseek_v4_1_flash_1214_sushi/report.html"><img src="assets/screenshots/deepseek_v4_1_flash_1214_sushi.png" alt="DeepSeek V4.1 Flash 1214 report"></a><br><b>DeepSeek V4.1 Flash 1214</b><br>💻 1:14:50 · ✅ exact</td>
</tr>
</table>


☁️ cloud · 💻 local · "exact" means every total, category, month and person matches an independent recalculation (585,410.53 Kč).

| Model | Time | Correct? | Filter by category | Caught the 477 vs 480 trap |
|---|---|---|---|---|
| GPT-6.2-Astra · fast mode | 1:03 | ✅ | none (static page) | ✅ |
| Claude Sonnet 5.5 | 1:30 | ✅ | ✅ | ✅ |
| GPT-6.2-Sol · fast mode | 2:32 | ✅ | none (static page) | ✅ |
| GPT-6.2-Astra | 2:36 | ✅ | none (static page) | ✅ |
| Claude Fable 5.2 | 2:39 | ✅ | ✅ | ✅ |
| Claude Opus 5.5 | 2:47 | ✅ | ✅ | ✅ |
| GPT-6.2-Sol | 3:40 | ✅ | none (static page) | ✅ |
| ThinkingCap Qwen4-35B-A3B | 8:17 | ⚠️ labels | hover only | ✅ |
| Qwen3.6-35B-A3B | 8:20 | ❌ +0.73% | cosmetic only | ❌ |
| [NemoChonk Nano 95B A7B](#9-nemochonk-nano-95b-a7b-in-lm-studio) | 17:30 | ⚠️ one recipient display name | ✅ | ✅ |
| ThinkingCap Qwen3.8-27B | 34:36 | ✅ | highlight only | ✅ |
| [DeepSeek V4.1 Flash 1214](deepseek_v4_1_flash_1214_sushi/README.md) | 1:14:50 | ✅ | category and month highlighting | ✅ |

All twelve reports open offline, make no external requests and throw no console errors.

## How the test worked

- 📝 **The job.** Classify 480 bank transactions and build one self-contained HTML report. The exact prompt is in [`prompt.md`](prompt.md).
- 🗂 **The data.** Three synthetic Czech bank exports in [`Dataset/`](Dataset/). No real person, account or amount.
- 🪤 **The traps.** Transfers between own accounts, card repayments, 2 refunds, 3 payments with no recipient, and a prompt that says 477 rows when the files hold 480.
- 💻 **Local.** MacBook Pro 14-inch, M5 Max (40-core GPU), 64 GB. OpenCode used LM Studio for Qwen in High Power mode and for NemoChonk in Automatic mode. DeepSeek used Sushi 1.10.0.
- ☁️ **Cloud.** Claude Code and OpenAI Codex CLI. The two GPT-6.2 models were run twice: in standard mode and with fast mode on.
- 🧠 **Thinking level.** Cloud models at medium effort. Locally: Qwen3.8 at medium, Qwen4 at high (its default), Qwen3.6 and DeepSeek with thinking on.
- 🧩 **Qwen models.** Qwen3.6 and Qwen4 are "A3B" mixture-of-experts models: 35B parameters, but only about 3B are used for each token, so they run fast. Qwen3.8-27B is a dense model that uses all 27B for every token. It is slower by design, not a weaker model.
- 🎯 **Scoring.** One representative run per model and mode, checked against an independent recalculation. The NemoChonk entry uses its second full-context run.

## Findings in depth

### 1. Local models are a real option for sensitive data

A 64 GB laptop produced correct, usable reports with no data leaving the machine.

### 2. The one wrong answer was a sign bug

**Qwen3.6-35B-A3B reported 589,688.53 Kč instead of 585,410.53 Kč.**

- It classified the two refunds (849 Kč and 1,290 Kč) correctly.
- Then it summed with `abs(amount)`, so the refunds were **added** instead of subtracted: 2 × 2,139 = 4,278 Kč.
- Its own methodology note says refunds reduce the total. The numbers do the opposite.
- Its chat summary quoted a third figure (589,522 Kč) that appears nowhere in its files.

### 3. Local is slow for two reasons, not one

![Effective speed during the run](assets/charts/speed.svg)

![Tokens generated to finish the task](assets/charts/tokens.svg)

- **Slower per token.** The dense Qwen3.8-27B ran at 15 tokens/s end to end, because it computes with all 27B parameters on every token. The two A3B models use about 3B per token and ran at 51 to 56.
- **More tokens for the same job.** The Qwen runs generated 25K to 31K tokens. DeepSeek generated 89.8K in OpenCode. Cloud models needed 4K to 20K.
- NemoChonk generated 39.4K tokens at 37.5 tokens/s. It used about 28% more tokens than Qwen3.8 and finished in about half the time.
- The two A3B models were **faster per token than GPT-6.2 in standard mode**. They still lost, because they needed about 3 to 5 times more tokens.
- **Fast mode helps the cloud further.** GPT-6.2 with fast mode on ran about 1.4 to 1.7 times faster per token.
- **Cloud was cheap too.** Roughly $0.20 to $1.50 per run at API list prices, estimated from the logged token counts.

### 4. Bigger hardware buys less than you think

![Would other hardware close the gap?](assets/charts/hardware.svg)

- **More memory is not more speed.** It lets you load a bigger model, and bigger models run slower. GLM-5.3 (744B) on a 512 GB Mac Studio does about 24 tokens/s.
- **A faster chip helps a bit.** The M5 Ultra is roughly 1.2 to 2.4 times an M5 Max, depending on the model.
- **NVIDIA DGX Spark is not faster at generation** than an M5 Max on this model class. It is better at reading long prompts and serving many requests at once.
- **Clean benchmarks flatter everything.** This class of model hits about 124 tokens/s on a short prompt. In my agent session with a long context it ran at 57.

What matching Claude Sonnet at home would take:

| Open model | Intelligence index¹ | Hardware to run it fast | Rough price |
|---|---|---|---|
| Qwen4-35B-A3B | 25 | 64 GB MacBook | what I used |
| GLM-5.3 (744B) | 32 | 8× H200 GPU server | ≈ 6.7M Kč before VAT |
| Kimi K3.1 Pro (2.8T) | 46 | 8× B300 GPU server, ≈14 kW | ≈ 11.7M Kč before VAT |
| *Claude Sonnet 5.5* | *31 medium · 41 high · 55 max* | *API* | *$2 / $10 per 1M tokens* |

¹ Artificial Analysis Intelligence Index, late 2026. Local scores are for full-precision weights, not the quantized builds I ran.

**Sonnet-level local AI lives in a server room, not on a desk.**

### 5. DeepSeek on a 64 GB MacBook

[DeepSeek V4.1 Flash 1214](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1214) produced an [exact report](https://tparizek.github.io/local-llm-reality-check/deepseek_v4_1_flash_1214_sushi/report.html) on the same laptop. All 176 month-by-category cells matched an independent calculation. The chart and table labels were correct, and clicking a category or month highlighted it in the matrix.

**How 763B parameters fit.** The checkpoint includes a 552B backbone, 196B of lookup memory and roughly 15B in other components. The [model architecture](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash) activates about 8B parameters per input token and 16B per generated token. Each layer selects six of 384 routed experts and also uses one shared expert.

The [Sushi package](https://huggingface.co/beamster/DeepSeek-V4.1-Flash-1214-Sushi-STQ-1.75bpw) keeps all 40 layers and compresses the routed expert weights to an average of 1.75 bits each. The download took about 332 GB on disk. With a 46 GiB streaming budget, Sushi cached 108 experts per layer in memory and fetched others from the internal SSD as needed. Vision was off. Quantization can affect accuracy, so this result applies to this build.

**Where the time went.** The first correct HTML appeared after 1:04:09. OpenCode finished at **1:14:50** after further edits and validation. One generation reached the 65,536-token context limit. OpenCode continued with a shorter history. Sandbox restrictions caused retries during shell and browser checks. I verified the final page independently in offline Chrome. Timing excludes the download, model startup and warm-up.

| What was counted | Generated tokens | Tokens/s over the full session |
|---|---:|---:|
| OpenCode steps, used in the comparison charts | 89,821 | 20.0 |
| All 57 streamed Sushi requests, including auxiliary work | 100,908 | 22.5 |

OpenCode recorded 60,133 reasoning tokens and 29,688 output tokens. DeepSeek generated nearly three times as many tokens as Qwen3.8 and took 2.16 times as long. [Run notes and verification](deepseek_v4_1_flash_1214_sushi/README.md)

**Other SSD results depend on the setup.** [Colibri users reported about 2 tokens/s](https://github.com/JustVugg/colibri/issues/387) for GLM on a 128 GB M5 Max. The model, engine and workload differ, so that figure cannot predict DeepSeek’s speed.

### 6. Long context halves the speed

![Speed drops as the context grows](assets/charts/context.svg)

- **My first real run averaged 9.3 tokens/s.** Same model, same MacBook, on my actual bank data, with the context growing to 168K tokens.
- **The benchmark run averaged 17.3.** Its context peaked at 106K.
- **Same pattern on the faster model.** Qwen3.6-35B-A3B ran at 75 to 77 tokens/s up to 63K of context and at 57 once it reached 139K.
- **Energy mode mattered much less.** That first run was in macOS Automatic mode, the later ones in High Power. At the same context size the gap was small: about 12 vs 14 tokens/s above 100K.

**Keep agent sessions short.** A fresh session is the cheapest speed-up there is.

### 7. Mostly the model, partly the harness

![Same model, three harnesses](assets/charts/harness.svg)

Local models ran in OpenCode, the cloud models in Codex CLI and Claude Code. To see what causes the token gap, I ran Qwen4 in all three.

| Qwen4 running in | Tokens | Turns | Time | Report |
|---|---|---|---|---|
| Codex CLI | 21.3K | 29 | 5:17 | total right, one category wrong |
| OpenCode | 27.9K | 28 | 8:17 | numbers right, months mislabeled |
| Claude Code | 36.9K | 27 | 9:33 | all numbers exact |

- **The wordiness follows the model.** Qwen4 took 27 to 29 turns and 21K to 37K tokens everywhere. In the same harnesses, GPT-6.2 needed 6K to 10K and Claude 12K to 20K.
- **The harness still matters.** There is a 1.7 times spread between the leanest run and the heaviest.
- **Bigger instructions, bigger context.** Claude Code's built-in prompt pushed the context to 70K tokens, against 45K in Codex.
- **It is one run per harness.** Read the ranking of harnesses as a hint, not a result.

### 8. Tuning Qwen4 on the same MacBook

The fastest follow-up took **3:22**, down from **8:17** for the original ThinkingCap Qwen4-35B-A3B run. It got all 176 cells in the month-by-category table right, including the month labels. I kept these five extra runs separate from the main comparison so that testing Qwen4 more often would not give it an advantage.

![Qwen4 took 8:17 in the baseline and 3:22 with oMLX, MTP and low thinking effort](assets/charts/qwen4_tuning.svg)

The baseline link opens the original Czech report. The five follow-up links show static previews of the summaries, charts and tables. Individual transactions and payees stay out of these previews. The speed column includes time spent reading prompts, running tools and checking the page.

| Qwen4 report | Tokens | Tokens/s | Time | What I found |
|---|---:|---:|---:|---|
| [GGUF baseline](https://tparizek.github.io/local-llm-reality-check/thinkingcap_qwen_4_35b_a3b/report.html) | 27,871 | 56.1 | 8:17 | Correct amounts, wrong month labels |
| [MLX](https://tparizek.github.io/local-llm-reality-check/assets/reports/qwen4_mlx_4bit.html) | 29,485 | 49.1 | 10:01 | Exact |
| [MLX repeat](https://tparizek.github.io/local-llm-reality-check/assets/reports/qwen4_mlx_4bit_run2.html) | 32,686 | 48.9 | 11:09 | January under February, November under `undefined` |
| [oMLX](https://tparizek.github.io/local-llm-reality-check/assets/reports/qwen4_omlx_off.html) | 56,057 | 88.0 | 10:37 | Exact, August abbreviated “Spr” instead of “Srp” |
| [oMLX + MTP](https://tparizek.github.io/local-llm-reality-check/assets/reports/qwen4_omlx_mtp.html) | 49,773 | 119.9 | 6:55 | Exact after fixing its own refund error |
| [oMLX + MTP, low effort](https://tparizek.github.io/local-llm-reality-check/assets/reports/qwen4_omlx_mtp_low.html) | 25,472 | 126.1 | **3:22** | Exact on the first calculation |

- **Switching to MLX alone took longer.** The same MLX weights ran faster in the oMLX engine, but that run generated twice as many tokens as the baseline.
- **Speculative decoding helped.** Multi-token prediction (MTP) lets the model propose several tokens and check them together. On a separate 512-token coding test, enabling MTP in oMLX raised median generation speed from 115 to 189 tokens/s, a 65% gain.
- **The largest time saving came with lower thinking effort.** The two MTP runs had similar effective speeds. The low-effort run generated 49% fewer tokens and finished 3:33 sooner.

<details>
<summary><b>Settings, checks and limits of the comparison</b></summary>

All runs used [the same prompt](prompt.md), [three CSVs](Dataset/) and OpenCode on a 64 GB M5 Max. The baseline used Q4_K_M GGUF with llama.cpp. The follow-ups used [BottleCap’s MLX 4-bit checkpoint](https://huggingface.co/bottlecapai/ThinkingCap-Qwen4-35B-A3B-MLX-4bit/tree/d0c2fbd5999f32554daf3912a62b5544dd132479) with its compatibility tokenizer, a 262,144-token context and a fresh workspace for each run. The per-request output limit rose from 16,384 in the baseline to 32,768 in the follow-ups. Timing excludes model loading and warm-up.

- MLX run 1 used Automatic power mode. Run 2 and both oMLX configurations at high effort used High Power, as did the low-effort run. The two MLX runs used LM Studio’s MLX 1.16.0 engine.
- oMLX with and without MTP used LM Studio’s M5 runtime 0.9.0. The draft depth was two tokens. For the short test I asked for a Python function to print the first 100 primes. I used temperature zero, a 512-token limit, one warm-up and three timed generations per mode. The unrounded medians were 114.57 and 188.94 tokens/s.
- Low effort used the bundled oMLX runtime directly because LM Studio ignored the effort setting. On a separate 256-token probe, low used 71 reasoning tokens on both attempts and high used all 256. I compared combined output and reasoning tokens because the endpoints classified reasoning differently.

Only standard MLX ran twice. The endpoint, number of tool calls and time spent validating the report varied. These runs show what worked on this task, but cannot isolate the effect of thinking effort or predict how often a model will get the labels right.

</details>

### 9. NemoChonk Nano 95B A7B in LM Studio

The [Unsloth UD-Q2_K_XL GGUF](https://huggingface.co/unsloth/NemoChonk-Nano-95B-A7B-Preview-GGUF) ran in LM Studio’s llama.cpp 2.89.0 runtime on the same 64 GB M5 Max, in Automatic power mode. OpenCode 2.4.0 received the unchanged [prompt](prompt.md) and a fresh copy of the three CSVs for each trial. Session timing excludes model loading and warm-up. Effective tokens per second include tool calls and validation.

The second full-context run represents NemoChonk in the main scorecard and charts. Its [generated report](nemochonk_nano_95b_a7b/report.html) can be rebuilt with `python3 nemochonk_nano_95b_a7b/scripts/build_report.py` from the repository root.

| NemoChonk trial | Context / response cap | First HTML | Session time | Generated tokens | Effective tokens/s | Result |
|---|---:|---:|---:|---:|---:|---|
| Initial run 1 | 65,536 / 16,384 | 21:13 | 23:49 | 46,285 | 32.4 | Exact amounts and month labels |
| Initial run 2 | 65,536 / 16,384 | 26:08 | 37:25 at stop | 68,200 | 30.4 | Exact amounts and month labels. Stopped during post-report validation. |
| Full-context run 1 | 1,048,576 / 32,768 | 13:22 | 20:12 | 44,575 | 36.8 | Exact amounts and month labels. Two equivalent category label variants. |
| Full-context run 2 | 1,048,576 / 32,768 | 13:09 | 17:30 | 39,390 | 37.5 | Exact amounts and month labels. One incorrect recipient display name. |

All four reports reconciled 480 transactions to 585,410.53 Kč, including the two refunds and both internal-transfer pairs. Each rendered all 176 month-by-category cells correctly and loaded offline in Chrome without console errors or external requests. The initial reports showed the mortgage as the top expense in the category table. The full-context reports also named it in the summary cards. Full-context run 2 displayed the source name `NOVÁK JANA` alongside the erroneous `Jan Novák`. Its underlying transaction audit and the recipient's total were correct.

Both initial runs hit the 16,384-token response cap during a file write and recovered. OpenCode also compacted the conversation in both sessions. The full-context runs peaked at 80,691 and 74,318 input tokens without a response-length stop. The full window loaded with FP16 cache precision, and decoding fell to about 2 tokens/s in the smoke test as swap use rose. The timed reruns used a Q8_0 key and value cache with full GPU offload. Context, response cap, and cache precision changed together.

The full-context setup produced both first reports in just over 13 minutes. The complete sessions were still slower than the two Qwen4 MLX sessions (10:01 and 11:09) and the tuned Qwen4 oMLX run (3:22). They were faster than ThinkingCap Qwen3.8-27B (34:36) and DeepSeek V4.1 Flash (1:14:50). The four original HTML files, build scripts, and logs are available in the local checkout under `.local-test/nemochonk/`.

## Fine print

<details>
<summary><b>Caveats</b></summary>

- The main scorecard uses one representative run per model and mode. Sections 8 and 9 show how much repeats can vary.
- One task. Data wrangling plus a single HTML page. Not a coding benchmark.
- Different harnesses. OpenCode, Claude Code and Codex CLI each add their own overhead.
- Thinking levels varied in the main comparison. Cloud and Qwen3.8 ran at medium, Qwen4 at high, Qwen3.6 has only on or off. LM Studio ignores the level sent over its API, so I set it in the chat template and checked the prompts it built.
- Qwen used 4-bit and 6-bit builds. DeepSeek used mixed precision with 1.75-bit routed experts.
- Hardware numbers in section 4 are from public sources, not my own tests. An RTX 5090 desktop is reportedly much faster than any of these for 30B-class models.

</details>

<details>
<summary><b>What is in this repo</b></summary>

```
prompt.md                             the task, exactly as given to every model
Dataset/                              synthetic bank exports (3 CSV files)
<model>/report.html                   what each model produced, plus its scripts
assets/charts/                        charts for README and DETAILS (python3 assets/make_charts.py)
assets/screenshots/                   report thumbnails
benchmarks/sushi/                    DeepSeek runner and independent checks
```

| Folder | Model | Runs on |
|---|---|---|
| `sonnet_5_5_med` | Claude Sonnet 5.5, medium effort | Claude Code |
| `opus_5_5_med` | Claude Opus 5.5, medium effort | Claude Code |
| `fable_5_2_med` | Claude Fable 5.2, medium effort | Claude Code |
| `gpt_6_2_astra_med` | GPT-6.2-Astra, medium effort | Codex CLI |
| `gpt_6_2_astra_med_fast` | GPT-6.2-Astra, medium effort, fast mode | Codex CLI |
| `gpt_sol_6_2_med` | GPT-6.2-Sol, medium effort | Codex CLI |
| `gpt_6_2_sol_med_fast` | GPT-6.2-Sol, medium effort, fast mode | Codex CLI |
| `deepseek_v4_1_flash_1214_sushi` | DeepSeek V4.1 Flash 1214, STQ 1.75 bpw, thinking on | Sushi + OpenCode |
| `qwen_3_6_35b_a3b` | Qwen3.6-35B-A3B, 6-bit MLX, thinking on | LM Studio + OpenCode |
| `thinkingcap_qwen_4_35b_a3b` | BottleCap ThinkingCap Qwen4-35B-A3B, Q4_K_M GGUF, high effort | LM Studio + OpenCode |
| `thinkingcap_qwen_4_35b_a3b_codex` | same model, harness test for section 7 | LM Studio + Codex CLI |
| `thinkingcap_qwen_4_35b_a3b_claude_code` | same model, harness test for section 7 | LM Studio + Claude Code |
| `thinkingcap_qwen_3_8_27b_dwq` | BottleCap ThinkingCap Qwen3.8-27B, 4-bit DWQ MLX, medium effort | LM Studio + OpenCode |

</details>

<details>
<summary><b>Sources for the hardware numbers</b></summary>

- Mac Studio and MacBook speeds: [vsesmart.cz](https://vsesmart.cz/apple/macbook-pro-vs-mac-studio-srovnani-vykon-ai/), [BGR](https://www.bgr.com/2264114/mac-studio-m5-ultra-review/), [llamaperf](https://llamaperf.com/gpu/m5-ultra-512gb)
- Mac Studio prices: [Macworld](https://www.macworld.com/article/3271691/the-mac-studio-with-512gb-of-ram-is-shipping-and-it-costs-new-car-money.html), [borncity](https://borncity.com/news/mac-studio-mit-m5-ultra-512-gigabyte-speicher-kosten-ab-22-299-dollar/)
- DGX Spark: [NVIDIA developer forum](https://forums.developer.nvidia.com/t/benchmark-report-qwen3-6-35b-a3b-nvfp4-on-nvidia-dgx-spark-jetson-thor-blackwell-6000-pro/371810), [The Register](https://www.theregister.com/a/5300622)
- GPU server prices: [VRLA Tech](https://vrlatech.com/how-much-does-an-ai-server-cost-2026/), [Zenn](https://zenn.dev/t_tokunaga/articles/2026-07-10-china-open-weight-self-host-economics?locale=en)
- Intelligence index: [Artificial Analysis](https://artificialanalysis.ai/models/claude-sonnet-5-5), [Lyceum](https://lyceum.technology/magazine/which-open-weight-models-match-claude-sonnet-quality/)
- GPU server speed: [Spheron](https://www.spheron.network/blog/kimi-k3-1-vs-deepseek-v4-1-b300/), [onprem.ai](https://www.onprem.ai/en/ai-llm-models/kimi-k3.1-pro/)
- SSD streaming: [Colibri issue #387](https://github.com/JustVugg/colibri/issues/387), [argodrive](https://github.com/argonautlabsai/argodrive)

</details>
