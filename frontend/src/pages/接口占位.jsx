import { useCallback, useEffect, useState } from "react";
import { get, post } from "../api.js";
import { 码徽 } from "./类码闸.jsx";

// 接口占位页展示类码列；类码徽章与 /api/核证类码 类码核证同源，
// 每次加载/刷新都实时核证，不用缓存顶替。
export default function 接口占位() {
  const [rows, setRows] = useState([]);
  const [核, set核] = useState(null);
  const [err, setErr] = useState("");
  const [msg, setMsg] = useState("");

  const load = useCallback(async () => {
    const [占, 证] = await Promise.all([
      get("/api/接口占位"),
      get("/api/核证类码"),
    ]);
    setRows(占);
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
  // 以核证占位列表为徽章核证源（按占位号同源对齐）
  const 核证占 = new Map(((核?.占位列表) || []).map((r) => [r.占位号, r]));

  return (
    <section>
      <h2 className="块题">接口占位</h2>
      <p className="说明">
        钉住接口序才能用设备；释钉后才允许净拔。类码列受类码冲突闸互斥：
        同类码第二钉服务端红并落冲突证，徽章实时核证、禁缓存顶替。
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
      {msg ? <p className="提示">{msg}</p> : null}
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
              <th>占位号</th>
              <th>结点号</th>
              <th>口号</th>
              <th>接口序</th>
              <th>态</th>
              <th>幂等键</th>
              <th>钉时</th>
              <th>释时</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            {rows.length === 0 ? (
              <tr>
                <td colSpan={10}>暂无行</td>
              </tr>
            ) : (
              rows.map((r) => {
                const 证项 = r.态 === "钉" ? 核证占.get(r.占位号) : null;
                const 徽章码 = 证项 ? 证项.类码 : r.类码;
                return (
                  <tr key={r.占位号}>
                    <td>
                      <码徽
                        码={徽章码}
                        冲突集={冲突集}
                        完整={证项 ? 证项.类码完整 : undefined}
                      />
                    </td>
                    <td>{r.占位号}</td>
                    <td>{r.结点号}</td>
                    <td>{r.口号}</td>
                    <td>{r.接口序}</td>
                    <td>
                      <span className={r.态 === "钉" ? "徽通" : ""}>{r.态}</span>
                    </td>
                    <td>{r.幂等键 || "—"}</td>
                    <td>{r.钉时}</td>
                    <td>{r.释时 || "—"}</td>
                    <td>
                      {r.态 === "钉" ? (
                        <button
                          type="button"
                          onClick={async () => {
                            setErr("");
                            try {
                              await post(`/api/释占位/${r.占位号}`);
                              setMsg(`已释 ${r.占位号}`);
                              await load();
                            } catch (e) {
                              setErr(String(e.message || e));
                            }
                          }}
                        >
                          释钉
                        </button>
                      ) : (
                        "—"
                      )}
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
