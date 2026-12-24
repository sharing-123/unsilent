"""Draws the small SVG figures in the README from docs/evidence.json and docs/ci.json."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
evidence = json.loads((ROOT / "docs" / "evidence.json").read_text(encoding="utf8"))
ci = json.loads((ROOT / "docs" / "ci.json").read_text(encoding="utf8"))
GOLD, MINT, LOST, IVORY, MUTED, INK = "#e9c583", "#8fb2ff", "#ff6478", "#f7f2e8", "#a8afc4", "#0b1126"
SANS, SERIF = "Segoe UI,Helvetica,Arial,sans-serif", "Georgia,serif"


def save(name, height, label, body, style=""):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="{height}" viewBox="0 0 1200 {height}" role="img" aria-label="{label}">'
           f"<style>{style}@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>{body}</svg>\n")
    (ROOT / "assets" / name).write_text(svg, encoding="utf8", newline="\n")


cards = [(str(len(evidence["rules"])), "silent defaults surfaced", GOLD),
         (f"{evidence['exact']}/{len(evidence['merges'])}", "merge sizes predicted exactly", MINT),
         (f"{ci['tests'] * len(ci['environments']):,}", "test runs, none failing", GOLD),
         ("0", "dependencies", MINT)]
body = ""
for i, (value, label, color) in enumerate(cards):
    x = 6 + i * 299
    body += (f'<g class="c" style="animation-delay:{i * 0.2:.1f}s"><rect x="{x}" y="8" width="291" height="172" rx="16" fill="{INK}" stroke="#3a3a4e"/>'
             f'<rect x="{x + 28}" y="8" width="60" height="3" fill="{color}"><animate attributeName="width" values="40;235;40" dur="6s" begin="{i * 0.6:.1f}s" repeatCount="indefinite"/></rect>'
             f'<text x="{x + 145}" y="102" text-anchor="middle" font-family="{SERIF}" font-size="58" fill="{color}">{value}</text>'
             f'<text x="{x + 145}" y="144" text-anchor="middle" font-family="{SANS}" font-size="17" fill="{MUTED}">{label}</text></g>')
save("stats.svg", 190, "; ".join(f"{v} {l}" for v, l, _ in cards), body,
     ".c{animation:r 1.1s ease both}@keyframes r{from{opacity:0;transform:translateY(22px)}to{opacity:1;transform:none}}")

save("divider.svg", 22, "", f'<defs><linearGradient id="g"><stop offset="0" stop-color="{GOLD}" stop-opacity="0"/><stop offset=".5" stop-color="{GOLD}"/><stop offset="1" stop-color="{GOLD}" stop-opacity="0"/></linearGradient></defs>'
     f'<rect y="10.5" width="1200" height="1" fill="url(#g)"/><path d="M600 4l7 7-7 7-7-7z" fill="{GOLD}"/><circle cy="11" r="3" fill="{IVORY}"><animate attributeName="cx" values="120;1080;120" dur="10s" repeatCount="indefinite"/></circle>')

most, body = max(c["on"] for c in evidence["cost"]), ""
for i, c in enumerate(evidence["cost"]):
    y = 92 + i * 84
    body += f'<text x="60" y="{y + 24}" font-family="{SANS}" font-size="20" fill="{IVORY}">{c["name"]}</text>'
    for k, (key, color) in enumerate((("off", "#4a5f9e"), ("on", GOLD))):
        w = max(3, c[key] / most * 760)
        body += (f'<rect x="310" y="{y + k * 25}" width="{w:.0f}" height="19" rx="3" fill="{color}"/>'
                 f'<text x="{310 + w + 12:.0f}" y="{y + 15 + k * 25}" font-family="{SANS}" font-size="16" fill="{IVORY if k else MUTED}">{c[key]:.0f} ms</text>')
legend = "".join(f'<rect x="{x}" y="42" width="14" height="14" rx="3" fill="{f}"/><text x="{x + 24}" y="55" font-family="{SANS}" font-size="17" fill="{MUTED}">{t}</text>' for x, f, t in ((310, "#4a5f9e", "without unsilent"), (490, GOLD, "with unsilent")))
save("cost.svg", 440, "Time with and without unsilent", f'<rect x="1" y="1" width="1198" height="438" rx="16" fill="{INK}" stroke="#3a3a4e"/>{legend}{body}')
