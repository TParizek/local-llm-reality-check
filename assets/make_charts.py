"""Regenerates the README and DETAILS charts: python3 assets/make_charts.py"""
from pathlib import Path

OUT = Path(__file__).parent / "charts"
W = 760
LABEL_W = 250
PLOT_W = 380
BAR_H = 20

STYLE = """
.bg{fill:#fff;stroke:#0b0b0b1a}
.t1{fill:#191919}.t2{fill:#666}
.grid{stroke:#e7e7e7}.base{stroke:#c2c2c2}
.cloud{fill:#257de0}.local{fill:#f47230}.est{fill:#00b894}
.cloud.approx{stroke:#257de0}.local.approx{stroke:#f47230}.est.approx{stroke:#00b894}
.approx{fill-opacity:.22;stroke-width:1.5;stroke-dasharray:5 4}
text{font-family:system-ui,-apple-system,"Segoe UI",Helvetica,Arial,sans-serif}
@media (prefers-color-scheme:dark){
.bg{fill:#191919;stroke:#ffffff1a}
.t1{fill:#efefef}.t2{fill:#9c9c9c}
.grid{stroke:#303030}.base{stroke:#474747}
.cloud{fill:#338ced}.local{fill:#e76624}.est{fill:#00a888}
.cloud.approx{stroke:#338ced}.local.approx{stroke:#e76624}.est.approx{stroke:#00a888}
}
"""

LEGEND_NAMES = {
    "cloud": "Cloud model",
    "local": "Local model (MacBook Pro M5 Max, 64 GB)",
}


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;")


def bar(x, y, w, cls):
    w = max(w, 3)
    r = min(4, w)
    return (
        f'<path class="{cls}" d="M{x},{y}h{w - r}a{r},{r} 0 0 1 {r},{r}'
        f'v{BAR_H - 2 * r}a{r},{r} 0 0 1 -{r},{r}h-{w - r}z"/>'
    )


def hbar(name, title, subtitle, rows, ticks, tick_fmt, axis_title, unit, footnote=(), legend=LEGEND_NAMES):
    """rows: (label, sublabel, value, group, value_label, approx, note)"""
    row_h = 46 if any(r[1] for r in rows) else 36
    vmax = ticks[-1]
    groups = list(dict.fromkeys(r[3] for r in rows))
    top = 100 if len(groups) > 1 else 76
    plot_h = len(rows) * row_h
    H = top + plot_h + 56 + (12 + 18 * len(footnote) if footnote else 0)
    x0 = 24 + LABEL_W
    o = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="{esc(title)}">',
        f"<style>{STYLE}</style>",
        f'<rect class="bg" x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="10"/>',
        f'<text class="t1" x="24" y="36" font-size="18" font-weight="600">{esc(title)}</text>',
        f'<text class="t2" x="24" y="58" font-size="13.5">{esc(subtitle)}</text>',
    ]
    if len(groups) > 1:
        lx = 24
        for g in groups:
            approx = " approx" if all(r[5] for r in rows if r[3] == g) else ""
            o.append(f'<rect class="{g}{approx}" x="{lx}" y="72" width="11" height="11" rx="2"/>')
            o.append(f'<text class="t2" x="{lx + 17}" y="82" font-size="12.5">{esc(legend[g])}</text>')
            lx += 17 + 6.7 * len(legend[g]) + 22
    for t in ticks:
        x = x0 + PLOT_W * t / vmax
        o.append(f'<line class="{"base" if t == 0 else "grid"}" x1="{x}" x2="{x}" y1="{top}" y2="{top + plot_h}"/>')
        o.append(f'<text class="t2" x="{x}" y="{top + plot_h + 19}" font-size="12" text-anchor="middle">{esc(tick_fmt(t))}</text>')
    o.append(f'<text class="t2" x="{x0 + PLOT_W / 2}" y="{top + plot_h + 41}" font-size="12.5" font-weight="600" text-anchor="middle">{esc(axis_title)}</text>')
    for i, (label, sub, value, group, vlabel, approx, note) in enumerate(rows):
        cy = top + i * row_h + row_h / 2
        o.append(f'<text class="t1" x="{x0 - 12}" y="{cy - 2 if sub else cy + 5}" font-size="14" font-weight="600" text-anchor="end">{esc(label)}</text>')
        if sub:
            o.append(f'<text class="t2" x="{x0 - 12}" y="{cy + 14}" font-size="12" text-anchor="end">{esc(sub)}</text>')
        w = PLOT_W * value / vmax
        o.append(bar(x0, cy - BAR_H / 2, w, group + (" approx" if approx else "")))
        tail = f"{unit} {note}".strip()
        o.append(
            f'<text class="t1" x="{x0 + max(w, 3) + 8}" y="{cy + 5}" font-size="14" font-weight="600">{esc(vlabel)}'
            f'<tspan class="t2" font-size="12.5" font-weight="400"> {esc(tail)}</tspan></text>'
        )
    for j, line in enumerate(footnote):
        o.append(f'<text class="t2" x="24" y="{top + plot_h + 72 + 18 * j}" font-size="12">{esc(line)}</text>')
    o.append("</svg>")
    OUT.mkdir(exist_ok=True)
    (OUT / f"{name}.svg").write_text("\n".join(o), encoding="utf-8")


def tiles(name, items):
    """items: (value, label line 1, label line 2)"""
    gap, H = 14, 124
    w = (W - gap * (len(items) - 1)) / len(items)
    o = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="Key numbers">',
        f"<style>{STYLE}</style>",
    ]
    for i, (value, l1, l2) in enumerate(items):
        x = i * (w + gap)
        o.append(f'<rect class="bg" x="{x + .5}" y=".5" width="{w - 1}" height="{H - 1}" rx="10"/>')
        o.append(f'<text class="t1" x="{x + 20}" y="52" font-size="32" font-weight="650">{esc(value)}</text>')
        o.append(f'<text class="t2" x="{x + 20}" y="80" font-size="13.5">{esc(l1)}</text>')
        o.append(f'<text class="t2" x="{x + 20}" y="99" font-size="13.5">{esc(l2)}</text>')
    o.append("</svg>")
    (OUT / f"{name}.svg").write_text("\n".join(o), encoding="utf-8")


def thousands(t):
    return f"{t // 1000}K" if t else "0"


tiles(
    "hero",
    [
        ("4 of 5", "local models got every", "number right"),
        ("8–75 min", "for a local run, versus", "1–4 minutes in the cloud"),
        ("7–12M Kč", "for a server that runs a", "cloud-class model fast"),
    ],
)

hbar(
    "time",
    "Time to finish the task",
    "From prompt to final answer. Same prompt and data for every run.",
    [
        ("GPT-6.2-Astra · fast mode", "Codex CLI · medium effort", 63, "cloud", "1:03", False, ""),
        ("Claude Sonnet 5.5", "Claude Code · medium effort", 90, "cloud", "1:30", False, ""),
        ("GPT-6.2-Sol · fast mode", "Codex CLI · medium effort", 152, "cloud", "2:32", False, ""),
        ("GPT-6.2-Astra", "Codex CLI · medium effort", 156, "cloud", "2:36", False, ""),
        ("Claude Fable 5.2", "Claude Code · medium effort", 159, "cloud", "2:39", False, ""),
        ("Claude Opus 5.5", "Claude Code · medium effort", 167, "cloud", "2:47", False, ""),
        ("GPT-6.2-Sol", "Codex CLI · medium effort", 220, "cloud", "3:40", False, ""),
        ("ThinkingCap Qwen4-35B-A3B", "OpenCode + LM Studio · high effort", 497, "local", "8:17", False, "· months mislabeled"),
        ("Qwen3.6-35B-A3B", "OpenCode + LM Studio · thinking on", 500, "local", "8:20", False, "· wrong total"),
        ("NemoChonk Nano 95B A7B", "OpenCode + LM Studio · 1M context", 1050, "local", "17:30", False, "· one recipient mislabeled"),
        ("ThinkingCap Qwen3.8-27B", "OpenCode + LM Studio · medium effort", 2076, "local", "34:36", False, ""),
        ("DeepSeek V4.1 Flash 1214", "OpenCode + Sushi · thinking on", 4490, "local", "74:50", False, ""),
    ],
    [0, 900, 1800, 2700, 3600, 4500],
    lambda t: str(t // 60),
    "Minutes",
    "min",
)

hbar(
    "speed",
    "Effective speed during the run",
    "Tokens generated ÷ wall-clock seconds, tool calls and prompt processing included. Higher is better.",
    [
        ("Claude Sonnet 5.5", None, 136, "cloud", "136", False, ""),
        ("Claude Opus 5.5", None, 119, "cloud", "119", False, ""),
        ("Claude Fable 5.2", None, 111, "cloud", "111", False, ""),
        ("GPT-6.2-Sol · fast mode", None, 63, "cloud", "63", False, ""),
        ("GPT-6.2-Astra · fast mode", None, 60, "cloud", "60", False, ""),
        ("ThinkingCap Qwen4-35B-A3B", None, 56, "local", "56", False, ""),
        ("Qwen3.6-35B-A3B", None, 51, "local", "51", False, ""),
        ("GPT-6.2-Sol", None, 45, "cloud", "45", False, ""),
        ("NemoChonk Nano 95B A7B", None, 37.5, "local", "37.5", False, ""),
        ("GPT-6.2-Astra", None, 36, "cloud", "36", False, ""),
        ("DeepSeek V4.1 Flash 1214", None, 20, "local", "20", False, ""),
        ("ThinkingCap Qwen3.8-27B", None, 15, "local", "15", False, ""),
    ],
    [0, 40, 80, 120, 160],
    str,
    "Tokens per second",
    "tok/s",
)

hbar(
    "tokens",
    "Tokens generated to finish the task",
    "Output plus reasoning tokens, from each tool's session log. Fewer means less to wait for.",
    [
        ("GPT-6.2-Astra · fast mode", None, 3766, "cloud", "3.8K", False, ""),
        ("GPT-6.2-Astra", None, 5671, "cloud", "5.7K", False, ""),
        ("GPT-6.2-Sol · fast mode", None, 9583, "cloud", "9.6K", False, ""),
        ("GPT-6.2-Sol", None, 9826, "cloud", "9.8K", False, ""),
        ("Claude Sonnet 5.5", None, 12270, "cloud", "12.3K", False, ""),
        ("Claude Fable 5.2", None, 17647, "cloud", "17.6K", False, ""),
        ("Claude Opus 5.5", None, 19874, "cloud", "19.9K", False, ""),
        ("Qwen3.6-35B-A3B", None, 25455, "local", "25.5K", False, ""),
        ("ThinkingCap Qwen4-35B-A3B", None, 27871, "local", "27.9K", False, ""),
        ("ThinkingCap Qwen3.8-27B", None, 30759, "local", "30.8K", False, ""),
        ("NemoChonk Nano 95B A7B", None, 39390, "local", "39.4K", False, ""),
        ("DeepSeek V4.1 Flash 1214", None, 89821, "local", "89.8K", False, ""),
    ],
    [0, 20000, 40000, 60000, 80000, 100000],
    thousands,
    "Tokens generated",
    "tokens",
)

hbar(
    "hardware",
    "Would other hardware close the gap?",
    "Generation speed. Dashed bars are published short-prompt benchmarks, not my own runs.",
    [
        ("Claude Sonnet 5.5", "cloud API · measured in this run", 136, "cloud", "136", False, ""),
        ("Mac Studio M5 Ultra, 256 GB", "≈314,000 Kč · Qwen 35B-A3B", 145, "est", "≈145", True, ""),
        ("MacBook Pro M5 Max", "clean benchmark · Qwen 35B-A3B", 124, "est", "≈124", True, ""),
        ("NVIDIA DGX Spark", "≈217,000 Kč · Qwen3.6-35B-A3B", 69, "est", "≈69", True, "(≈100 with speculative decoding)"),
        ("MacBook Pro M5 Max, 64 GB", "this benchmark · Qwen3.6-35B-A3B", 57, "local", "57", False, ""),
        ("Mac Studio M5 Ultra, 512 GB", "≈659,000 Kč · GLM-5.3 (744B)", 24, "est", "≈24", True, ""),
        ("MacBook Pro M5 Max, 128 GB", "≈190,000 Kč · GLM-5.3 (744B) from SSD", 2, "est", "≈2", True, ""),
    ],
    [0, 40, 80, 120, 160],
    str,
    "Tokens per second",
    "tok/s",
    [
        "Sources: vsesmart.cz (Macs, Oct 2026), NVIDIA developer forum (Spark, Aug 2026),",
        "llamaperf.com (GLM-5.3, Nov 2026), argodrive and Colibri issues (SSD streaming).",
        "Long agent contexts roughly halve the short-prompt numbers.",
    ],
    {"cloud": "Cloud, measured here", "local": "Local, measured here", "est": "Published elsewhere (approximate)"},
)

hbar(
    "context",
    "Speed drops as the context grows",
    "ThinkingCap Qwen3.8-27B on the same MacBook. 372 agent steps across 15 sessions.",
    [
        ("under 30K tokens", None, 20.1, "local", "20.1", False, ""),
        ("30K to 50K tokens", None, 18.3, "local", "18.3", False, ""),
        ("50K to 70K tokens", None, 18.2, "local", "18.2", False, ""),
        ("70K to 100K tokens", None, 14.6, "local", "14.6", False, ""),
        ("100K to 140K tokens", None, 12.8, "local", "12.8", False, ""),
        ("140K to 200K tokens", None, 10.1, "local", "10.1", False, ""),
    ],
    [0, 5, 10, 15, 20, 25],
    str,
    "Decode speed, tokens per second",
    "tok/s",
    [
        "Rows are the size of the context at each step. From OpenCode's per-step timing.",
        "The last row comes from a single long session.",
    ],
)

hbar(
    "harness",
    "Same model, three harnesses",
    "Tokens generated for the same task. Qwen4 stays wordy wherever it runs.",
    [
        ("GPT-6.2-Astra", "in Codex CLI", 5671, "cloud", "5.7K", False, ""),
        ("GPT-6.2-Sol", "in Codex CLI", 9826, "cloud", "9.8K", False, ""),
        ("Claude Sonnet 5.5", "in Claude Code", 12270, "cloud", "12.3K", False, ""),
        ("Claude Opus 5.5", "in Claude Code", 19874, "cloud", "19.9K", False, ""),
        ("ThinkingCap Qwen4-35B-A3B", "in Codex CLI", 21338, "local", "21.3K", False, ""),
        ("ThinkingCap Qwen4-35B-A3B", "in OpenCode", 27871, "local", "27.9K", False, ""),
        ("ThinkingCap Qwen4-35B-A3B", "in Claude Code", 36874, "local", "36.9K", False, ""),
    ],
    [0, 10000, 20000, 30000, 40000],
    thousands,
    "Tokens generated",
    "tokens",
    ["Qwen4 in Codex is counted from LM Studio's log; Codex under-reports tokens for local models."],
)

hbar(
    "sonnet_class",
    "Running a Sonnet-class model at home",
    "Generation speed of open models rated near Claude Sonnet. Dashed bars are published figures, not my runs.",
    [
        ("Claude Sonnet 5.5", "cloud API · measured in this run", 136, "cloud", "136", False, ""),
        ("GPU server, 8× NVIDIA B300", "≈11.7M Kč · Kimi K3.1 Pro (2.8T)", 101, "est", "≈100", True, "(vendor tests: up to ≈250)"),
        ("Mac Studio M5 Ultra, 512 GB", "≈659,000 Kč · GLM-5.3 (744B)", 24, "est", "≈24", True, ""),
        ("4× Mac Studio M5 Ultra, 512 GB", "≈2.6M Kč · Kimi K3.1 Pro (2.8T)", 3, "est", "≈3", True, ""),
        ("MacBook Pro M5 Max, 128 GB", "≈190,000 Kč · GLM-5.3 (744B) from SSD", 2, "est", "≈2", True, ""),
    ],
    [0, 40, 80, 120, 160],
    str,
    "Tokens per second",
    "tok/s",
    [
        "Intelligence index: Sonnet 5.5 scores 31 at medium effort and 41 at high, GLM-5.3 scores 32, Kimi K3.1 Pro 46.",
        "Sources: Spheron (server, one user), llamaperf.com, heretik.io, argodrive (Nov 2026).",
        "Mac figures are 4-bit builds, which can score lower than the index shown.",
    ],
    {"cloud": "Cloud, measured here", "est": "Published elsewhere (approximate)"},
)

hbar(
    "qwen4_tuning",
    "How long did Qwen4 take on the same MacBook?",
    "Full OpenCode sessions, including tool calls and checks. All runs used high effort except the last.",
    [
        ("GGUF · baseline", None, 497, "local", "8:17", False, ""),
        ("MLX", None, 601, "local", "10:01", False, ""),
        ("MLX · repeat", None, 669, "local", "11:09", False, ""),
        ("oMLX", None, 637, "local", "10:37", False, ""),
        ("oMLX + MTP", None, 415, "local", "6:55", False, ""),
        ("oMLX + MTP · low effort", None, 202, "local", "3:22", False, ""),
    ],
    [0, 120, 240, 360, 480, 600, 720],
    lambda t: str(t // 60),
    "Minutes",
    "",
)
