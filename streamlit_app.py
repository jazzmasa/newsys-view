# LambdaRank Trade（旧名 新システム v1）・毎週の指示を見るだけのアプリ（Streamlit）。2026-12-21 GT の決定で名前を変えた。
# 中身（売買の計算）は非公開のリポジトリ jazzmasa/range-system にあり、ここには表示のプログラムしか置かない。
# 指示のデータは、その非公開のリポジトリの reports/newsys_v1/latest.json を、読むだけの鍵で取りに行く。
# Streamlit の Secrets に入れるもの:
#   newsys_key   = "合言葉"                （アドレスの末尾 ?k=合言葉 と同じなら、そのまま開く）
#   github_token = "github_pat_..."         （jazzmasa/range-system の Contents を読むだけの鍵）
import datetime as dt, hashlib, hmac, json, zoneinfo
import requests, streamlit as st
from streamlit_js_eval import streamlit_js_eval

st.set_page_config(page_title="LambdaRank Trade", page_icon="📈", layout="centered")
REPO, PATH, BRANCH = "jazzmasa/range-system", "reports/newsys_v1/latest.json", "main"
JST = zoneinfo.ZoneInfo("Asia/Tokyo")


def _sec(name: str) -> str:
    try:
        return str(st.secrets.get(name, ""))
    except Exception:  # Secrets が1つも無いとき
        return ""


def _ok(given: str) -> bool:
    want = _sec("newsys_key")
    return bool(want) and hmac.compare_digest(str(given or ""), want)


# 合言葉を一度通ったら、この iPhone（このブラウザ）では次から聞かない（2026-12-20 追加・同日作り直し）。
# Streamlit Community Cloud はサーバーに届くクッキーを消すため、印は iPhone の中（localStorage）に置き、iPhone の中で読んでアプリに渡す。
# アドレスの ?k= も、Streamlit の外枠に付いたまま中のアプリに届かないことがあるので、iPhone の中で外枠のアドレスから読む。
# 印は合言葉そのものではなく、その指紋（SHA-256）。Safari はページが書いた印を7日使わないと消すので、開くたびに書き直す。
CK = "nv_ok"
JS_READ = ("JSON.stringify({m: localStorage.getItem('nv_ok') || '', q: (function(){try{return window.top.location.search || ''}"
           "catch(e){return ''}})() + '&' + (window.location.search || '')})")


def _mark() -> str:
    want = _sec("newsys_key")
    return hashlib.sha256(("newsys-view:" + want).encode()).hexdigest() if want else ""


def _client():
    """iPhone の中の印とアドレスを読む。読み込み中は None。"""
    raw = streamlit_js_eval(js_expressions=JS_READ, key="nv_read")
    if raw is None:
        return None
    try:
        d = json.loads(raw)
    except Exception:
        return {"m": "", "k": ""}
    import urllib.parse as up
    k = ""
    for part in str(d.get("q", "")).replace("?", "&").split("&"):
        if part.startswith("k="):
            k = up.unquote_plus(part[2:])
    return {"m": str(d.get("m", "")), "k": k}


def _write_mark():
    m = _mark()
    if m:
        streamlit_js_eval(js_expressions=f"localStorage.setItem('{CK}', '{m}'); 'ok'", key="nv_write")


def gate() -> bool:
    if st.session_state.get("ok"):
        return True
    if _ok(st.query_params.get("k", "")):
        st.session_state["ok"] = True
        return True
    c = _client()
    if c is None:
        st.caption("読み込み中…")
        return False
    m = _mark()
    if _ok(c["k"]) or (m and hmac.compare_digest(c["m"], m)):
        st.session_state["ok"] = True
        st.rerun()
    st.markdown("### LambdaRank Trade")
    pw = st.text_input("合言葉", type="password")
    if pw:
        if _ok(pw):
            st.session_state["ok"] = True
            st.rerun()
        st.error("合言葉が違います。")
    return False


@st.cache_data(ttl=600, show_spinner=False)
def load():
    tok = _sec("github_token")
    if not tok:
        return None, "読むための鍵（github_token）が Secrets に入っていません。"
    r = requests.get(f"https://api.github.com/repos/{REPO}/contents/{PATH}", params={"ref": BRANCH}, timeout=20,
                     headers={"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github.raw+json"})
    if r.status_code == 404:
        return None, "まだ最初の計算が済んでいません。毎週土曜の日本時間 12:17 ごろに自動で計算し、ここに出します。"
    if r.status_code != 200:
        return None, f"指示を読めませんでした（GitHub の返事 {r.status_code}）。鍵の期限切れなら、作り直して Secrets に入れ直してください。"
    try:
        return json.loads(r.text), None
    except Exception as e:
        return None, f"指示のファイルを読めませんでした（{type(e).__name__}）。次の毎週の実行で作り直されます。"


def jd(s: str) -> str:
    try:
        d = dt.date.fromisoformat(s)
        return f"{d.month}月{d.day}日（{'月火水木金土日'[d.weekday()]}）"
    except Exception:
        return str(s)


def box(bg: str, fg: str, title: str, body: str) -> str:
    return (f'<div style="background:{bg};border-radius:10px;padding:12px 14px;margin:0 0 12px;color:#1f1f1f">'
            f'<div style="font-weight:600;color:{fg};margin-bottom:6px">{title}</div>{body}</div>')


def usd(x: float) -> str:
    return f"{x:,.0f}ドル"


def main():
    if not gate():
        return
    _write_mark()
    d, err = load()
    st.caption("LambdaRank Trade・毎週の指示")
    if err:
        st.info(err)
        return
    pk = d.get("今週買う") or []
    due = d.get("この先5営業日に売る回") or []
    pos = d.get("持っている回（今週買う分を含む）") or []
    bd = pk[0]["買う日"] if pk else "?"
    today = dt.datetime.now(JST).date().isoformat()
    if d.get("見本"):
        st.markdown(box("#E6F1FB", "#0C447C", "見本", d["見本"]), unsafe_allow_html=True)
    # 2026-12-20 GT の決定：検証は 12/21〜1/25 に買う6週分を売り切るまで（実際には買わない）。本格運用は 3/1 の寄りで買う回から。
    if bd != "?" and bd < "2027-02-01":
        st.markdown(box("#FAEEDA", "#633806", "試し運用中（実際には買いません）",
                        "指示どおりに売買したとしての成績を、下の「試し運用の成績」に記録しています（12月21日〜1月25日に買う6週分）。本格運用は3月1日（月）の寄りで買う回からです。"),
                    unsafe_allow_html=True)
    elif bd != "?" and bd < "2027-03-01":
        st.markdown(box("#FAEEDA", "#633806", "この週は買いません",
                        "試し運用の買いは1月25日の回で終わり、売り切るのを待っています（最後の売りは2月24日）。本格運用は3月1日（月）の寄りで買う回からです。"),
                    unsafe_allow_html=True)
    st.markdown(f"### {jd(bd)}の寄りで注文")
    st.caption(f"判定：{jd(d.get('判定に使った日（金曜の引け）', '?'))}の引け・約{d.get('順位をつけた銘柄の数', '?')}銘柄から")
    if pk and bd < today and not d.get("見本"):
        st.markdown(box("#FCEBEB", "#791F1F", "この指示の買う日は過ぎています", "次の指示は土曜の自動実行で出ます。"), unsafe_allow_html=True)
    # 2026-12-20 GT の指摘「ドル建てでやってんのに日本円ででていてわかりずらい」「1-5は均等に買うのか…わからない」：資金をドルで入れ、5銘柄が同じ金額であることを書く。
    cap = st.number_input("資金（ドル）", min_value=0, value=125000, step=1000)
    each = cap / 20
    rows = "".join(f'<tr><td style="padding:4px 0">{x["銘柄"]}</td><td>{usd(each)}</td><td style="text-align:right">{jd(x["売る日"])}</td></tr>' for x in pk)
    tbl = ('<table style="width:100%;border-collapse:collapse;font-size:15px">'
           '<tr style="color:#3B6D11;font-size:13px"><td>銘柄</td><td>金額</td><td style="text-align:right">売る日（寄り）</td></tr>' + rows + "</table>"
           f'<div style="font-size:13px;margin-top:6px">{len(pk)}銘柄とも同じ金額（1銘柄＝資金の20分の1）。順位で金額は変えません。</div>')
    st.markdown(box("#EAF3DE", "#27500A", f"買う（成行・寄り）{len(pk)}銘柄を均等に・各 {usd(each)}", tbl), unsafe_allow_html=True)
    sell = "<br>".join(f'{x["銘柄"]}：{jd(x["売る日"])}（{jd(x["買う日"])}に買った回）' for x in due) or "なし（始めて5週目から毎週5つ出る）"
    st.markdown(box("#FAEEDA", "#633806", "今週売る（成行・寄り）", sell), unsafe_allow_html=True)
    gp = {}
    for x in pos:
        gp.setdefault(x["売る日"], []).append(x["銘柄"])
    st.markdown(f"**持っている回：{len(pos)} / 最大20**")
    for k, v in sorted(gp.items()):
        st.markdown(f"{'・'.join(v)} → {jd(k)}に売る")
    v = (d.get("検証（前進検証・1回ごと）") or {}).get("全期間")
    if v:
        st.markdown(f"**これまでの検証（2016〜・{v['件数']:,}回）**")
        st.markdown(f"勝率{v['勝率pct']}%・1回平均{v['1回平均pct']:+}%（手数料込み）・最悪の1回{v['最悪pct']}%")
    pt = d.get("試し運用")
    if pt:
        sm = pt.get("まとめ") or {}
        st.markdown("---")
        st.markdown(f"**試し運用の成績**（{jd(sm.get('始まり（判定日）', ''))}判定の回から・資金{sm.get('資金ドル', 0):,.0f}ドル・1回{sm.get('1回の金額ドル', 0):,.0f}ドル・手数料込み）")
        tot = sm.get("合計ドル", 0.0)
        col = "#27500A" if tot >= 0 else "#791F1F"
        st.markdown(box("#F1EFE8" if tot >= 0 else "#FCEBEB", col, f"合計 {tot:+,.0f}ドル（資金の {sm.get('合計pct（資金に対して）', 0):+.2f}%）",
                        f"売った回：{sm.get('売った回', 0)}回（勝ち{sm.get('勝ち', 0)}・負け{sm.get('負け', 0)}）{sm.get('売った回の損益ドル', 0):+,.0f}ドル<br>"
                        f"持っている回：{sm.get('持っている回', 0)}回 含み{sm.get('含み損益ドル', 0):+,.0f}ドル（{jd(sm.get('値の最後の日', ''))}の終値で計算）"),
                    unsafe_allow_html=True)
        trs = ""
        for r in pt.get("回") or []:
            stt = r.get("状態", "")
            pl = f"{r['損益率pct']:+.2f}%（{r['損益ドル']:+,.0f}ドル）" if "損益率pct" in r else "—"
            trs += (f'<tr><td style="padding:3px 0">{r["銘柄"]}</td><td>{jd(r["買う日"])[:-3]}</td>'
                    f'<td>{stt}</td><td style="text-align:right">{pl}</td></tr>')
        st.markdown('<table style="width:100%;border-collapse:collapse;font-size:13px">'
                    '<tr style="color:#5F5E5A"><td>銘柄</td><td>買った日</td><td>状態</td><td style="text-align:right">損益</td></tr>'
                    + trs + "</table>", unsafe_allow_html=True)
    rf = d.get("試し運用（参考・登録銘柄だけ）")
    if pt and rf:
        a_, b_ = (pt.get("まとめ") or {}), (rf.get("まとめ") or {})
        done_ = a_.get("売り切り") and b_.get("売り切り")
        st.markdown(box("#F1EFE8", "#444441", "比較（参考）" + ("：売り切り後の結果" if done_ else "：途中経過"),
                        f"本番（S&P500＋登録銘柄の上位5）：{a_.get('合計ドル', 0):+,.0f}ドル（{a_.get('合計pct（資金に対して）', 0):+.2f}%）"
                        f"・売った{a_.get('売った回', 0)}回 勝ち{a_.get('勝ち', 0)}<br>"
                        f"登録銘柄だけの上位5：{b_.get('合計ドル', 0):+,.0f}ドル（{b_.get('合計pct（資金に対して）', 0):+.2f}%）"
                        f"・売った{b_.get('売った回', 0)}回 勝ち{b_.get('勝ち', 0)}"),
                    unsafe_allow_html=True)
        with st.expander("登録銘柄だけの上位5（参考）の回ごとの損益"):
            for r in rf.get("回") or []:
                pl = f"{r['損益率pct']:+.2f}%（{r['損益ドル']:+,.0f}ドル）" if "損益率pct" in r else "—"
                st.write(f"{r['銘柄']}　{jd(r['買う日'])}買い　{r.get('状態', '')}　{pl}")
    with st.expander("順位（上位30）"):
        st.write(" → ".join(o["銘柄"] for o in (d.get("順位（上位30）") or [])))
    st.caption(f"読み込み：{dt.datetime.now(JST).strftime('%Y-%m-%d %H:%M')} JST（10分ごとに読み直し）")


main()
