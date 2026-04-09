import { useEffect } from "react";
import { useQueryClient } from "@tanstack/react-query";

export function useSSE(channels: string[] = ["signals", "alerts", "runs", "jobs"]) {
  const queryClient = useQueryClient();

  useEffect(() => {
    const channelParam = channels.join(",");
    const eventSource = new EventSource(`/api/v1/events/stream?channels=${channelParam}`);

    eventSource.addEventListener("signals", () => {
      queryClient.invalidateQueries({ queryKey: ["signals"] });
    });

    eventSource.addEventListener("alerts", () => {
      queryClient.invalidateQueries({ queryKey: ["alerts"] });
    });

    eventSource.addEventListener("runs", () => {
      queryClient.invalidateQueries({ queryKey: ["runs"] });
    });

    eventSource.addEventListener("jobs", () => {
      queryClient.invalidateQueries({ queryKey: ["jobs"] });
    });

    eventSource.onerror = () => {
      // Auto-reconnect is built into EventSource
    };

    return () => eventSource.close();
  }, [channels.join(","), queryClient]);
}
