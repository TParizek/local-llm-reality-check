<div align="center">

<h1>Local LLM reality check</h1>

<p><b>Can a laptop replace cloud AI when the data is too private to share?</b><br>
I gave 8 models the same synthetic bank statements and the same job: build a spending report. Three ran on my MacBook, five in the cloud. Two of the cloud models also ran in a fast mode, so there are ten runs.</p>

<img src="assets/charts/hero.svg" alt="2 of 3 local models got every number right. They were 2 to 33 times slower than cloud models. A server that runs a cloud-class model fast costs about 7 to 12M Kč.">

</div>

> **The short answer.** Use a local model when the data must stay on your machine and you can wait. Check its numbers. Do not buy hardware expecting cloud speed.

## 1. Does it work?

**Yes.** A 64 GB MacBook produced correct, usable reports with no data leaving the machine. Two of the three local models got every number right.

<table>
<tr>
<td width="33%" valign="top"><a href="https://tparizek.github.io/local-llm-reality-check/thinkingcap_qwen_3_8_27b_dwq/report.html"><img src="assets/screenshots/thinkingcap_qwen_3_8_27b_dwq.png" alt="ThinkingCap Qwen3.8-27B report"></a><br><b>ThinkingCap Qwen3.8-27B</b><br>✅ every number exact</td>
<td width="33%" valign="top"><a href="https://tparizek.github.io/local-llm-reality-check/thinkingcap_qwen_4_35b_a3b/report.html"><img src="assets/screenshots/thinkingcap_qwen_4_35b_a3b.png" alt="ThinkingCap Qwen4-35B-A3B report"></a><br><b>ThinkingCap Qwen4-35B-A3B</b><br>✅ numbers exact · ⚠️ months mislabeled</td>
<td width="33%" valign="top"><a href="https://tparizek.github.io/local-llm-reality-check/qwen_3_6_35b_a3b/report.html"><img src="assets/screenshots/qwen_3_6_35b_a3b.png" alt="Qwen3.6-35B-A3B report"></a><br><b>Qwen3.6-35B-A3B</b><br>❌ total off by 0.73%</td>
</tr>
</table>

Click a screenshot to open the report. All five cloud models were exact: [see all ten reports](DETAILS.md#the-reports).

> ⚠️ **Check the output.** The wrong report looks just as finished as the right ones. It added two refunds instead of subtracting them, and nothing on the page gives that away.

## 2. How slow is it?

**Local took 8 to 35 minutes. Cloud took 1 to 4.**

![Time to finish the task](assets/charts/time.svg)

## 3. Why is it slow?

**Two reasons: local models write far more to get the same job done, and the most accurate one also writes slowly.** Models think and answer in tokens, roughly word pieces, and time is simply tokens divided by speed.

**They write more.** Qwen4 wrote about as fast as GPT-6.2-Astra in fast mode (56 vs 60 tokens per second). It took eight times longer because it wrote seven times more.

![Tokens generated to finish the task](assets/charts/tokens.svg)

**And one of them writes slowly.** Qwen3.8 is a heavier kind of model and wrote at 15 tokens per second. Cloud models ran at 36 to 136.

![Effective speed during the run](assets/charts/speed.svg)

Running Qwen4 in the same apps the cloud models used did not change this: [details](DETAILS.md#7-mostly-the-model-partly-the-harness).

## 4. Can better consumer hardware fix it?

**No.** The open model closest to Claude Sonnet needs the largest Mac Studio (about 659,000 Kč) and still writes at roughly a sixth of Sonnet's speed. Getting close to cloud speed from a model that capable takes a GPU server: about 11.7M Kč ($520K) buys roughly 100 tokens per second for one user.

![Running a Sonnet-class model at home](assets/charts/sonnet_class.svg)

Cheaper machines run smaller models quickly, but those are the models from sections 1 to 3, not Sonnet's equals: [details](DETAILS.md#4-bigger-hardware-buys-less-than-you-think).

## More

- **[All ten reports and the scorecard](DETAILS.md#the-reports)**
- **[How the test worked](DETAILS.md#how-the-test-worked)**: the prompt, the synthetic data, the traps, the setup
- **[Deep dives](DETAILS.md#findings-in-depth)**: the bug behind the wrong total, speed per token, hardware prices, running a giant model from disk, why long sessions get slow, and the same model in three different apps
- **[Caveats and sources](DETAILS.md#fine-print)**: one run per model, one task, and where the hardware numbers come from
