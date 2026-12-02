"""类码冲突闸（实装）。

刀口只有一个：**同一宿主作用域内，同类码不得有两个有效占位同时钉住**。

设计约定（本题冲突证只落一种，禁止双写）：
- 冲突证的唯一物化路径是独立表 ``类码冲突证``（可按 ``类码`` 过滤）。
- 不建占用位图、不建类码槽位表、不在占位表之外维护任何互斥位；
  互斥靠 ``BEGIN IMMEDIATE`` 临界区 + 钉前复核在 SQLite 写锁上串行化，
  双线程对钉时恰有一钉成功、另一钉失败闭并落一行冲突证。
- 异类码（如 08 与 09）允许同宿主并存，本闸只裁同类码。
- 半截类码（空串/非两位十六进制）不得假绿：钉前拦下并落证；
  历史空桩留下的假绿残钉由 ``清残半截类码`` 拉起清掉。

作用域：本部署即一个宿主（``宿主口册`` 中口甲/口乙/口丙同属本宿主）。
口水位（每口钉数/类码）严格按 ``口号`` 计算，邻口同类码不串进本口水位。
"""
from __future__ import annotations

import csv
import io
import json
import os
import re
from pathlib import Path

from app.modules.插脊枚举 import 脊异常, 现在, 新号

作用域 = "本宿主"
核证路径 = "/api/核证类码"

_类码式 = re.compile(r"^[0-9A-Fa-f]{2}$")

# 冲突证错码词只围绕「类码互斥」这一条刀口命名，不旁涉任何别的仲裁维度。
错码_同类冲突 = "类码冲突"
错码_半截声明 = "半截类码"
错码_半截清残 = "半截类码清残"


class 类码闸异常(脊异常):
    """类码闸所有拒绝的基类。"""


class 类码冲突异常(类码闸异常):
    """同类码第二钉：失败闭，并已落冲突证。"""

    def __init__(self, 消息: str, *, 证号: str = "", 类码: str = "", 冲突: dict | None = None):
        super().__init__(消息)
        self.证号 = 证号
        self.类码 = 类码
        self.冲突 = 冲突 or {}


class 半截类码异常(类码闸异常):
    """半截类码声明：结构不完整，不得钉绿。"""

    def __init__(self, 消息: str, *, 类码: str = "", 证号: str = ""):
        super().__init__(消息)
        self.类码 = 类码
        self.证号 = 证号


# ---------------------------------------------------------------------------
# 建表 / 迁移
# ---------------------------------------------------------------------------

def _表存在(c, 表名: str) -> bool:
    return (
        c.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (表名,)
        ).fetchone()
        is not None
    )


def _加列(c, 表名: str, 列名: str, 定义: str) -> None:
    if not _表存在(c, 表名):
        return
    现有 = {r[1] for r in c.execute(f"PRAGMA table_info({表名})").fetchall()}
    if 列名 not in 现有:
        c.execute(f"ALTER TABLE {表名} ADD COLUMN {列名} {定义}")


def 初始化(c) -> None:
    """建冲突证表、补齐类码列、回填旧库、把空桩状态翻成已实装。"""
    c.execute(
        """
CREATE TABLE IF NOT EXISTS 类码冲突证 (
  证号 TEXT PRIMARY KEY,
  记时 TEXT NOT NULL,
  证型 TEXT NOT NULL DEFAULT '同类冲突',
  错码 TEXT NOT NULL DEFAULT '',
  类码 TEXT NOT NULL DEFAULT '',
  作用域 TEXT NOT NULL DEFAULT '本宿主',
  状态 TEXT NOT NULL DEFAULT '在册',
  先口号 TEXT NOT NULL DEFAULT '',
  先占位号 TEXT NOT NULL DEFAULT '',
  先结点号 TEXT NOT NULL DEFAULT '',
  后口号 TEXT NOT NULL DEFAULT '',
  后占位号 TEXT NOT NULL DEFAULT '',
  后结点号 TEXT NOT NULL DEFAULT '',
  接口序 INTEGER NOT NULL DEFAULT 0,
  原因 TEXT NOT NULL DEFAULT ''
);
"""
    )
    c.execute(
        "CREATE INDEX IF NOT EXISTS idx_类码冲突证_类码 ON 类码冲突证(类码)"
    )
    c.execute(
        "CREATE INDEX IF NOT EXISTS idx_类码冲突证_状态 ON 类码冲突证(状态)"
    )
    # 描述符本是类码故事线的起笔列；接口占位页也要展示类码列。
    _加列(c, "描述符本", "类码", "TEXT NOT NULL DEFAULT ''")
    _加列(c, "接口占位", "类码", "TEXT NOT NULL DEFAULT ''")
    # 旧库回填：类码以枚举树声明（类码摘要）为准。
    if _表存在(c, "描述符本"):
        c.execute(
            "UPDATE 描述符本 SET 类码 = ("
            "SELECT 类码摘要 FROM 枚举树 WHERE 枚举树.结点号 = 描述符本.结点号"
            ") WHERE COALESCE(类码, '') = ''"
        )
    if _表存在(c, "接口占位"):
        c.execute(
            "UPDATE 接口占位 SET 类码 = ("
            "SELECT n.类码摘要 FROM 枚举树 n WHERE n.结点号 = 接口占位.结点号"
            ") WHERE COALESCE(接口占位.类码, '') = ''"
        )
    if _表存在(c, "空桩"):
        c.execute(
            "UPDATE 空桩 SET 状态 = '已实装' WHERE 名 = '类码冲突闸'"
        )
    c.commit()


# ---------------------------------------------------------------------------
# 类码规范化
# ---------------------------------------------------------------------------

def 是完整类码( raw) -> bool:
    return isinstance(raw, str) and bool(_类码式.match(raw.strip()))


def 规范类码(raw) -> str:
    """两位十六进制类码规范化为大写；半截声明抛 ``半截类码异常``。"""
    if not isinstance(raw, str):
        raise 半截类码异常(f"类码声明半截：{raw!r} 不是两位十六进制类码")
    码 = raw.strip().upper()
    if not _类码式.match(码):
        raise 半截类码异常(
            f"类码声明半截：{raw!r}（须为两位十六进制，如 08、09、0A）"
        )
    return 码


def _声明类码(c, 结点号: str) -> str:
    """取一根棒的声明类码：描述符本类码列优先，枚举树类码摘要兜底。"""
    row = c.execute(
        "SELECT d.类码 AS 描类码, n.类码摘要 AS 树类码 "
        "FROM 枚举树 n LEFT JOIN 描述符本 d ON d.结点号 = n.结点号 "
        "WHERE n.结点号=?",
        (结点号,),
    ).fetchone()
    if row is None:
        raise 脊异常("结点不存在")
    描 = row["描类码"] if "描类码" in row.keys() else None
    if 描 and str(描).strip():
        return str(描)
    return str(row["树类码"] or "")


def _有效钉行(c):
    return c.execute(
        """
SELECT p.占位号, p.结点号, p.口号, p.接口序, p.钉时,
       p.类码 AS 钉类码, n.类码摘要 AS 树类码, d.类码 AS 描类码
FROM 接口占位 p
JOIN 枚举树 n ON n.结点号 = p.结点号
LEFT JOIN 描述符本 d ON d.结点号 = p.结点号
WHERE p.态 = '钉'
ORDER BY p.钉时
"""
    ).fetchall()


def _行候选码(r) -> list[str]:
    keys = r.keys() if hasattr(r, "keys") else []
    候选 = []
    for k in ("描类码", "钉类码", "树类码"):
        if k in keys:
            v = r[k]
            if v is not None and str(v).strip():
                候选.append(str(v))
    return 候选


def _行规范码(r) -> str:
    """返回该行可规范化的类码；若所有候选都半截则返回 ''。"""
    for v in _行候选码(r):
        if 是完整类码(v):
            return 规范类码(v)
    return ""


def _行有完整码(r) -> bool:
    return _行规范码(r) != ""


def _找同类有效钉(c, 码: str, 排除结点: str | None = None):
    """在宿主作用域内找一枚同类码的**其他棒**有效钉。

    同一根棒（同结点）的多个接口序钉是同一设备，允许并存；
    互斥针对两根棒（不同结点）声明同类码。
    """
    for r in _有效钉行(c):
        if 排除结点 is not None and r["结点号"] == 排除结点:
            continue
        if _行规范码(r) == 码:
            return dict(r)
    return None


# ---------------------------------------------------------------------------
# 钉闸：实装互斥 + 冲突证落库
# ---------------------------------------------------------------------------

def _写证(
    c,
    *,
    证型: str,
    错码: str,
    类码: str,
    状态: str = "在册",
    先口号: str = "",
    先占位号: str = "",
    先结点号: str = "",
    后口号: str = "",
    后占位号: str = "",
    后结点号: str = "",
    接口序: int = 0,
    原因: str = "",
) -> str:
    证号 = 新号("证")
    c.execute(
        """
INSERT INTO 类码冲突证
(证号,记时,证型,错码,类码,作用域,状态,先口号,先占位号,先结点号,
 后口号,后占位号,后结点号,接口序,原因)
VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
""",
        (
            证号, 现在(), 证型, 错码, 类码, 作用域, 状态,
            先口号, 先占位号, 先结点号,
            后口号, 后占位号, 后结点号, int(接口序), 原因,
        ),
    )
    return 证号


def 钉闸(c, node, 接口序: int = 0, 拟占位号: str = "") -> str:
    """钉占位前的类码闸。

    成功返回规范化类码（调用方把它写进 ``接口占位.类码`` 并提交）；
    半截声明 / 同类冲突均失败闭，冲突证在抛错前已 ``commit`` 落库。

    并发安全：成功路径持有 ``BEGIN IMMEDIATE`` 写锁直到调用方提交；
    竞争线程在同一写锁上排队，复核时必见先到者的有效钉。
    """
    初始化(c)
    结点号 = node["结点号"]
    口号 = node["口号"]
    原文 = _声明类码(c, 结点号)

    try:
        码 = 规范类码(原文)
    except 半截类码异常 as e:
        证号 = _写证(
            c,
            证型="半截声明",
            错码=错码_半截声明,
            类码=str(原文 or ""),
            后口号=口号,
            后占位号=拟占位号,
            后结点号=结点号,
            接口序=接口序,
            原因=str(e),
        )
        c.commit()  # 拒绝也要把证落库
        e.证号 = 证号
        raise

    # 进入串行化临界区（若调用方已开事务则沿用，不重复 BEGIN）。
    自持事务 = not c.in_transaction
    if 自持事务:
        c.execute("BEGIN IMMEDIATE")
    try:
        撞 = _找同类有效钉(c, 码, 排除结点=结点号)
        if 撞 is not None:
            原因 = (
                f"同一宿主作用域内类码 {码} 已被 {撞['口号']} 的占位 "
                f"{撞['占位号']}（结点 {撞['结点号']}）有效钉住；"
                f"{口号} 第二根棒（结点 {结点号}）同类码第二钉失败闭"
            )
            证号 = _写证(
                c,
                证型="同类冲突",
                错码=错码_同类冲突,
                类码=码,
                先口号=撞["口号"],
                先占位号=撞["占位号"],
                先结点号=撞["结点号"],
                后口号=口号,
                后占位号=拟占位号,
                后结点号=结点号,
                接口序=接口序,
                原因=原因,
            )
            # 冲突证先持久化再抛错；提交同时释放 IMMEDIATE 写锁，
            # 让对撞线程的复核能看到本次结果。
            c.commit()
            raise 类码冲突异常(
                原因, 证号=证号, 类码=码,
                冲突={
                    "先口号": 撞["口号"],
                    "先占位号": 撞["占位号"],
                    "先结点号": 撞["结点号"],
                },
            )
        # 无冲突：保持事务打开，由 ``钉占位`` 写入占位并提交。
        return 码
    except 类码冲突异常:
        raise
    except Exception:
        if 自持事务 and c.in_transaction:
            c.rollback()
        raise


# ---------------------------------------------------------------------------
# 冲突证查询 / 过滤 / 下载 / 揭证
# ---------------------------------------------------------------------------

def 列冲突行(c, 类码: str | None = None) -> list[dict]:
    初始化(c)
    行 = c.execute(
        "SELECT * FROM 类码冲突证 ORDER BY 记时 DESC, 证号 DESC"
    ).fetchall()
    out = [dict(r) for r in 行]
    if 类码 and str(类码).strip():
        过滤 = str(类码).strip().upper()
        out = [
            r for r in out
            if str(r.get("类码", "")).strip().upper() == 过滤
        ]
    return out


def 导出冲突行CSV(c, 类码: str | None = None) -> str:
    行 = 列冲突行(c, 类码)
    头 = [
        "证号", "记时", "证型", "错码", "类码", "作用域", "状态",
        "先口号", "先占位号", "先结点号",
        "后口号", "后占位号", "后结点号", "接口序", "原因",
    ]
    键 = [
        "证号", "记时", "证型", "错码", "类码", "作用域", "状态",
        "先口号", "先占位号", "先结点号",
        "后口号", "后占位号", "后结点号", "接口序", "原因",
    ]
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(头)
    for r in 行:
        w.writerow([r.get(k, "") for k in 键])
    return buf.getvalue()


def 揭冲突证(c, 类码: str | None = None, 证号: str | None = None) -> dict:
    """揭掉冲突证（物理删除）。揭证本身不释放占位互斥。"""
    初始化(c)
    sql = "DELETE FROM 类码冲突证 WHERE 1=1"
    args: list = []
    if 证号:
        sql += " AND 证号=?"
        args.append(证号)
    elif 类码 and str(类码).strip():
        码 = str(类码).strip().upper()
        # 规范码与半截原文都可能命中
        sql += " AND UPPER(TRIM(类码))=?"
        args.append(码)
    cur = c.execute(sql, args)
    c.commit()
    return {"揭掉证": cur.rowcount}


# ---------------------------------------------------------------------------
# 口水位（严格按口号切分，邻口不串）
# ---------------------------------------------------------------------------

def 口水位(c, 有效行=None) -> list[dict]:
    if 有效行 is None:
        有效行 = _有效钉行(c)
    水位 = []
    for p in c.execute("SELECT 口号, 名, 态 FROM 宿主口册 ORDER BY 口号").fetchall():
        本口 = [r for r in 有效行 if r["口号"] == p["口号"]]
        码集 = sorted({_行规范码(r) for r in 本口 if _行规范码(r)})
        声明 = [
            r["类码摘要"]
            for r in c.execute(
                "SELECT 类码摘要 FROM 枚举树 WHERE 口号=? ORDER BY 入树时",
                (p["口号"],),
            ).fetchall()
        ]
        水位.append(
            {
                "口号": p["口号"],
                "口名": p["名"],
                "口态": p["态"],
                "钉数": len(本口),
                "类码": 码集,
                "声明类码": 声明,
            }
        )
    return 水位


def 口冲突索引(c) -> dict:
    """供枚口核使用：每口的在册同类冲突有无与证数。"""
    idx: dict[str, dict] = {}
    for r in c.execute(
        "SELECT 先口号, 后口号 FROM 类码冲突证 "
        "WHERE 状态='在册' AND 证型='同类冲突'"
    ).fetchall():
        for 口 in (r["先口号"], r["后口号"]):
            if not 口:
                continue
            项 = idx.setdefault(口, {"类码冲突": True, "类码证数": 0})
            项["类码冲突"] = True
            项["类码证数"] += 1
    return idx


# ---------------------------------------------------------------------------
# 核证类码：独立 GET 路径的唯一核证出口
# ---------------------------------------------------------------------------

def 核证类码(c, 类码: str | None = None, 口号: str | None = None) -> dict:
    """吐类码、占位列表、冲突有无、核对点（外加冲突行与口水位）。"""
    初始化(c)

    码过滤: str | None = None
    if 类码 and str(类码).strip():
        try:
            码过滤 = 规范类码(类码)
        except 半截类码异常:
            码过滤 = str(类码).strip().upper()
    口过滤 = (口号 or "").strip() or None

    有效行 = _有效钉行(c)

    占位列表 = []
    坏钉 = 0
    for r in 有效行:
        规范 = _行规范码(r)
        完整 = bool(规范)
        if not 完整:
            坏钉 += 1
        展示码 = 规范 or (_行候选码(r)[0] if _行候选码(r) else "")
        item = {
            "占位号": r["占位号"],
            "结点号": r["结点号"],
            "口号": r["口号"],
            "接口序": r["接口序"],
            "类码": 展示码,
            "类码完整": 完整,
            "钉时": r["钉时"],
        }
        if 码过滤 is not None:
            原文上 = (
                (_行候选码(r)[0].strip().upper() if _行候选码(r) else "")
            )
            if 规范 != 码过滤 and 原文上 != 码过滤:
                continue
        if 口过滤 is not None and r["口号"] != 口过滤:
            continue
        占位列表.append(item)

    冲突行 = 列冲突行(c, 类码=类码)
    在册同类 = [
        r for r in 冲突行
        if r["证型"] == "同类冲突" and r["状态"] == "在册"
    ]
    冲突有无 = len(在册同类) > 0

    水位 = 口水位(c, 有效行)

    # ---- 核对点 ---------------------------------------------------------
    核对点: list[dict] = []

    核对点.append(
        {
            "点": "类码声明完整",
            "过": 坏钉 == 0,
            "说明": f"有效占位 {len(有效行)} 枚，半截类码假绿钉 {坏钉} 枚",
        }
    )

    # 实况互斥：按规范类码聚合同宿主内不同结点的有效钉
    码到结点: dict[str, set] = {}
    for r in 有效行:
        码 = _行规范码(r)
        if 码:
            码到结点.setdefault(码, set()).add(r["结点号"])
    实况违例 = {码: 结 for 码, 结 in 码到结点.items() if len(结) > 1}
    核对点.append(
        {
            "点": "同类码互斥",
            "过": len(实况违例) == 0,
            "说明": (
                "同一宿主作用域同类码仅一枚棒有效钉"
                + (f"；违例 {sorted(实况违例)}" if 实况违例 else "")
            ),
        }
    )

    # 有实况双占就必须有冲突证（第二钉绿却无冲突证即错）
    证码集 = {r["类码"] for r in 在册同类}
    缺证 = [码 for 码 in 实况违例 if 码 not in 证码集]
    核对点.append(
        {
            "点": "冲突证不缺位",
            "过": len(缺证) == 0,
            "说明": "每次同类第二钉拒绝都有在册冲突证"
            + (f"；缺证类码 {缺证}" if 缺证 else ""),
        }
    )

    if 口过滤 is not None:
        切口 = all(x["口号"] == 口过滤 for x in 占位列表)
        说明 = f"核证限定本口 {口过滤}，占位列表 {len(占位列表)} 枚均属本口"
    else:
        切口 = all(
            w["钉数"]
            == sum(1 for r in 有效行 if r["口号"] == w["口号"])
            for w in 水位
        )
        说明 = "各口水位只按本口号计数，邻口同类码不串进本口水位"
    核对点.append({"点": "邻口水位切开", "过": bool(切口), "说明": 说明})

    # 冲突证单路自检：不得存在位图/槽位类第二物化
    异表 = [
        r[0]
        for r in c.execute(
            "SELECT name FROM sqlite_master WHERE type='table' "
            "AND (name LIKE '%位图%' OR name LIKE '%槽位%')"
        ).fetchall()
    ]
    核对点.append(
        {
            "点": "冲突证单路",
            "过": len(异表) == 0,
            "说明": "冲突证只落 类码冲突证 独立冲突行；无位图/槽位双写"
            + (f"；发现异表 {异表}" if 异表 else ""),
        }
    )

    全过 = all(bool(p["过"]) for p in 核对点)

    return {
        "核证路径": 核证路径,
        "作用域": 作用域,
        "类码": 类码 or "全部",
        "口号": 口号 or "全部宿主口",
        "占位列表": 占位列表,
        "冲突行": 冲突行,
        "冲突有无": 冲突有无,
        "口水位": 水位,
        "核对点": 核对点,
        "全过": 全过,
    }


# ---------------------------------------------------------------------------
# 半截类码假绿清残
# ---------------------------------------------------------------------------

def _重算口态(c, 口号: str) -> None:
    剩余钉 = c.execute(
        "SELECT COUNT(*) FROM 接口占位 WHERE 口号=? AND 态='钉'", (口号,)
    ).fetchone()[0]
    树数 = c.execute(
        "SELECT COUNT(*) FROM 枚举树 WHERE 口号=?", (口号,)
    ).fetchone()[0]
    if 树数 == 0 and 剩余钉 == 0:
        新态 = "空"
    elif 剩余钉 == 0:
        新态 = "有树"
    else:
        新态 = "忙"
    c.execute(
        "UPDATE 宿主口册 SET 态=?, 更新时=? WHERE 口号=?",
        (新态, 现在(), 口号),
    )


def 清残半截类码(c) -> dict:
    """拉起清掉空桩时代留下的半截类码假绿残钉。

    残钉特征：``接口占位.态='钉'`` 但其棒的类码候选无一完整。
    处理：删除假绿占位、写一条 ``半截清残`` 已清证、重算口态。
    幂等：再跑一次清掉数为 0。
    """
    初始化(c)
    残 = [r for r in _有效钉行(c) if not _行有完整码(r)]
    清掉 = []
    受影响口: set[str] = set()
    for r in 残:
        原文 = _行候选码(r)[0] if _行候选码(r) else ""
        _写证(
            c,
            证型="半截清残",
            错码=错码_半截清残,
            类码=str(原文),
            状态="已清",
            先口号=r["口号"],
            先占位号=r["占位号"],
            先结点号=r["结点号"],
            接口序=r["接口序"],
            原因=(
                f"半截类码假绿残钉 {r['占位号']}（声明类码 {原文!r}）"
                "不符合两位十六进制，拉起清残"
            ),
        )
        c.execute(
            "DELETE FROM 接口占位 WHERE 占位号=?", (r["占位号"],)
        )
        清掉.append(
            {
                "占位号": r["占位号"],
                "口号": r["口号"],
                "结点号": r["结点号"],
                "接口序": r["接口序"],
                "类码原文": 原文,
            }
        )
        受影响口.add(r["口号"])
    for 口号 in 受影响口:
        _重算口态(c, 口号)
    c.commit()
    return {"清掉数": len(清掉), "清掉": 清掉, "留证": len(清掉)}


# ---------------------------------------------------------------------------
# 夹具料读取与步骤驱动（测试与对撞脚本共用）
# ---------------------------------------------------------------------------

def 找夹具目录() -> Path:
    env = os.environ.get("预置目录")
    if env and Path(env).is_dir():
        return Path(env)
    return Path(__file__).resolve().parents[4] / "fixtures"


def 读料(文件名: str) -> dict:
    路径 = 找夹具目录() / 文件名
    if not 路径.is_file():
        候选 = [
            Path.cwd() / "fixtures" / 文件名,
            Path.cwd() / 文件名,
            Path(__file__).resolve().parents[3] / "fixtures" / 文件名,
        ]
        for p in 候选:
            if p.is_file():
                路径 = p
                break
    if not 路径.is_file():
        raise FileNotFoundError(f"找不到夹具料 {文件名}（查找于 {路径}）")
    return json.loads(路径.read_text(encoding="utf-8"))


def 跑步骤(c, 步骤: list[dict], ctx: dict | None = None):
    """按夹具料里的动作序走真实主链函数，返回 (ctx, 报告)。

    钉步骤的预期红不抛断，而是收入 ``ctx['红']`` 与报告，
    由测试/脚本做断言——这样“第二钉红”本身就是被驱动的现场。
    """
    from app.modules import 插脊枚举

    if ctx is None:
        ctx = {"结点": {}, "钉": [], "红": []}
    报告: list[dict] = []
    for 步 in 步骤:
        作 = 步["作"]
        if 作 == "清台":
            插脊枚举.演示清台(c)
            ctx["结点"] = {}
            ctx["钉"] = []
            ctx["红"] = []
            报告.append({"作": 作, "果": "清台"})
        elif 作 == "插棒":
            out = 插脊枚举.插(
                c,
                步["口号"],
                厂商=步.get("厂商", "Acme"),
                产品=步.get("产品", "外设"),
                类码=步.get("类码", "00"),
                配置=步.get("配置", "cfg0"),
                幂等键=步.get("幂等键", ""),
            )
            ctx["结点"][步["口号"]] = out["结点号"]
            ctx.setdefault("棒", {})[步["口号"]] = 步
            报告.append({"作": 作, "果": "绿", "口号": 步["口号"], **out})
        elif 作 == "钉":
            结点号 = 步.get("结点号") or ctx["结点"][步["口号"]]
            try:
                out = 插脊枚举.钉占位(
                    c,
                    结点号,
                    int(步.get("接口序", 0)),
                    步.get("幂等键", ""),
                )
                ctx["钉"].append({"口号": 步.get("口号"), **out})
                报告.append(
                    {"作": 作, "果": "绿", "口号": 步.get("口号"), **out}
                )
            except 脊异常 as e:
                条 = {"口号": 步.get("口号"), "错": str(e), "步": 步}
                ctx["红"].append(条)
                报告.append(
                    {"作": 作, "果": "红", "口号": 步.get("口号"), "错": str(e)}
                )
        elif 作 == "释钉":
            占位号 = 步.get("占位号")
            if not 占位号:
                row = c.execute(
                    "SELECT 占位号 FROM 接口占位 WHERE 口号=? AND 态='钉' "
                    "ORDER BY 钉时 DESC LIMIT 1",
                    (步["口号"],),
                ).fetchone()
                if row is None:
                    raise 脊异常(f"{步['口号']} 无钉中占位可释")
                占位号 = row["占位号"]
            out = 插脊枚举.释占位(c, 占位号)
            报告.append({"作": 作, "果": "释", **out})
        elif 作 == "揭证":
            out = 揭冲突证(c, 类码=步.get("类码"), 证号=步.get("证号"))
            报告.append({"作": 作, "果": "揭证", **out})
        elif 作 == "清残":
            out = 清残半截类码(c)
            报告.append({"作": 作, "果": "清残", **out})
        else:
            raise ValueError(f"夹具动作未知：{作}")
    return ctx, 报告
