"""同类码第二钉测试（与 test_异类码并存.py 分文件）。

覆盖题眼全链：
- 同类码第二钉红且冲突证独立落库（可按类码过滤、CSV 样张可下载）；
- 真双线程对钉失败闭（一绿一红、冲突证恰一行）；
- 揭证后切开验：只揭证不释持有者仍红，先释再揭再钉才绿；
- 邻口同类码粘贴不串本口水位；
- 半截类码假绿清残函数 test_半截类码清残 单独绿；
- 错码类码冲突落证、枚口核冲突有无、页面徽章与 /api/核证类码 同源禁缓存。
"""
import os
import tempfile
import threading
from pathlib import Path

import pytest

_tmpdir = tempfile.mkdtemp(prefix="jackspine-同类第二钉-")
os.environ["数据目录"] = _tmpdir

from app.db import 连接, 库路径  # noqa: E402
from app import seed  # noqa: E402
from app.modules import 插脊枚举, 类码冲突闸 as 闸  # noqa: E402

夹具名 = "同类码第二钉料.json"


@pytest.fixture(autouse=True)
def _fresh():
    if 库路径.exists():
        库路径.unlink()
    seed.初始化库()
    yield


def _备第二钉现场(c):
    """跑夹具「第二钉」段，返回 (料, ctx, 报告)；口甲已钉 08，口乙第二钉红。"""
    料 = 闸.读料(夹具名)
    ctx, 报告 = 闸.跑步骤(c, 料["第二钉"])
    return 料, ctx, 报告


# 1) 联调收口第一锤：同类码第二钉必须红，且冲突证落库 -------------------------

def test_同类码第二钉红_冲突证落库():
    c = 连接()
    try:
        料, ctx, 报告 = _备第二钉现场(c)

        # 第二钉被拒（红），第一钉绿
        assert len(ctx["红"]) == 1
        assert "类码" in ctx["红"][0]["错"] and "失败闭" in ctx["红"][0]["错"]
        钉果 = [r for r in 报告 if r["作"] == "钉"]
        assert [r["果"] for r in 钉果] == ["绿", "红"]

        # 有效同类钉只剩口甲一枚；口乙只有声明树、没有占位
        有效 = c.execute(
            "SELECT 口号, 类码 FROM 接口占位 WHERE 态='钉' AND 类码='08'"
        ).fetchall()
        assert [r["口号"] for r in 有效] == ["口甲"]
        乙钉 = c.execute(
            "SELECT COUNT(*) FROM 接口占位 WHERE 口号='口乙' AND 态='钉'"
        ).fetchone()[0]
        assert 乙钉 == 0

        # 冲突证物化只一条路径：独立冲突行，一行，字段齐，可按类码过滤
        行 = 闸.列冲突行(c, "08")
        assert len(行) == 1
        r = 行[0]
        assert r["证型"] == "同类冲突"
        assert r["错码"] == "类码冲突"
        assert r["类码"] == "08"
        assert r["作用域"] == "本宿主"
        assert r["状态"] == "在册"
        assert r["先口号"] == "口甲" and r["后口号"] == "口乙"
        assert r["先占位号"] and r["后结点号"] and r["证号"]
        assert 闸.列冲突行(c, "09") == []

        核 = 闸.核证类码(c, 类码="08")
        assert 核["冲突有无"] is True
        assert len(核["冲突行"]) == 1
        点 = {p["点"]: p for p in 核["核对点"]}
        assert 点["同类码互斥"]["过"] is True   # 实况没有双占
        assert 点["冲突证不缺位"]["过"] is True  # 红钉必有证
        assert 点["冲突证单路"]["过"] is True
        assert 核["全过"] is True
    finally:
        c.close()


# 2) 夹具「切验」段：释持有者 → 揭证 → 同类码重钉绿 ---------------------------

def test_夹具切验_揭证后同类码重钉绿():
    c = 连接()
    try:
        料, ctx, _ = _备第二钉现场(c)
        assert 闸.核证类码(c, 类码="08")["冲突有无"] is True

        ctx2, 报告2 = 闸.跑步骤(c, 料["切验"], ctx=ctx)
        钉果 = [r for r in 报告2 if r["作"] == "钉"]
        assert 钉果[-1]["果"] == "绿"
        # 切验段自身不产生新红（ctx 复用，历史红仍在 ctx['红']）
        assert all(r["果"] != "红" for r in 报告2)

        核 = 闸.核证类码(c, 类码="08")
        assert 核["冲突有无"] is False
        assert 核["冲突行"] == []
        有效 = c.execute(
            "SELECT 口号 FROM 接口占位 WHERE 态='钉' AND 类码='08'"
        ).fetchall()
        assert [r["口号"] for r in 有效] == ["口乙"]
        assert 核["全过"] is True
    finally:
        c.close()


# 3) 只揭证不释持有者，再钉同类码仍必须红（证据不是互斥本身） ------------------

def test_揭证单独不能绕互斥_无戒绿即错():
    c = 连接()
    try:
        _, ctx, _ = _备第二钉现场(c)
        乙结点 = ctx["结点"]["口乙"]

        # 揭掉冲突证，但口甲的有效占位仍在
        assert 闸.揭冲突证(c, 类码="08")["揭掉证"] == 1
        assert 闸.核证类码(c, 类码="08")["冲突有无"] is False

        # 再钉口乙同类码：失败闭，并重新落证——绝不能“无冲突证却绿”
        with pytest.raises(闸.类码冲突异常) as ei:
            插脊枚举.钉占位(c, 乙结点, 0)
        assert ei.value.类码 == "08" and ei.value.证号

        核 = 闸.核证类码(c, 类码="08")
        assert 核["冲突有无"] is True
        assert len(核["冲突行"]) == 1
        有效数 = c.execute(
            "SELECT COUNT(*) FROM 接口占位 WHERE 态='钉' AND 类码='08'"
        ).fetchone()[0]
        assert 有效数 == 1  # 口甲仍是唯一持有者
    finally:
        c.close()


# 4) 真双线程对钉：barrier 齐发，SQLite 写锁串行化，一绿一红失败闭 -----------

def test_双线程对钉真并发失败闭():
    料 = 闸.读料(夹具名)
    对 = 料["对撞"]

    def 备一轮():
        c0 = 连接()
        try:
            闸.初始化(c0)
            插脊枚举.演示清台(c0)
            结点 = {}
            for 棒 in 对["棒"]:
                out = 插脊枚举.插(
                    c0,
                    棒["口号"],
                    厂商=棒.get("厂商", "RaceVid"),
                    产品=棒["产品"],
                    类码=棒["类码"],
                )
                结点[棒["口号"]] = out["结点号"]
            c0.commit()
            return 结点
        finally:
            c0.close()

    for 轮 in range(int(对["轮数"])):
        结点 = 备一轮()
        屏障 = threading.Barrier(2)
        结果: list[dict] = [None, None]

        def 工人(idx: int, 口号: str):
            c = 连接()  # 每线程独立连接（sqlite 连接不跨线程共用）
            try:
                屏障.wait(timeout=15)
                try:
                    out = 插脊枚举.钉占位(
                        c, 结点[口号], int(对["接口序"])
                    )
                    结果[idx] = {"果": "绿", "占位号": out["占位号"], "口号": 口号}
                except 插脊枚举.脊异常 as e:
                    结果[idx] = {"果": "红", "错": str(e), "口号": 口号}
            finally:
                c.close()

        t0 = threading.Thread(target=工人, args=(0, 对["棒"][0]["口号"]), name="对钉甲")
        t1 = threading.Thread(target=工人, args=(1, 对["棒"][1]["口号"]), name="对钉乙")
        t0.start(); t1.start()
        t0.join(timeout=30); t1.join(timeout=30)
        assert not t0.is_alive() and not t1.is_alive(), "对钉线程超时未结束"

        绿 = [r for r in 结果 if r and r["果"] == "绿"]
        红 = [r for r in 结果 if r and r["果"] == "红"]
        assert len(绿) == 1, f"第{轮}轮绿钉数={len(绿)} 结果={结果}"
        assert len(红) == 1, f"第{轮}轮红钉数={len(红)} 结果={结果}"
        assert "类码" in 红[0]["错"]

        c = 连接()
        try:
            有效结点数 = c.execute(
                "SELECT COUNT(DISTINCT 结点号) FROM 接口占位 "
                "WHERE 态='钉' AND 类码='08'"
            ).fetchone()[0]
            证数 = c.execute(
                "SELECT COUNT(*) FROM 类码冲突证 "
                "WHERE 证型='同类冲突' AND 类码='08'"
            ).fetchone()[0]
            assert 有效结点数 == 对["期望"]["有效同类钉"]
            assert 证数 == 对["期望"]["冲突证行"]
            核 = 闸.核证类码(c, 类码="08")
            assert 核["冲突有无"] is True
            assert 核["核对点"][1]["过"] is True  # 同类码互斥
        finally:
            c.close()


# 5) 邻口同类码粘贴：冲突在宿主 scope 裁，水位按口切开不串 --------------------

def test_邻口类码粘贴切开():
    c = 连接()
    try:
        料 = 闸.读料(夹具名)
        ctx, _ = 闸.跑步骤(c, 料["邻口切开"])
        assert len(ctx["红"]) == 1
        assert ctx["红"][0]["口号"] == "口乙"

        核 = 闸.核证类码(c)
        水位 = {w["口号"]: w for w in 核["口水位"]}
        # 口甲已钉 08：本口水位 1
        assert 水位["口甲"]["钉数"] == 1
        assert 水位["口甲"]["类码"] == ["08"]
        # 口乙粘贴了同类码声明且第二钉被切：声明在、有效钉 0，绝不串进口甲/本口水位
        assert 水位["口乙"]["声明类码"] == ["08"]
        assert 水位["口乙"]["钉数"] == 0
        assert 水位["口乙"]["类码"] == []
        # 全局占位列表只有口甲那一枚
        assert [x["口号"] for x in 核["占位列表"]] == ["口甲"]

        # 只核口乙：占位列表为空，且不把口甲的 08 算进来
        核乙 = 闸.核证类码(c, 口号="口乙")
        assert 核乙["占位列表"] == []
        assert all(x["口号"] == "口乙" for x in 核乙["占位列表"])
        点 = {p["点"]: p for p in 核乙["核对点"]}
        assert 点["邻口水位切开"]["过"] is True

        # 冲突证同时记着先口甲、后口乙，证明闸跨口在宿主作用域内互斥
        行 = 闸.列冲突行(c, "08")
        assert len(行) == 1
        assert (行[0]["先口号"], 行[0]["后口号"]) == ("口甲", "口乙")
    finally:
        c.close()


# 6) 半截类码假绿拉起清残：本函数必须能单独绿 ---------------------------------

def test_半截类码清残():
    料 = 闸.读料(夹具名)
    残料 = 料["半截残"]
    c = 连接()
    try:
        闸.初始化(c)
        插脊枚举.演示清台(c)

        # 一枚完好的口甲 08 钉，清残不得误伤
        好 = 插脊枚举.插(c, "口甲", 厂商="Good", 产品="好棒", 类码="08")
        插脊枚举.钉占位(c, 好["结点号"], 0)

        # 空桩时代留下的半截类码假绿残钉：声明 "0"（半截），占位却态='钉'
        坏 = 插脊枚举.插(
            c,
            残料["口号"],
            厂商=残料["厂商"],
            产品=残料["产品"],
            类码=残料["类码"],
        )
        ts = 闸.现在()
        c.execute(
            "INSERT INTO 接口占位(占位号,结点号,口号,接口序,态,类码,幂等键,钉时,释时) "
            "VALUES(?,?,?,?,?,?,?,?,?)",
            (
                残料["残占位号"], 坏["结点号"], 残料["口号"],
                int(残料["残接口序"]), "钉", 残料["类码"], "", ts, "",
            ),
        )
        c.execute(
            "UPDATE 宿主口册 SET 态='忙', 更新时=? WHERE 口号=?",
            (ts, 残料["口号"]),
        )
        c.commit()

        核前 = 闸.核证类码(c)
        点前 = {p["点"]: p for p in 核前["核对点"]}
        assert 点前["类码声明完整"]["过"] is False
        残项 = [x for x in 核前["占位列表"] if x["占位号"] == 残料["残占位号"]]
        assert len(残项) == 1 and 残项[0]["类码完整"] is False

        # 拉起清残
        报 = 闸.清残半截类码(c)
        assert 报["清掉数"] == 1
        assert 报["清掉"][0]["占位号"] == 残料["残占位号"]
        assert c.execute(
            "SELECT COUNT(*) FROM 接口占位 WHERE 占位号=?",
            (残料["残占位号"],),
        ).fetchone()[0] == 0
        残证 = c.execute(
            "SELECT 证型,状态,错码 FROM 类码冲突证 WHERE 类码='0'"
        ).fetchall()
        assert any(
            r["证型"] == "半截清残" and r["状态"] == "已清"
            and r["错码"] == "半截类码清残"
            for r in 残证
        )
        # 半截声明树保留，假绿钉清掉后口态回到有树
        assert c.execute(
            "SELECT 态 FROM 宿主口册 WHERE 口号=?", (残料["口号"],)
        ).fetchone()["态"] == "有树"
        # 好钉 untouched
        assert c.execute(
            "SELECT COUNT(*) FROM 接口占位 WHERE 口号='口甲' AND 态='钉'"
        ).fetchone()[0] == 1

        核后 = 闸.核证类码(c)
        assert 核后["全过"] is True
        assert all(p["过"] for p in 核后["核对点"])
        assert not any(x["占位号"] == 残料["残占位号"] for x in 核后["占位列表"])

        # 幂等：再清一次无残
        assert 闸.清残半截类码(c)["清掉数"] == 0

        # 活的半截声明走钉闸同样失败闭，不得假绿，并落半截声明证
        with pytest.raises(闸.半截类码异常):
            插脊枚举.钉占位(c, 坏["结点号"], 0)
        assert c.execute(
            "SELECT COUNT(*) FROM 接口占位 WHERE 结点号=? AND 态='钉'",
            (坏["结点号"],),
        ).fetchone()[0] == 0
        assert c.execute(
            "SELECT COUNT(*) FROM 类码冲突证 WHERE 证型='半截声明'"
        ).fetchone()[0] == 1
    finally:
        c.close()


# 7) 错码（异形写法）类码冲突：规范化后同码即撞，错码词落证 -------------------

def test_错码类码冲突落证():
    c = 连接()
    try:
        插脊枚举.演示清台(c)
        甲 = 插脊枚举.插(c, "口甲", 产品="甲", 类码="08")
        插脊枚举.钉占位(c, 甲["结点号"], 0)
        # 第二根用带空白的同码异形声明，规范化后仍是 08
        乙 = 插脊枚举.插(c, "口乙", 产品="乙", 类码=" 08 ")
        with pytest.raises(闸.类码冲突异常) as ei:
            插脊枚举.钉占位(c, 乙["结点号"], 0)
        assert ei.value.类码 == "08"
        行 = 闸.列冲突行(c, "08")
        assert len(行) == 1
        assert 行[0]["类码"] == "08"
        assert 行[0]["错码"] == "类码冲突"
        assert "功能号" not in 行[0]["原因"]  # 冲突原因只许围绕类码刀口措辞
    finally:
        c.close()


# 8) 枚口核带出冲突有无（每口 + 总览）----------------------------------------

def test_枚口核冲突有无():
    c = 连接()
    try:
        _, ctx, _ = _备第二钉现场(c)
        核 = 插脊枚举.枚口核(c)
        assert 核["类码冲突有无"] is True
        索引 = {r["口号"]: r for r in 核["行"]}
        assert 索引["口甲"]["类码冲突有无"] is True
        assert 索引["口乙"]["类码冲突有无"] is True
        assert 索引["口甲"]["类码冲突证数"] == 1
        assert 索引["口乙"]["类码冲突证数"] == 1
        # 口态与树根/钉中仍同票，底座核对照旧全过
        assert 核["全过"] is True
        assert 索引["口乙"]["核对"] == "过"
    finally:
        c.close()


# 9) 冲突行按类码过滤 + CSV 样张可下载 + 核证独立路径 ------------------------

def test_冲突行按类码过滤与CSV下载():
    from fastapi.testclient import TestClient
    from app.main import app

    c = 连接()
    try:
        _, ctx, _ = _备第二钉现场(c)
        assert len(ctx["红"]) == 1
    finally:
        c.close()

    with TestClient(app) as client:
        r = client.get("/api/类码冲突", params={"类码": "08"})
        assert r.status_code == 200
        rows = r.json()
        assert len(rows) == 1 and rows[0]["类码"] == "08"

        assert client.get("/api/类码冲突", params={"类码": "09"}).json() == []

        d = client.get("/api/类码冲突/导出", params={"类码": "08"})
        assert d.status_code == 200
        assert "text/csv" in d.headers["content-type"]
        assert "attachment" in d.headers["content-disposition"]
        文本 = d.content.decode("utf-8-sig")
        行 = 文本.splitlines()
        assert 行[0].startswith("证号,记时,证型,错码,类码")
        assert "类码冲突" in 文本 and "08" in 文本

        d09 = client.get("/api/类码冲突/导出", params={"类码": "09"})
        assert len(d09.content.decode("utf-8-sig").splitlines()) == 1  # 仅表头

        k = client.get("/api/核证类码", params={"类码": "08"})
        assert k.status_code == 200
        body = k.json()
        for 键 in ("类码", "占位列表", "冲突有无", "核对点"):
            assert 键 in body
        assert body["核证路径"] == "/api/核证类码"
        assert body["冲突有无"] is True


# 10) 页面类码徽章禁缓存，与 /api/核证类码 对拍同源 ---------------------------

def test_类码核证同源_页面徽章禁缓存():
    根 = Path(__file__).resolve().parents[2]  # /workspace
    页目录 = 根 / "frontend" / "src" / "pages"
    描述 = (页目录 / "描述符本.jsx").read_text(encoding="utf-8")
    占位 = (页目录 / "接口占位.jsx").read_text(encoding="utf-8")
    闸页 = (页目录 / "类码闸.jsx").read_text(encoding="utf-8")

    for 源, 名 in ((描述, "描述符本"), (占位, "接口占位"), (闸页, "类码闸")):
        assert "/api/核证类码" in 源, f"{名} 类码徽章未接核证同源端点"
        assert "冲突有无" in 源 and "核对点" in 源
        assert "类码核证同源" in 源  # 对拍名落进页面注释/标记

    # 全前端源码禁止用浏览器缓存/Storage 顶替核证
    for f in (根 / "frontend" / "src").rglob("*"):
        if f.is_file() and f.suffix in (".js", ".jsx", ".css"):
            t = f.read_text(encoding="utf-8")
            assert "localStorage" not in t
            assert "sessionStorage" not in t
            assert "caches." not in t
            assert "serviceWorker" not in t

    from fastapi.testclient import TestClient
    from app.main import app

    with TestClient(app) as client:
        body = client.get("/api/核证类码").json()
    assert body["核证路径"] == "/api/核证类码"
    for 键 in ("类码", "占位列表", "冲突有无", "核对点"):
        assert 键 in body


# 11) 释钉 HTTP 路由对中文占位号必须真匹配（回归：{占位号} 曾被 Starlette 当字面量）

def test_释占位_http中文占位号路由可匹配():
    from fastapi.testclient import TestClient
    from app.main import app

    with TestClient(app) as client:
        assert client.post("/api/演示清台").status_code == 200
        r = client.post(
            "/api/插",
            json={"口号": "口甲", "厂商": "A", "产品": "释钉回归棒", "类码": "08"},
        )
        assert r.status_code == 200, r.text
        结 = r.json()["结点号"]
        p = client.post("/api/钉占位", json={"结点号": 结, "接口序": 0})
        assert p.status_code == 200, p.text
        占号 = p.json()["占位号"]
        assert "占" in 占号  # 占位号本身含中文前缀，正是曾 404 的形态

        # 前端 接口占位.jsx 就是这样调的：/api/释占位/<中文占位号>
        d = client.post(f"/api/释占位/{占号}")
        assert d.status_code == 200, f"释钉路由未匹配：{d.status_code} {d.text}"
        assert d.json()["态"] == "释"

        占表 = client.get("/api/接口占位").json()
        行 = next(x for x in 占表 if x["占位号"] == 占号)
        assert 行["态"] == "释" and 行["释时"]

        # OpenAPI 模板变量为 ASCII（Starlette PARAM_REGEX 限制），URL 形态不变
        spec = client.get("/openapi.json").json()
        assert "/api/释占位/{pin_id}" in spec["paths"]
