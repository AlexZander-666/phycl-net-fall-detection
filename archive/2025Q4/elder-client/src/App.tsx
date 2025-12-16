import { useEffect, useState } from "react";
import { createSessionKit, type SessionResult } from "@v2/session-kit";
import { logTelemetry } from "@v2/logging";
import { connectEventStream, type ElderEvent } from "./eventStream";
import { playCaregiverCue, simulateWakeWord } from "./voice";

const sessionKit =
  import.meta.env.VITE_AGENT_SESSION_URL && import.meta.env.VITE_KEYCLOAK_BASE_URL
    ? createSessionKit({
        keycloakBaseUrl: import.meta.env.VITE_KEYCLOAK_BASE_URL,
        clientId: import.meta.env.VITE_KEYCLOAK_CLIENT_ID ?? "elder-client",
        realm: import.meta.env.VITE_KEYCLOAK_REALM ?? "elder-companion",
        apiBaseUrl: import.meta.env.VITE_AGENT_SESSION_URL.replace("/agent/v1/session", ""),
        sessionEndpoint: "/agent/v1/session"
      })
    : null;

export default function App() {
  const [session, setSession] = useState<SessionResult | null>(null);
  const [event, setEvent] = useState<ElderEvent | null>(null);
  const [wakeWordDetected, setWakeWordDetected] = useState(false);
  const [disclaimerAccepted, setDisclaimerAccepted] = useState(false);
  const [caregiverStatus, setCaregiverStatus] = useState("idle");

  useEffect(() => {
    const fallback: SessionResult = {
      session_id: "demo-session",
      planner: "Care Routine",
      router_decision: "Care Routine",
      rag_ok: true,
      expires_at: new Date(Date.now() + 30 * 60 * 1000).toISOString()
    };
    if (!sessionKit) {
      setSession(fallback);
      return;
    }
    sessionKit
      .createSession("DEMO_TOKEN", {
        caregiver_id: "elder-client",
        locale: "zh-CN",
        capabilities: ["voice", "alerts"]
      })
      .then((result) => {
        setSession(result);
        logTelemetry({
          level: "info",
          message: "Elder session ready",
          fields: { planner: result.planner }
        });
      })
      .catch(() => {
        setSession(fallback);
        logTelemetry({ level: "warn", message: "Elder session fallback" });
      });
  }, []);
  useEffect(() => {
    if (!import.meta.env.VITE_EVENT_STREAM) return;
    const unsubscribe = connectEventStream(import.meta.env.VITE_EVENT_STREAM, (incoming) => {
      setEvent(incoming);
      logTelemetry({
        level: "info",
        message: "Elder received event",
        fields: { event_id: incoming.event_id, severity: incoming.severity }
      });
    });
    return unsubscribe;
  }, []);
  useEffect(() => {
    const cancel = simulateWakeWord(() => setWakeWordDetected(true));
    return cancel;
  }, []);

  const handleCaregiverCall = () => {
    setCaregiverStatus("calling");
    playCaregiverCue("Starting caregiver WebRTC bridge");
    logTelemetry({ level: "info", message: "Caregiver call initiated" });
    setTimeout(() => {
      setCaregiverStatus("connected");
      logTelemetry({ level: "info", message: "Caregiver call connected" });
    }, 600);
  };

  return (
    <div style={{ padding: 24, fontFamily: "Inter, system-ui, sans-serif" }}>
      <h1>老人端客户端</h1>
      <p>本地 Agent Runtime 输出（router_decision / planner / rag_ok）在此显示。</p>
      {!session ? (
        <p>等待 Agent Runtime 响应...</p>
      ) : (
        <div style={{ marginTop: 16 }}>
          <p>Session: {session.session_id}</p>
          <p>Planner: {session.planner}</p>
          <p>Router: {session.router_decision}</p>
          <p>Safe-RAG: {session.rag_ok ? "通过" : "拦截"}</p>
        </div>
      )}
      <section style={{ marginTop: 32 }}>
        <h2>本地实时事件</h2>
        {event ? (
          <pre>{JSON.stringify(event, null, 2)}</pre>
        ) : (
          <p>尚未收到 edge.events 推送。</p>
        )}
      </section>
      <section style={{ marginTop: 32 }}>
        <h2>语音唤醒</h2>
        <p>状态：{wakeWordDetected ? "已唤醒" : "等待唤醒词 “你好伴伴”"}</p>
        <button onClick={() => setWakeWordDetected((prev) => !prev)}>模拟唤醒</button>
      </section>
      <section style={{ marginTop: 32 }}>
        <h2>确认对话 & 免责声明</h2>
        <p>系统提示：本产品非医疗器械，建议结合医生意见。</p>
        <label>
          <input
            type="checkbox"
            checked={disclaimerAccepted}
            onChange={(event) => setDisclaimerAccepted(event.target.checked)}
          />
          已阅读并知晓上述提示
        </label>
      </section>
      <section style={{ marginTop: 32 }}>
        <h2>照护人呼叫 / 灯光提示</h2>
        <p>当前状态：{caregiverStatus}</p>
        <button disabled={!disclaimerAccepted} onClick={handleCaregiverCall}>
          触发照护人呼叫
        </button>
        <button
          style={{ marginLeft: 16 }}
          onClick={() => playCaregiverCue("Playing calming light + audio cue")}
        >
          播放灯光/音频提示
        </button>
      </section>
    </div>
  );
}
