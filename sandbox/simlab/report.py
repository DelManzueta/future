from html import escape
from pathlib import Path

def save_report(folder,result):
    m=result["metrics"]; cfg=result["config"]
    def e(value):return escape(str(value))
    def percent(value):return "—" if value is None else f"{value:+.2f}%"
    rows="".join(f"<tr><td>{e(k.replace('_',' '))}</td><td>{e(v)}</td></tr>" for k,v in m.items() if not isinstance(v,dict))
    chart=""
    curve=result["curve"]
    if curve:
        low=min(r[k] for r in curve for k in ("equity","benchmark"));high=max(r[k] for r in curve for k in ("equity","benchmark"))
        span=max(1,high-low)
        def line(key):return " ".join(f"{20+i*860/max(1,len(curve)-1):.1f},{220-(r[key]-low)*190/span:.1f}" for i,r in enumerate(curve))
        chart=f'<svg viewBox="0 0 900 250" role="img" aria-label="Equity curve: green policy, blue benchmark"><polyline points="{line("benchmark")}" fill="none" stroke="#67a5ff" stroke-width="2"/><polyline points="{line("equity")}" fill="none" stroke="#55d6b1" stroke-width="3"/><text x="20" y="245" fill="#c4ccd9">{e(curve[0]["timestamp"][:10])} · ${low:,.0f}–${high:,.0f} · {e(curve[-1]["timestamp"][:10])}</text></svg>'
    decisions="".join(f'<tr><td>{e(d["as_of"][:10])}</td><td>{e(d["error"] or (d["proposal"] or {}).get("thesis","Research only"))}</td><td>{e((d["risk"] or {}).get("status","—"))}</td></tr>' for d in result["decisions"])
    review=result["review"] or {"findings":"Reviewer unavailable; inspect the error log.","next_experiments":""}
    html=f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Sandbox run · {e(cfg['label'])}</title>
<style>body{{font:16px/1.6 system-ui;background:#101724;color:#edf3ff;max-width:1100px;margin:40px auto;padding:0 24px}}h1{{font-size:34px}}small,p{{color:#b9c6d9}}.cards{{display:flex;gap:16px;flex-wrap:wrap}}.card{{background:#1c283b;padding:20px;border-radius:14px;min-width:200px}}strong{{display:block;font-size:28px}}table{{width:100%;border-collapse:collapse}}td,th{{text-align:left;padding:10px;border-bottom:1px solid #354257}}svg{{width:100%;margin:24px 0}}code{{overflow-wrap:anywhere}}</style>
<small>AGENT SANDBOX / SAVED EXPERIMENT</small><h1>{e(cfg['label'])}</h1>
<p>{e(m['data_kind'].upper())} DATA · {e(m['source'])} · {e(m['split'])} partition · Trading add-on {'enabled' if cfg['trading_enabled'] else 'disabled'}</p>
<div class="cards"><div class="card">Policy return<strong>{percent(m['return_pct'])}</strong></div><div class="card">Buy-and-hold benchmark<strong>{percent(m['benchmark_return_pct'])}</strong></div><div class="card">Agent errors<strong>{m['errors']}</strong></div></div>{chart}
<p>Green: policy · Blue: benchmark. Returns include configured simulated fees and slippage. Open positions are marked to the last close. Synthetic results test software behavior; they do not establish profitability.</p>
<h2>Review</h2><p>{e(review['findings'])}</p><p>{e(review['next_experiments'])}</p>
<h2>Measurements</h2><table>{rows}</table><h2>Decisions</h2><table><tr><th>As of</th><th>Thesis or error</th><th>Risk check</th></tr>{decisions}</table>
<h2>Reproducibility</h2><p>Run <code>{e(result['manifest']['run_id'])}</code><br>Data SHA-256 <code>{e(result['manifest']['dataset_sha256'])}</code><br>Code SHA-256 <code>{e(result['manifest']['code_sha256'])}</code></p>
<p>Full inputs, research, decisions, orders, fills, daily reviews and model usage are in result.json and the frozen run files beside this report.</p></html>'''
    Path(folder,"report.html").write_text(html,encoding="utf-8")
