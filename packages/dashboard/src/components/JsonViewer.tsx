import JsonView from "@uiw/react-json-view";
import { darkTheme } from "@uiw/react-json-view/dark";

interface JsonViewerProps {
  data: unknown;
  collapsed?: boolean | number;
}

export function JsonViewer({ data, collapsed = 2 }: JsonViewerProps) {
  if (data === null || data === undefined) {
    return <span className="text-text-muted text-sm italic">null</span>;
  }

  if (typeof data !== "object") {
    return <pre className="text-sm text-text-secondary">{String(data)}</pre>;
  }

  return (
    <div className="rounded-lg bg-base p-3 text-sm overflow-auto max-h-96 border border-border">
      <JsonView
        value={data as object}
        style={darkTheme}
        collapsed={collapsed}
        displayDataTypes={false}
        displayObjectSize={true}
        enableClipboard={true}
        shortenTextAfterLength={100}
      />
    </div>
  );
}
