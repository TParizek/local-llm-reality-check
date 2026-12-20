<div align="center">

<h1>Local LLM reality check</h1>

<p><b>Can a laptop replace cloud AI when the data is too private to share?</b><br>
I gave ten models the same synthetic bank statements and asked each to build a spending report. Five ran on my MacBook and five ran in the cloud. Two cloud models also ran in fast mode, bringing the main comparison to twelve runs.</p>

<img src="assets/charts/hero.svg" alt="4 of 5 local models got every number right. Local runs took 8 to 75 minutes versus 1 to 4 in the cloud. A server that runs a cloud-class model fast costs about 7 to 12M Kč.">

</div>

> **The short answer.** Use a local model when the data must stay on your machine and you can wait. Check its numbers. Do not buy hardware expecting cloud speed.

## 1. Does it work?

**Yes.** A 64 GB MacBook produced correct, usable reports with no data leaving the machine. Four of five local models got every number right. Three of those four also labeled every month correctly. NemoChonk misstated one recipient’s display name.

<table>
<tr>
<td width="50%" valign="top"><a href="https://tparizek.github.io/local-llm-reality-check/deepseek_v4_1_flash_1214_sushi/report.html"><img src="assets/screenshots/deepseek_v4_1_flash_1214_sushi.png" alt="DeepSeek V4.1 Flash 1214 report"></a><br><b>DeepSeek V4.1 Flash 1214</b><br>✅ every number exact · 1:14:50</td>
<td width="50%" valign="top"><a href="https://tparizek.github.io/local-llm-reality-check/thinkingcap_qwen_3_8_27b_dwq/report.html"><img src="assets/screenshots/thinkingcap_qwen_3_8_27b_dwq.png" alt="ThinkingCap Qwen3.8-27B report"></a><br><b>ThinkingCap Qwen3.8-27B</b><br>✅ every number exact · 34:36</td>
</tr>
<tr>
<td width="50%" valign="top"><a href="https://tparizek.github.io/local-llm-reality-check/thinkingcap_qwen_4_35b_a3b/report.html"><img src="assets/screenshots/thinkingcap_qwen_4_35b_a3b.png" alt="ThinkingCap Qwen4-35B-A3B report"></a><br><b>ThinkingCap Qwen4-35B-A3B</b><br>✅ numbers exact · ⚠️ months mislabeled · 8:17</td>
<td width="50%" valign="top"><a href="https://tparizek.github.io/local-llm-reality-check/qwen_3_6_35b_a3b/report.html"><img src="assets/screenshots/qwen_3_6_35b_a3b.png" alt="Qwen3.6-35B-A3B report"></a><br><b>Qwen3.6-35B-A3B</b><br>❌ total off by 0.73% · 8:20</td>
</tr>
<tr>
<td width="50%" valign="top"><a href="nemochonk_nano_95b_a7b/report.html"><img src="assets/screenshots/nemochonk_nano_95b_a7b.png" alt="NemoChonk Nano 95B A7B report"></a><br><b>NemoChonk Nano 95B A7B</b><br>✅ numbers and months exact · ⚠️ one recipient mislabeled · 17:30</td>
</tr>
</table>

Click a screenshot to open the report. All five cloud models were exact. [See all twelve reports and the scorecard](DETAILS.md#the-reports).

> ⚠️ **Check the output.** The wrong report looks just as finished as the right ones. It added two refunds instead of subtracting them, and nothing on the page gives that away.

## 2. How slow is it?

**In the main comparison, local runs took 8 to 75 minutes and cloud runs took 1 to 4.**

**A 763B model on a 64 GB MacBook.** Sushi stored the 332 GB quantized model on the internal SSD and loaded weights as needed. DeepSeek V4.1 Flash 1214 activates about 16B of its 763B parameters per generated token. The first correct report took 1:04:09. The full session took 1:14:50, more than twice Qwen3.8’s 34:36 for the same accuracy. [How it fit and what took so long](DETAILS.md#5-deepseek-on-a-64-gb-macbook)

![Time to finish the task](assets/charts/time.svg)

**NemoChonk on the same MacBook.** The selected full-context run wrote its first report at **13:09** and finished at **17:30**, about half the time of Qwen3.8 and roughly twice the time of baseline Qwen4. [See the NemoChonk settings and repeats](DETAILS.md#9-nemochonk-nano-95b-a7b-in-lm-studio).

**Follow-up.** On the same MacBook, Qwen4 finished in **3:22** with oMLX, speculative decoding and low thinking effort. That put it within the cloud range for this task, with every number and month label correct. [See the five follow-up runs](DETAILS.md#8-tuning-qwen4-on-the-same-macbook).

## 3. Why is it slow?

**DeepSeek generated more tokens than any other model.** OpenCode logged 89,821 tokens, including 60,133 for reasoning. DeepSeek averaged 20 tokens/s against Qwen3.8’s 15, but generated almost three times as many tokens.

**They write more.** In the baseline, Qwen4 wrote about as fast as GPT-6.2-Astra in fast mode (56 vs 60 tokens per second). It took eight times longer because it wrote seven times more.

NemoChonk generated **39,390 tokens** at **37.5 tokens/s** end to end. Qwen3.8 generated fewer tokens (30,759), but its effective speed was 15 tokens/s.

![Tokens generated to finish the task](assets/charts/tokens.svg)

**And one of them writes slowly.** Qwen3.8 is a heavier kind of model and wrote at 15 tokens per second. Cloud models ran at 36 to 136 tokens/s.

![Effective speed during the run](assets/charts/speed.svg)

Running Qwen4 in the same apps the cloud models used did not change this: [details](DETAILS.md#7-mostly-the-model-partly-the-harness).

## 4. Can better consumer hardware fix it?

**No.** The open model closest to Claude Sonnet needs the largest Mac Studio (about 659,000 Kč) and still writes at roughly a sixth of Sonnet's speed. Getting close to cloud speed from a model that capable takes a GPU server: about 11.7M Kč ($520K) buys roughly 100 tokens per second for one user.

![Running a Sonnet-class model at home](assets/charts/sonnet_class.svg)

Cheaper machines run smaller models quickly, but those are the models from sections 1 to 3, not Sonnet's equals: [details](DETAILS.md#4-bigger-hardware-buys-less-than-you-think).

## More

- **[All twelve reports and the scorecard](DETAILS.md#the-reports)**
- **[How the test worked](DETAILS.md#how-the-test-worked)**: the prompt, the synthetic data, the traps, the setup
- **[Deep dives](DETAILS.md#findings-in-depth)**: the bug behind the wrong total, speed per token, hardware prices, running DeepSeek from disk, why long sessions get slow, and the same model in three different apps
- **[Caveats and sources](DETAILS.md#fine-print)**: one task, repeated runs, and where the hardware numbers come from
