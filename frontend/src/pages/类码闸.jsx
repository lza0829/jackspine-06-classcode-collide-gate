import { useCallback, useEffect, useState } from "react";
import { get, post } from "../api.js";

// 类码核证同源：本页所有类码徽章/冲突有无/核对点都实时拉取独立端点
// /api/核证类码；不读写浏览器存储、不做缓存顶替核证。
const 类码式 = /^[0-9A-Fa-f]{2}$/;

export function 码徽({ 码, 冲突集, 完整 }) {
  const 上 = String(码 ?? "").trim().toUpperCase();
  let 态 = "通";
  if (完整 === false || (码 && !类码式.test(String(码).trim()))) 态 = "残";
  if (冲突集 && 冲突集.has(上)) 态 = "破";
  return (
    <span className={`码徽 ${态}`} title="类码核证同源 /api/核证类码">
      {码 === "" || 码 == null ? "空" : String(码)}
    </span>
  );
}

function 核证条({ 核 }) {
  if (!核) return null;
  const 冲突集 = new Set(
    (核.冲突行 || [])
      .filter((r) => r.证型 === "同类冲突" && r.状态 === "在册")
      .map((r) => String(r.类码).toUpperCase())
  );
  return (
    <div className="核证条">
      <span>
        类码冲突有无：
        <span className={核.冲突有无 ? "徽破" : "徽通"}>
          {核.冲突有无 ? "有（第二钉已红并落证）" : "无"}
        </span>
      </span>
      <span>
        核证全过：
        <span className={核.全过 ? "徽通" : "徽破"}>{核.全过 ? "是" : "否"}</span>
      </span>
      {(核.核对点 || []).map((p) => (
        <span key={p.点} className={`核点 ${p.过 ? "过" : "破"}`} title={p.说明}>
          {p.过 ? "✓" : "✗"} {p.点}
        </span>
      ))}
      <span style={{ marginLeft: "auto" }}>
        <码徽 码={核.类码} 冲突集={冲突集} />
      </span>
    </div>
  );
}

export default function 类码闸() {
  const [核, set核] = useState(null);
  const [输码, set输码] = useState("");
  const [输口, set输口] = useState("");
  const [筛码, set筛码] = useState("");
  const [筛口, set筛口] = useState("");
  const [err, setErr] = useState("");
  const [msg, setMsg] = useState("");
  const [忙, set忙] = useState(false);

  const load = useCallback(async () => {
    setErr("");
    const q = new URLSearchParams();
    if (筛码.trim()) q.set("类码", 筛码.trim());
    if (筛口.trim()) q.set("口号", 筛口.trim());
    const qs = q.toString();
    set核(await get(`/api/核证类码${qs ? `?${qs}` : ""}`));
  }, [筛码, 筛口]);

  useEffect(() => {
    load().catch((e) => setErr(String(e.message || e)));
  }, [load]);

  async function 动作(fn, 成) {
    set忙(true);
    setErr("");
    setMsg("");
    try {
      const r = await fn();
      setMsg(成(r));
      await load();
    } catch (e) {
      setErr(String(e.message || e));
    } finally {
      set忙(false);
    }
  }

  const 下载址 = () => {
    const q = new URLSearchParams();
    if (筛码.trim()) q.set("类码", 筛码.trim());
    const qs = q.toString();
    return `/api/类码冲突/导出${qs ? `?${qs}` : ""}`;
  };

  const 冲突集 = new Set(
    ((核?.冲突行) || [])
      .filter((r) => r.证型 === "同类冲突" && r.状态 === "在册")
      .map((r) => String(r.类码).toUpperCase())
  );

  return (
    <section>
      <h2 className="块题">类码冲突闸</h2>
      <p className="说明">
        故事从描述符本类码列起笔：同一宿主作用域内同类码不得双占位同时有效；
        第二钉服务端失败闭并落独立冲突行，异类码允许并存。徽章与本页核证同源。
      </p>

      <div className="滤行">
        <input
          value={输码}
          placeholder="按类码过滤，如 08"
          aria-label="类码过滤"
          onChange={(e) => set输码(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") {
              set筛码(输码);
              set筛口(输口);
            }
          }}
        />
        <input
          value={输口}
          placeholder="按口号过滤，如 口乙"
          aria-label="口号过滤"
          onChange={(e) => set输口(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") {
              set筛码(输码);
              set筛口(输口);
            }
          }}
        />
        <button
          className="次"
          type="button"
          onClick={() => {
            set筛码(输码);
            set筛口(输口);
          }}
        >
          核证
        </button>
        <button
          className="次"
          type="button"
          onClick={() => load().catch((e) => setErr(String(e.message || e)))}
        >
          刷新
        </button>
        <a className="小链" href={下载址()}>
          下载冲突行 CSV 样张
        </a>
        <button
          className="次"
          type="button"
          disabled={忙}
          onClick={() =>
            动作(
              () =>
                post("/api/类码冲突/揭证", {
                  类码: 筛码.trim(),
                  证号: "",
                }),
              (r) => `已揭冲突证 ${r.揭掉证} 行（不释占位互斥）`
            )
          }
        >
          揭掉冲突证
        </button>
        <button
          className="次"
          type="button"
          disabled={忙}
          onClick={() =>
            动作(
              () => post("/api/类码清残", {}),
              (r) => `半截类码清残 ${r.清掉数} 枚`
            )
          }
        >
          拉起清残
        </button>
      </div>

      {msg ? <p className="提示">{msg}</p> : null}
      {err ? <p className="提示 错">{err}</p> : null}

      <核证条 核={核} />

      {核 ? (
        <>
          <h3 className="块题" style={{ fontSize: "1rem", marginTop: "1.2rem" }}>
            核证占位列表（类码 / 口号 / 占位）
          </h3>
          <div className="表外">
            <table>
              <thead>
                <tr>
                  <th>类码</th>
                  <th>口号</th>
                  <th>结点号</th>
                  <th>占位号</th>
                  <th>接口序</th>
                  <th>钉时</th>
                </tr>
              </thead>
              <tbody>
                {核.占位列表.length === 0 ? (
                  <tr>
                    <td colSpan={6}>该核证范围内暂无有效占位</td>
                  </tr>
                ) : (
                  核.占位列表.map((r) => (
                    <tr key={r.占位号}>
                      <td>
                        <码徽 码={r.类码} 冲突集={冲突集} 完整={r.类码完整} />
                      </td>
                      <td>{r.口号}</td>
                      <td>{r.结点号}</td>
                      <td>{r.占位号}</td>
                      <td>{r.接口序}</td>
                      <td>{r.钉时}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>

          <h3 className="块题" style={{ fontSize: "1rem", marginTop: "1.2rem" }}>
            类码冲突行（唯一冲突证物化，可按类码过滤）
          </h3>
          <div className="表外">
            <table>
              <thead>
                <tr>
                  <th>证号</th>
                  <th>记时</th>
                  <th>证型</th>
                  <th>错码</th>
                  <th>类码</th>
                  <th>状态</th>
                  <th>先口/占位</th>
                  <th>后口/占位</th>
                  <th>原因</th>
                </tr>
              </thead>
              <tbody>
                {核.冲突行.length === 0 ? (
                  <tr>
                    <td colSpan={9}>暂无冲突行</td>
                  </tr>
                ) : (
                  核.冲突行.map((r) => (
                    <tr key={r.证号}>
                      <td>{r.证号}</td>
                      <td>{r.记时}</td>
                      <td>{r.证型}</td>
                      <td>{r.错码}</td>
                      <td>
                        <码徽 码={r.类码} 冲突集={null} />
                      </td>
                      <td>
                        <span className={r.状态 === "在册" ? "徽破" : "徽通"}>
                          {r.状态}
                        </span>
                      </td>
                      <td>
                        {r.先口号} / {r.先占位号 || "—"}
                      </td>
                      <td>
                        {r.后口号} / {r.后占位号 || "—"}
                      </td>
                      <td className="因格">{r.原因}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>

          <h3 className="块题" style={{ fontSize: "1rem", marginTop: "1.2rem" }}>
            各口水位（严格按口号切分，邻口同类码不串）
          </h3>
          <div className="表外">
            <table>
              <thead>
                <tr>
                  <th>口号</th>
                  <th>口态</th>
                  <th>本口钉数</th>
                  <th>有效类码</th>
                  <th>声明类码</th>
                </tr>
              </thead>
              <tbody>
                {(核.口水位 || []).map((w) => (
                  <tr key={w.口号}>
                    <td>{w.口号}</td>
                    <td>{w.口态}</td>
                    <td>{w.钉数}</td>
                    <td>
                      {(w.类码 || []).length ? (
                        w.类码.map((x) => <码徽 key={x} 码={x} />)
                      ) : (
                        "—"
                      )}
                    </td>
                    <td>{(w.声明类码 || []).join("、") || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      ) : (
        <p className="提示">正在核证…</p>
      )}
    </section>
  );
}
