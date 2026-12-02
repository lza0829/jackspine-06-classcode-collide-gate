"""异类码并存测试（与 test_同类码第二钉.py 分文件）。

刀口是类码互斥，但互斥只裁“同类码”：同一宿主作用域内，
两根棒声明**异类码**（08 与 09，乃至小写 0a 规范为 0A）必须双钉皆绿。
本文件用夹具 ``fixtures/异类码并存料.json`` 驱动真实主链。
"""
import os
import tempfile

import pytest

# 测前指定临时库（独立运行本文件时生效；整目录运行时由 conftest 与
# autouse 夹具按 app.db.库路径 统一清台）。
_tmpdir = tempfile.mkdtemp(prefix="jackspine-异码并存-")
os.environ["数据目录"] = _tmpdir

from app.db import 连接, 库路径  # noqa: E402
from app import seed  # noqa: E402
from app.modules import 插脊枚举, 类码冲突闸 as 闸  # noqa: E402


@pytest.fixture(autouse=True)
def _fresh():
    if 库路径.exists():
        库路径.unlink()
    seed.初始化库()
    yield


def test_异类码双钉绿_按夹具料驱动():
    料 = 闸.读料("异类码并存料.json")
    c = 连接()
    try:
        ctx, 报告 = 闸.跑步骤(c, 料["现场序"])
        # 现场：异类码双钉绿，无红
        assert ctx["红"] == []
        assert len(ctx["钉"]) == 2
        assert [r["果"] for r in 报告 if r["作"] == "钉"] == ["绿", "绿"]

        # 描述符本类码列已落笔（故事线从类码列起笔）
        描码 = {r["类码"] for r in c.execute("SELECT 类码 FROM 描述符本")}
        assert {"08", "09"} <= 描码

        核 = 闸.核证类码(c)
        assert set(["类码", "占位列表", "冲突有无", "核对点"]) <= set(核.keys())
        assert 核["冲突有无"] is False
        assert 核["全过"] is True
        码集 = sorted(x["类码"] for x in 核["占位列表"])
        assert 码集 == ["08", "09"]
        # 每个异类码各只有一枚有效钉，且分属口甲/口乙
        口码 = {
            x["口号"]: x["类码"] for x in 核["占位列表"]
        }
        assert 口码 == {"口甲": "08", "口乙": "09"}
        assert all(p["过"] for p in 核["核对点"])
    finally:
        c.close()


def test_异类码第三码小写规范化仍并存():
    料 = 闸.读料("异类码并存料.json")
    三 = 料["第三码"]
    c = 连接()
    try:
        闸.跑步骤(c, 料["现场序"])
        out = 插脊枚举.插(
            c,
            三["口号"],
            厂商=三.get("厂商", "Acme"),
            产品=三["产品"],
            类码=三["类码"],
        )
        钉 = 插脊枚举.钉占位(c, out["结点号"], 0)
        assert 钉["态"] == "钉"
        # 小写 0a 规范化为 0A，与 08/09 异类并存
        assert 闸.规范类码(三["类码"]) == "0A"
        存 = c.execute(
            "SELECT 类码 FROM 接口占位 WHERE 占位号=?", (钉["占位号"],)
        ).fetchone()["类码"]
        assert 存 == "0A"

        核 = 闸.核证类码(c)
        assert 核["冲突有无"] is False
        assert sorted(x["类码"] for x in 核["占位列表"]) == ["08", "09", "0A"]
        水位 = {w["口号"]: w for w in 核["口水位"]}
        assert 水位["口丙"]["钉数"] == 1
        assert 水位["口丙"]["类码"] == ["0A"]
        assert 核["全过"] is True
    finally:
        c.close()


def test_异类码_api双钉绿_核证端点同源():
    from fastapi.testclient import TestClient
    from app.main import app

    with TestClient(app) as client:
        assert client.post("/api/演示清台").status_code == 200
        r1 = client.post(
            "/api/插",
            json={"口号": "口甲", "厂商": "A", "产品": "甲棒", "类码": "08"},
        )
        assert r1.status_code == 200, r1.text
        结甲 = r1.json()["结点号"]
        p1 = client.post("/api/钉占位", json={"结点号": 结甲, "接口序": 0})
        assert p1.status_code == 200, p1.text

        r2 = client.post(
            "/api/插",
            json={"口号": "口乙", "厂商": "B", "产品": "乙棒", "类码": "09"},
        )
        assert r2.status_code == 200, r2.text
        结乙 = r2.json()["结点号"]
        p2 = client.post("/api/钉占位", json={"结点号": 结乙, "接口序": 0})
        assert p2.status_code == 200, p2.text

        核 = client.get("/api/核证类码").json()
        assert 核["冲突有无"] is False
        assert 核["全过"] is True
        assert sorted(x["类码"] for x in 核["占位列表"]) == ["08", "09"]

        # 描述符本与接口占位接口都已带出类码列
        描 = client.get("/api/描述符本").json()
        assert any(r.get("类码") == "08" for r in 描)
        占 = client.get("/api/接口占位").json()
        assert {r.get("类码") for r in 占 if r.get("态") == "钉"} == {"08", "09"}
