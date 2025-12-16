export type ElderEvent = {
  event_id: string;
  severity: string;
  router_decision: string;
  planner: string;
  timestamp_utc: string;
};

export const connectEventStream = (
  url: string,
  onEvent: (event: ElderEvent) => void
): (() => void) => {
  const socket = new WebSocket(url);
  socket.onmessage = (message) => {
    try {
      onEvent(JSON.parse(message.data) as ElderEvent);
    } catch (error) {
      console.error("Failed to parse elder event", error);
    }
  };
  return () => socket.close();
};
