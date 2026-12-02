#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""同类码对钉对撞（真双线程）。

用法：
    python3 scripts/同类码对钉对撞.py
    （可用环境变量 数据目录 指定库位置；默认临时库，不污染仓库。）

三段现场，全部走真实主链（app.modules.插脊枚举.钉占位 → 类码冲突闸.钉闸）：
  1. 顺序现场：seed 口甲已钉一类码 08，口乙同类码第二钉 → 红 + 冲突证落库；
  2. 切开验：释口甲 → 揭证 → 口乙同类码重钉 → 绿；
  3. 对撞：夹具「对撞」段两个真线程 Barrier 齐发，同时钉两根同类码棒，
     必须一绿一红（失败闭），冲突证恰一行，有效同类钉恰一枚。

只依赖标准库 + backend/app 领域模块（不需要 fastapi/pytest）。
"""
import os
import sys
import tempfile
import threading
import traceback
from pathlib import Path

后端根 = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(后端根))
os.environ.setdefault("数据目录", tempfile.mkdtemp(prefix="jackspine-对撞-"))

from app.db import 连接  # noqa: E402
from app.modules import 插脊枚举, 类码冲突闸 as 闸  # noqa: E402


def _打印(标题: str) -> None:
    print("\n" + "=" * 64)
    print(标题)
    print("=" * 64)


def 顺序第二钉() -> bool:
    _打印("第一段：同类码第二钉（顺序）——期望红 + 冲突证落库")
    料 = 闸.读料("同类码第二钉料.json")
    c = 连接()
    try:
        闸.初始化(c)
        ctx, 报告 = 闸.跑步骤(c, 料["第二钉"])
        钉果 = [r for r in 报告 if r["作"] == "钉"]
        print("钉结果序:", [r["果"] for r in 钉果])
        if len(ctx["红"]) != 1:
            print("FAIL: 期望恰好 1 个红，实际", len(ctx["红"]))
            return False
        print("红因:", ctx["红"][0]["错"][:120])
        行 = 闸.列冲突行(c, "08")
        print("冲突行(类码=08):", [(r["证号"], r["证型"], r["错码"], r["先口号"], r["后口号"], r["状态"]) for r in 行])
        核 = 闸.核证类码(c, 类码="08")
        print("核证: 冲突有无 =", 核["冲突有无"], "| 全过 =", 核["全过"])
        for p in 核["核对点"]:
            print(f"  核对点 {p['点']}: {'过' if p['过'] else '破'} — {p['说明']}")
        ok = (
            [r["果"] for r in 钉果] == ["绿", "红"]
            and len(行) == 1
            and 行[0]["错码"] == "类码冲突"
            and 行[0]["先口号"] == "口甲"
            and 行[0]["后口号"] == "口乙"
            and 核["冲突有无"] is True
            and 核["全过"] is True
        )
        print("第一段结论:", "PASS" if ok else "FAIL")
        return ok
    finally:
        c.close()


def 切开验() -> bool:
    _打印("第二段：揭掉冲突证后再钉同类码（切开验）")
    料 = 闸.读料("同类码第二钉料.json")
    c = 连接()
    try:
        闸.初始化(c)
        ctx, _ = 闸.跑步骤(c, 料["第二钉"])
        _, 报告2 = 闸.跑步骤(c, 料["切验"], ctx=ctx)
        钉果 = [r for r in 报告2 if r["作"] == "钉"]
        print("切验钉结果:", 钉果[-1]["果"])
        核 = 闸.核证类码(c, 类码="08")
        持有 = [r["口号"] for r in c.execute(
            "SELECT 口号 FROM 接口占位 WHERE 态='钉' AND 类码='08'"
        ).fetchall()]
        print("切验后 08 有效持有口:", 持有, "| 冲突有无:", 核["冲突有无"])
        ok = 钉果[-1]["果"] == "绿" and 持有 == ["口乙"] and 核["冲突有无"] is False
        print("第二段结论:", "PASS" if ok else "FAIL")
        return ok
    finally:
        c.close()


def 真双线程对撞() -> bool:
    _打印("第三段：同类码对钉对撞（真双线程 Barrier 齐发，多轮）")
    料 = 闸.读料("同类码第二钉料.json")
    对 = 料["对撞"]
    轮数 = int(对.get("轮数", 3))
    全部ok = True

    def 备一轮():
        c0 = 连接()
        try:
            闸.初始化(c0)
            插脊枚举.演示清台(c0)
            结点 = {}
            for 棒 in 对["棒"]:
                out = 插脊枚举.插(
                    c0, 棒["口号"],
                    厂商=棒.get("厂商", "RaceVid"),
                    产品=棒["产品"], 类码=棒["类码"],
                )
                结点[棒["口号"]] = out["结点号"]
            c0.commit()
            return 结点
        finally:
            c0.close()

    for 轮 in range(1, 轮数 + 1):
        结点 = 备一轮()
        屏障 = threading.Barrier(2)
        结果: list[dict | None] = [None, None]

        def 工人(idx: int, 口号: str):
            线程名 = threading.current_thread().name
            c = 连接()
            try:
                屏障.wait(timeout=15)
                print(f"  [轮{轮}] {线程名}({口号}) 齐发钉占位 …")
                try:
                    out = 插脊枚举.钉占位(c, 结点[口号], int(对["接口序"]))
                    结果[idx] = {"果": "绿", "占位号": out["占位号"], "口号": 口号, "线程": 线程名}
                    print(f"  [轮{轮}] {线程名}({口号}) => 绿 {out['占位号']}")
                except 插脊枚举.脊异常 as e:
                    证号 = getattr(e, "证号", "")
                    结果[idx] = {"果": "红", "错": str(e), "口号": 口号, "线程": 线程名, "证号": 证号}
                    print(f"  [轮{轮}] {线程名}({口号}) => 红（失败闭）证号={证号} | {str(e)[:80]}")
            except Exception:
                结果[idx] = {"果": "异常", "错": traceback.format_exc(), "口号": 口号}
                print(f"  [轮{轮}] {线程名}({口号}) 异常:\n{traceback.format_exc()}")
            finally:
                c.close()

        t0 = threading.Thread(target=工人, args=(0, 对["棒"][0]["口号"]), name="对钉甲线程")
        t1 = threading.Thread(target=工人, args=(1, 对["棒"][1]["口号"]), name="对钉乙线程")
        t0.start(); t1.start()
        t0.join(timeout=30); t1.join(timeout=30)
        if t0.is_alive() or t1.is_alive():
            print(f"  [轮{轮}] FAIL: 线程超时")
            全部ok = False
            continue

        绿 = [r for r in 结果 if r and r["果"] == "绿"]
        红 = [r for r in 结果 if r and r["果"] == "红"]
        c = 连接()
        try:
            有效结点 = c.execute(
                "SELECT COUNT(DISTINCT 结点号) FROM 接口占位 WHERE 态='钉' AND 类码='08'"
            ).fetchone()[0]
            证数 = c.execute(
                "SELECT COUNT(*) FROM 类码冲突证 WHERE 证型='同类冲突' AND 类码='08'"
            ).fetchone()[0]
        finally:
            c.close()
        轮ok = len(绿) == 1 and len(红) == 1 and 有效结点 == 1 and 证数 == 1
        print(
            f"  [轮{轮}] 汇总: 绿={len(绿)} 红={len(红)} 有效同类钉结点={有效结点} 冲突证行={证数} "
            f"-> {'PASS' if 轮ok else 'FAIL'}"
        )
        全部ok = 全部ok and 轮ok

    print("第三段结论:", "PASS" if 全部ok else "FAIL")
    return 全部ok


def main() -> int:
    print("Jackspine · 类码冲突闸 · 同类码对钉对撞")
    print("Python:", sys.version.split()[0], "| 工作目录:", Path.cwd())
    try:
        ok1 = 顺序第二钉()
        ok2 = 切开验()
        ok3 = 真双线程对撞()
    except Exception:
        traceback.print_exc()
        print("\n对撞结论：FAIL（脚本异常）")
        return 2
    总 = ok1 and ok2 and ok3
    print("\n" + "#" * 64)
    print("对撞结论：", "PASS —— 同类码第二钉红、切验可重钉、真双线程失败闭" if 总
          else "FAIL —— 存在未通过段")
    print("#" * 64)
    return 0 if 总 else 1


if __name__ == "__main__":
    raise SystemExit(main())
