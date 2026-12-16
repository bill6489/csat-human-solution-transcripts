#!/usr/bin/env python3
"""그림 명세(JSON) → 고해상도 SVG(+검수용 PNG). 수식은 화이트리스트 AST로만 계산하며 임의 코드를 실행하지 않는다.
사용: render_figure.py spec.json out.svg [out.png]
모든 좌표/수식은 문자열 수식(예: "sqrt(3)/2", "x**3-3*x"). 함수: sin cos tan sqrt exp log(자연로그) log2 abs floor ceil sign min max where"""
import ast, json, operator as op, pathlib, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
for f in [pathlib.Path.home() / ".local/share/fonts/NotoSansCJKkr-Regular.otf", pathlib.Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc")]:
    if f.exists():
        fm.fontManager.addfont(str(f)); plt.rcParams["font.family"] = fm.FontProperties(fname=str(f)).get_name(); break
plt.rcParams.update({"svg.fonttype": "path", "svg.hashsalt": "csat", "axes.unicode_minus": False, "mathtext.fontset": "cm"})
BIN = {ast.Add: op.add, ast.Sub: op.sub, ast.Mult: op.mul, ast.Div: op.truediv, ast.Pow: op.pow, ast.Mod: op.mod}
CMP = {ast.Lt: op.lt, ast.LtE: op.le, ast.Gt: op.gt, ast.GtE: op.ge, ast.Eq: op.eq}
FN = {"sin": np.sin, "cos": np.cos, "tan": np.tan, "sqrt": np.sqrt, "exp": np.exp, "log": np.log, "ln": np.log, "log2": np.log2,
      "log10": np.log10, "abs": np.abs, "floor": np.floor, "ceil": np.ceil, "sign": np.sign, "min": np.minimum, "max": np.maximum, "where": np.where}
COLORS = ["#1f4e9c", "#c0392b", "#1e8449", "#7d3c98", "#d35400", "#444444"]

def ev(s, **v):
    v = {"pi": np.pi, "e": np.e, **v}
    def g(n):
        if isinstance(n, ast.Expression): return g(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)): return float(n.value)
        if isinstance(n, ast.Name) and n.id in v: return v[n.id]
        if isinstance(n, ast.BinOp) and type(n.op) in BIN: return BIN[type(n.op)](g(n.left), g(n.right))
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)): return -g(n.operand) if isinstance(n.op, ast.USub) else g(n.operand)
        if isinstance(n, ast.Compare) and len(n.ops) == 1 and type(n.ops[0]) in CMP: return CMP[type(n.ops[0])](g(n.left), g(n.comparators[0]))
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in FN and not n.keywords: return FN[n.func.id](*map(g, n.args))
        raise ValueError(f"허용되지 않은 수식: {s!r}")
    return g(ast.parse(str(s).replace("^", "**"), mode="eval"))

def pt(p): return float(ev(p[0])), float(ev(p[1]))

def draw(ax, P):
    xl, yl = pt(P["xlim"]), pt(P["ylim"])
    ax.set_xlim(*xl); ax.set_ylim(*yl)
    if P.get("equal"): ax.set_aspect("equal")
    for s in ax.spines.values(): s.set_visible(False)
    ax.set_xticks([]); ax.set_yticks([])
    if P.get("axes", True):
        kw = dict(arrowprops=dict(arrowstyle="-|>", color="#222", lw=1), annotation_clip=False, zorder=1)
        y0 = min(max(0, yl[0]), yl[1]); x0 = min(max(0, xl[0]), xl[1])
        ax.annotate("", (xl[1], y0), (xl[0], y0), **kw); ax.annotate("", (x0, yl[1]), (x0, yl[0]), **kw)
        ax.annotate("$x$", (xl[1], y0), (4, -4), textcoords="offset points", va="top"); ax.annotate("$y$", (x0, yl[1]), (5, 0), textcoords="offset points", va="top")
        for t in P.get("xticks", []):
            a = float(ev(t["at"])); ax.plot([a], [y0], "|", color="#222", ms=7); ax.annotate(t["label"], (a, y0), (0, -7), textcoords="offset points", ha="center", va="top", fontsize=11)
        for t in P.get("yticks", []):
            a = float(ev(t["at"])); ax.plot([x0], [a], "_", color="#222", ms=7); ax.annotate(t["label"], (x0, a), (-7, 0), textcoords="offset points", ha="right", va="center", fontsize=11)
    for E in P["elements"]:
        T = E["type"]; c = COLORS[int(E.get("color", 0)) % len(COLORS)]
        ls = {"dashed": "--", "dotted": ":"}.get(E.get("style"), "-"); lw = 1.3 if ls != "-" else 2
        if T == "curve":
            a, b = pt(E["domain"]); x = np.linspace(a, b, 1600)
            with np.errstate(all="ignore"): y = np.broadcast_to(np.asarray(ev(E["expr"], x=x), float), x.shape).copy()
            y[~np.isfinite(y) | (np.abs(y) > 50 * (yl[1] - yl[0]) + abs(yl[0]) + abs(yl[1]))] = np.nan
            j = np.abs(np.diff(y)) > 0.35 * (yl[1] - yl[0]); y[1:][j] = np.nan   # 불연속 연결선 제거
            ax.plot(x, y, ls, color=c, lw=lw, zorder=3)
        elif T == "param":
            a, b = pt(E["domain"]); t = np.linspace(a, b, 1200); ax.plot(ev(E["x"], t=t) + 0 * t, ev(E["y"], t=t) + 0 * t, ls, color=c, lw=lw, zorder=3)
        elif T == "segment":
            (a, b), (d, e) = pt(E["from"]), pt(E["to"])
            if E.get("arrow"): ax.annotate("", (d, e), (a, b), arrowprops=dict(arrowstyle="->", color=c, lw=1.5, ls=ls), zorder=4)
            else: ax.plot([a, d], [b, e], ls, color=c, lw=lw, zorder=3)
        elif T == "hline": ax.axhline(float(ev(E["at"])), ls=ls, color=c, lw=lw, zorder=2)
        elif T == "vline": ax.axvline(float(ev(E["at"])), ls=ls, color=c, lw=lw, zorder=2)
        elif T == "point": ax.plot(*[[z] for z in pt(E["at"] if isinstance(E["at"], list) else E["from"])], "o", ms=6.5, mec=c, mew=1.6, mfc=c if E.get("filled", True) else "white", zorder=6)
        elif T == "polygon": ax.fill(*zip(*[pt(p) for p in E["points"]]), color=c, alpha=.18 if E.get("filled", True) else 0, lw=0, zorder=2); ax.plot(*zip(*[pt(p) for p in E["points"] + E["points"][:1]]), ls, color=c, lw=lw, zorder=3)
        elif T == "fill":
            a, b = pt(E["domain"]); x = np.linspace(a, b, 600); ax.fill_between(x, ev(E["expr"], x=x) + 0 * x, ev(E.get("expr2") or "0", x=x) + 0 * x, color=c, alpha=.2, lw=0, zorder=2)
        elif T == "circle":
            t = np.linspace(0, 2 * np.pi, 500); (a, b), r = pt(E["center"]), float(ev(E["r"])); ax.plot(a + r * np.cos(t), b + r * np.sin(t), ls, color=c, lw=lw, zorder=3)
        elif T == "arc":
            s, f = np.deg2rad(pt(E["domain"])); t = np.linspace(s, f, 200); (a, b), r = pt(E["center"]), float(ev(E["r"])); ax.plot(a + r * np.cos(t), b + r * np.sin(t), ls, color=c, lw=lw, zorder=3)
        elif T == "text":
            o = tuple(float(z) for z in E.get("offset") or (0, 0)); call = bool(E.get("callout"))
            ax.annotate(E["text"], pt(E["at"]), o, textcoords="offset points", fontsize=11, color=c, zorder=8, ha="center" if abs(o[0]) < 4 else ("left" if o[0] > 0 else "right"), va="center",
                        bbox=dict(boxstyle="round,pad=.25", fc="white", ec=c if call else "none", alpha=.9, lw=.8), arrowprops=dict(arrowstyle="->", color=c, lw=1) if call else None)
        else: raise ValueError(f"알 수 없는 요소: {T}")
    if P.get("title"): ax.set_title(P["title"], fontsize=12.5)

def render(spec, svg, png=None):
    ps = spec["panels"]; n = len(ps); cols = min(n, 2); rows = -(-n // cols)
    fig, axs = plt.subplots(rows, cols, figsize=(7.2 * cols, 5.6 * rows), squeeze=False)
    for a in axs.flat[n:]: a.axis("off")
    for a, p in zip(axs.flat, ps): draw(a, p)
    if spec.get("title"): fig.suptitle(spec["title"], fontsize=14)
    fig.tight_layout(pad=1.6)
    fig.savefig(svg, metadata={"Date": None}, bbox_inches="tight")
    if png: fig.savefig(png, dpi=95, bbox_inches="tight")
    plt.close(fig)

if __name__ == "__main__":
    render(json.load(open(sys.argv[1])), *sys.argv[2:4])
