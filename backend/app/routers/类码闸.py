"""类码冲突闸 HTTP 出口：核证类码路径独立于枚口核。"""
from urllib.parse import quote

from fastapi import APIRouter
from fastapi.responses import Response
from pydantic import BaseModel

from app.db import 连接
from app.modules import 类码冲突闸 as 闸

闸路由 = APIRouter()


class 揭证入(BaseModel):
    类码: str = ""
    证号: str = ""


@闸路由.get("/api/核证类码")
def 核证类码(类码: str | None = None, 口号: str | None = None):
    """核证类码：吐类码、占位列表、冲突有无、核对点。

    页面类码徽章只准同源实时拉取本端点，禁止用缓存顶替核证。
    """
    c = 连接()
    try:
        return 闸.核证类码(c, 类码=类码 or None, 口号=口号 or None)
    finally:
        c.close()


@闸路由.get("/api/类码冲突")
def 类码冲突(类码: str | None = None):
    """独立类码冲突行，可按类码过滤。"""
    c = 连接()
    try:
        return 闸.列冲突行(c, 类码=类码 or None)
    finally:
        c.close()


@闸路由.get("/api/类码冲突/导出")
def 类码冲突导出(类码: str | None = None):
    """按类码过滤的冲突行样张，CSV 可下载。"""
    c = 连接()
    try:
        csv文本 = 闸.导出冲突行CSV(c, 类码=类码 or None)
    finally:
        c.close()
    码段 = 类码.strip() if 类码 and 类码.strip() else "全部"
    文件名 = f"类码冲突行-{码段}.csv"
    return Response(
        content=csv文本.encode("utf-8-sig"),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": (
                "attachment; filename=classcode-conflicts.csv; "
                f"filename*=UTF-8''{quote(文件名)}"
            )
        },
    )


@闸路由.post("/api/类码冲突/揭证")
def 类码冲突揭证(body: 揭证入):
    """揭掉冲突证（只删证，不解除占位互斥）。"""
    c = 连接()
    try:
        return 闸.揭冲突证(c, 类码=body.类码 or None, 证号=body.证号 or None)
    finally:
        c.close()


@闸路由.post("/api/类码清残")
def 类码清残():
    """拉起清掉半截类码假绿残钉。"""
    c = 连接()
    try:
        return 闸.清残半截类码(c)
    finally:
        c.close()
