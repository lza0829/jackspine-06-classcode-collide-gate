import { useCallback, useEffect, useState } from "react";
import { get } from "../api.js";
import { 码徽 } from "./类码闸.jsx";

// 故事线从描述符本「类码」列起笔：类码列置于最前，是本页第一落笔处。
// 类码核证同源：徽章的冲突态只取实时 /api/核证类码，禁止缓存顶替核证。
export default function 描述符本() {
  const [rows, setRows] = useState([]);
  const [核, set核] = useState(null);
  const [err, setErr] = useState("");

  const load = useCallback(async () => {
    setErr("");
    const [描, 证] = await Promise.all([
      get("/api/描述符本"),
      get("/api/核证类码"),
    ]);
    setRows(描);
    set核(证);
  }, []);

  useEffect(() => {
    load().catch((e) => setErr(String(e.message || e)));
  }, [load]);

  const 冲突集 = new Set(
    ((核?.冲突行) || [])
      .filter((r) => r.证型 === "同类冲突" && r.状态 === "在册")
      .map((r) => String(r.类码).trim().toUpperCase())
  );

  return (
    <section>
      <h2 className="块题">描述符本</h2>
      <p className="说明">
        结点对应的厂商 / 产品 / 类码 / 配置摘要。类码列是类码冲突闸的故事起笔；
        徽章与 <code>/api/核证类码</code> 类码核证同源，刷新即重新核证。
      </p>
      <div className="行钮">
        <button
          className="次"
          type="button"
          onClick={() => load().catch((e) => setErr(String(e.message || e)))}
        >
          刷新核证
        </button>
      </div>
      {err ? <p className="提示 错">{err}</p> : null}

      {核 ? (
        <div className="核证条">
          <span>
            类码冲突有无：
            <span className={核.冲突有无 ? "徽破" : "徽通"}>
              {核.冲突有无 ? "有" : "无"}
            </span>
          </span>
          <span>
            核对点：
            {(核.核对点 || []).map((p) => (
              <span
                key={p.点}
                className={`核点 ${p.过 ? "过" : "破"}`}
                title={p.说明}
                style={{ marginLeft: "0.35rem" }}
              >
                {p.过 ? "✓" : "✗"} {p.点}
              </span>
            ))}
          </span>
        </div>
      ) : null}

      <div className="表外">
        <table>
          <thead>
            <tr>
              <th>类码</th>
              <th>结点号</th>
              <th>厂商</th>
              <th>产品</th>
              <th>配置摘要</th>
              <th>世代</th>
              <th>写时</th>
            </tr>
          </thead>
          <tbody>
            {rows.length === 0 ? (
              <tr>
                <td colSpan={7}>暂无行</td>
              </tr>
            ) : (
              rows.map((r) => (
                <tr key={r.结点号}>
                  <td>
                    <码徽 码={r.类码} 冲突集={冲突集} />
                  </td>
                  <td>{r.结点号}</td>
                  <td>{r.厂商}</td>
                  <td>{r.产品}</td>
                  <td>{r.配置摘要}</td>
                  <td>{r.世代}</td>
                  <td>{r.写时}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
