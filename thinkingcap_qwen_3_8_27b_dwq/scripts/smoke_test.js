// Smoke test: run the report's inline script against a minimal DOM stub.
// Catches syntax errors and obvious runtime errors (null lookups, typos).
const fs = require("fs");
const path = require("path");

const html = fs.readFileSync(path.join(__dirname, "..", "report.html"), "utf8");
const m = html.match(/<script>([\s\S]*?)<\/script>/);
if (!m) { console.error("FAIL: no inline script found"); process.exit(1); }

function makeEl(id) {
  return {
    id,
    innerHTML: "",
    style: {},
    dataset: {},
    classList: { add() {}, remove() {} },
    querySelectorAll: () => [],
    addEventListener() {},
    getBoundingClientRect: () => ({ width: 10, height: 10 }),
  };
}

const els = {};
global.document = {
  getElementById: (id) => (els[id] ||= makeEl(id)),
  querySelector: (sel) => {
    const id = sel.replace(/[#.]/g, "_");
    return (els[sel] ||= makeEl(id));
  },
  querySelectorAll: () => [],
};
global.window = { innerWidth: 1200, innerHeight: 800 };

try {
  eval(m[1]);
} catch (e) {
  console.error("FAIL: runtime error:", e.message);
  process.exit(1);
}

// Basic content assertions on what the script rendered.
// tbody content is set via querySelector("#id tbody") -> stub key includes the selector
const checks = [
  ["stat-cards", /Celkové výdaje/],
  ["bar-chart", /<svg/],
  ["donut-wrap", /<path/],
  ["#cat-table tbody", /Hypotéka/],
  ["matrix-table", /<tfoot>/],
  ["#persons-table tbody", /NOVÁK JANA/],
  ["#unknown-table tbody", /17\.02\.2026/],
];
let ok = true;
for (const [id, re] of checks) {
  const el = els[id];
  if (!el || !re.test(el.innerHTML)) {
    console.error(`FAIL: #${id} missing expected content (${re})`);
    ok = false;
  }
}

// Verify the grand total appears and matrix totals row exists.
if (!/585\s?410,53/.test(els["stat-cards"].innerHTML)) {
  console.error("FAIL: grand total not rendered in summary cards");
  ok = false;
}

console.log(ok ? "PASS: script ran, all sections rendered" : "FAIL");
process.exit(ok ? 0 : 1);
