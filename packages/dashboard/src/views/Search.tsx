import {
  useState,
  useCallback,
  useEffect,
  useRef,
  type FormEvent,
} from "react";
import { useNavigate } from "react-router-dom";
import { useSearch } from "../api/hooks";
import { useAppStore } from "../stores/app";
import type { SearchResult } from "../api/types";
import {
  forceSimulation,
  forceLink,
  forceManyBody,
  forceCenter,
  forceCollide,
  forceX,
  forceY,
  type SimulationNodeDatum,
  type SimulationLinkDatum,
} from "d3-force";

/* ------------------------------------------------------------------ */
/*  Types                                                              */
/* ------------------------------------------------------------------ */

interface GraphNode extends SimulationNodeDatum {
  id: string;
  type: "query" | "run";
  label: string;
  relevance: number;
  status?: string;
  agentName?: string;
  iterations?: number;
  runId?: string;
  radius: number;
}

interface GraphLink extends SimulationLinkDatum<GraphNode> {
  relevance: number;
  kind: "search" | "delegation";
}

/* ------------------------------------------------------------------ */
/*  Color helpers                                                      */
/* ------------------------------------------------------------------ */

function relevanceColor(score: number): string {
  if (score >= 0.8) return "#34d399"; // emerald-400
  if (score >= 0.5) return "#fbbf24"; // amber-400
  if (score >= 0.2) return "#f97316"; // orange-500
  return "#6b7280"; // gray-500
}

function statusColor(status?: string): string {
  if (status === "success") return "#34d399";
  if (status === "error") return "#f87171";
  return "#fbbf24";
}

/* ------------------------------------------------------------------ */
/*  Main Search View                                                   */
/* ------------------------------------------------------------------ */

export function Search() {
  const [query, setQuery] = useState("");
  const search = useSearch();
  const navigate = useNavigate();
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    const trimmed = query.trim();
    if (!trimmed) return;
    search.mutate({ query: trimmed, limit: 20 });
    setSelectedId(null);
  };

  const results = search.data?.results ?? [];
  const hasSearched = search.isSuccess || search.isError;
  const selected = results.find((r) => r.run_id === selectedId) ?? null;

  return (
    <div className="flex flex-col h-[calc(100vh-2rem)]">
      <h2 className="text-2xl font-bold tracking-tight mb-6">Search</h2>

      <form onSubmit={handleSubmit} className="mb-5">
        <div className="flex gap-3">
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search across all agent interactions..."
            className="flex-1 rounded-xl bg-surface border border-border px-4 py-3 text-base text-text-primary placeholder-text-muted focus:outline-none focus:border-accent-muted focus:ring-1 focus:ring-accent-dim transition-colors"
          />
          <button
            type="submit"
            disabled={search.isPending || !query.trim()}
            className="rounded-xl bg-accent/10 ring-1 ring-inset ring-accent/20 px-6 py-3 text-base font-semibold text-accent hover:bg-accent/20 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
          >
            {search.isPending ? "Searching..." : "Search"}
          </button>
        </div>
      </form>

      {search.isPending && (
        <div className="flex items-center justify-center py-16 flex-1">
          <div className="flex items-center gap-3 text-text-muted">
            <svg className="animate-spin h-5 w-5" fill="none" viewBox="0 0 24 24">
              <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
              <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
            </svg>
            <span className="text-base">Searching across all interactions...</span>
          </div>
        </div>
      )}

      {search.isError && (
        <div className="rounded-xl bg-red-500/5 border border-red-500/20 p-4 text-red-400 text-sm">
          Search failed: {search.error instanceof Error ? search.error.message : "Unknown error"}
        </div>
      )}

      {!hasSearched && !search.isPending && (
        <div className="flex items-center justify-center flex-1">
          <div className="text-center">
            <svg className="mx-auto mb-4 w-12 h-12 text-text-muted opacity-40" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="1"><circle cx="11" cy="11" r="7" /><line x1="16.5" y1="16.5" x2="21" y2="21" /></svg>
            <p className="text-text-secondary text-base">Enter a query to search across all agent interactions</p>
            <p className="text-text-muted text-sm mt-1">Results appear as an interactive force graph</p>
          </div>
        </div>
      )}

      {hasSearched && !search.isPending && !search.isError && results.length === 0 && (
        <div className="text-center py-16 flex-1">
          <p className="text-text-muted text-base">No results found for your query</p>
        </div>
      )}

      {results.length > 0 && !search.isPending && (
        <div className="flex gap-4 flex-1 min-h-0">
          {/* Graph View */}
          <div className="flex-1 min-w-0 rounded-xl border border-border overflow-hidden bg-base relative">
            <ForceGraph
              query={query}
              results={results}
              selectedId={selectedId}
              onSelect={setSelectedId}
            />
          </div>

          {/* Right Panel */}
          <div className="w-[420px] shrink-0 flex flex-col min-h-0">
            <p className="text-sm text-text-muted mb-3">
              {results.length} result{results.length !== 1 ? "s" : ""}
            </p>

            {selected ? (
              <DetailPanel result={selected} navigate={navigate} onClose={() => setSelectedId(null)} />
            ) : (
              <div className="flex-1 overflow-y-auto space-y-2 pr-1">
                {results.map((r) => (
                  <ResultCard key={r.run_id} result={r} onClick={() => setSelectedId(r.run_id)} />
                ))}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  D3 Force Graph (Canvas)                                            */
/* ------------------------------------------------------------------ */

function ForceGraph({
  query,
  results,
  selectedId,
  onSelect,
}: {
  query: string;
  results: SearchResult[];
  selectedId: string | null;
  onSelect: (id: string) => void;
}) {
  const theme = useAppStore((s) => s.theme);
  const themeRef = useRef(theme);
  themeRef.current = theme;
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const containerRef = useRef<HTMLDivElement>(null);
  const simRef = useRef<ReturnType<typeof forceSimulation<GraphNode>> | null>(null);
  const nodesRef = useRef<GraphNode[]>([]);
  const linksRef = useRef<GraphLink[]>([]);
  const hoveredRef = useRef<string | null>(null);
  const dragRef = useRef<{ node: GraphNode; offsetX: number; offsetY: number } | null>(null);
  const transformRef = useRef({ x: 0, y: 0, k: 1 });
  const rafRef = useRef<number>(0);
  const selectedRef = useRef(selectedId);
  selectedRef.current = selectedId;

  // Build graph data
  useEffect(() => {
    const nodes: GraphNode[] = [];
    const links: GraphLink[] = [];

    // Query node (center)
    nodes.push({
      id: "query",
      type: "query",
      label: query.length > 40 ? query.slice(0, 40) + "..." : query,
      relevance: 1,
      radius: 28,
    });

    // Run nodes
    results.forEach((r) => {
      const score = r.relevance_score;
      nodes.push({
        id: r.run_id,
        type: "run",
        label: r.meta?.agent_name ?? "Agent",
        relevance: score,
        status: r.meta?.status,
        agentName: r.meta?.agent_name,
        iterations: r.meta?.iteration_count,
        runId: r.run_id,
        radius: 14 + score * 18,
      });

      links.push({
        source: "query",
        target: r.run_id,
        relevance: score,
        kind: "search",
      });

      // Delegation edges
      if (r.meta?.parent_run_id) {
        const parentExists = results.some((p) => p.run_id === r.meta?.parent_run_id);
        if (parentExists) {
          links.push({
            source: r.meta.parent_run_id,
            target: r.run_id,
            relevance: score,
            kind: "delegation",
          });
        }
      }
    });

    nodesRef.current = nodes;
    linksRef.current = links;

    // Create simulation
    const sim = forceSimulation<GraphNode>(nodes)
      .force(
        "link",
        forceLink<GraphNode, GraphLink>(links)
          .id((d) => d.id)
          .distance((d) => {
            // Higher relevance = closer to query
            const score = d.relevance;
            return score > 0.5 ? 100 + (1 - score) * 150 : 200 + (1 - score) * 100;
          })
          .strength((d) => 0.3 + d.relevance * 0.5),
      )
      .force("charge", forceManyBody().strength(-300).distanceMax(500))
      .force("center", forceCenter(0, 0).strength(0.05))
      .force("collide", forceCollide<GraphNode>().radius((d) => d.radius + 8).strength(0.8))
      .force("x", forceX(0).strength(0.02))
      .force("y", forceY(0).strength(0.02))
      .alphaDecay(0.02)
      .velocityDecay(0.3);

    simRef.current = sim;

    sim.on("tick", () => {
      cancelAnimationFrame(rafRef.current);
      rafRef.current = requestAnimationFrame(() => draw());
    });

    return () => {
      sim.stop();
      cancelAnimationFrame(rafRef.current);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [query, results]);

  // Redraw on selection change
  useEffect(() => {
    draw();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedId]);

  // Redraw on theme change
  useEffect(() => {
    draw();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [theme]);

  // Resize
  useEffect(() => {
    const container = containerRef.current;
    const canvas = canvasRef.current;
    if (!container || !canvas) return;

    const ro = new ResizeObserver(() => {
      const rect = container.getBoundingClientRect();
      const dpr = window.devicePixelRatio || 1;
      canvas.width = rect.width * dpr;
      canvas.height = rect.height * dpr;
      canvas.style.width = `${rect.width}px`;
      canvas.style.height = `${rect.height}px`;
      draw();
    });
    ro.observe(container);
    return () => ro.disconnect();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // ---- Drawing ----
  const draw = useCallback(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const dpr = window.devicePixelRatio || 1;
    const w = canvas.width / dpr;
    const h = canvas.height / dpr;
    const { x: tx, y: ty, k } = transformRef.current;

    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);

    // Theme-aware colors
    const isLight = themeRef.current === "light";
    const bgColor = isLight ? "#f8fafc" : "#0a0b10";
    const dotColor = isLight ? "rgba(15, 23, 42, 0.08)" : "rgba(148, 163, 184, 0.12)";
    const nodeFill = isLight ? "rgba(255, 255, 255, 0.95)" : "rgba(17, 19, 26, 0.9)";
    const labelPrimary = isLight ? "#0f172a" : "#e2e8f0";
    const labelSecondary = isLight ? "#475569" : "#94a3b8";
    const linkLabelHi = isLight ? "rgba(15,23,42,0.9)" : "rgba(226,232,240,0.9)";
    const linkLabelLo = isLight ? "rgba(71,85,105,0.7)" : "rgba(100,116,139,0.7)";

    // Background
    ctx.fillStyle = bgColor;
    ctx.fillRect(0, 0, w, h);

    // Subtle dot grid
    ctx.save();
    ctx.translate(w / 2 + tx, h / 2 + ty);
    ctx.scale(k, k);
    const gridSize = 40;
    const startX = Math.floor((-w / 2 - tx) / k / gridSize) * gridSize - gridSize;
    const endX = Math.ceil((w / 2 - tx) / k / gridSize) * gridSize + gridSize;
    const startY = Math.floor((-h / 2 - ty) / k / gridSize) * gridSize - gridSize;
    const endY = Math.ceil((h / 2 - ty) / k / gridSize) * gridSize + gridSize;
    ctx.fillStyle = dotColor;
    for (let gx = startX; gx <= endX; gx += gridSize) {
      for (let gy = startY; gy <= endY; gy += gridSize) {
        ctx.beginPath();
        ctx.arc(gx, gy, 0.8, 0, Math.PI * 2);
        ctx.fill();
      }
    }

    const nodes = nodesRef.current;
    const links = linksRef.current;
    const hovered = hoveredRef.current;
    const selected = selectedRef.current;

    // Draw links
    for (const link of links) {
      const source = link.source as GraphNode;
      const target = link.target as GraphNode;
      if (source.x == null || target.x == null) continue;

      const isHighlighted =
        hovered === source.id || hovered === target.id ||
        selected === source.id || selected === target.id;

      const alpha = isHighlighted ? 0.8 : 0.15 + link.relevance * 0.35;
      const width = link.kind === "delegation" ? 1.5 : 1 + link.relevance * 2;

      ctx.beginPath();
      ctx.moveTo(source.x, source.y!);
      ctx.lineTo(target.x, target.y!);

      if (link.kind === "delegation") {
        ctx.setLineDash([4, 4]);
        ctx.strokeStyle = `rgba(129, 140, 248, ${alpha})`; // indigo
      } else {
        ctx.setLineDash([]);
        const color = relevanceColor(link.relevance);
        ctx.strokeStyle = withAlpha(color, alpha);
      }
      ctx.lineWidth = width / k;
      ctx.stroke();
      ctx.setLineDash([]);

      // Relevance label on link
      if (link.kind === "search" && (isHighlighted || link.relevance > 0.3)) {
        const mx = (source.x + target.x) / 2;
        const my = (source.y! + target.y!) / 2;
        const pct = Math.round(link.relevance * 100);
        ctx.font = `${10 / k}px "Plus Jakarta Sans", system-ui, sans-serif`;
        ctx.fillStyle = isHighlighted ? linkLabelHi : linkLabelLo;
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillText(`${pct}%`, mx, my);
      }
    }

    // Draw nodes
    for (const node of nodes) {
      if (node.x == null || node.y == null) continue;

      const isHovered = hovered === node.id;
      const isSelected = selected === node.id;
      const r = node.radius / k;

      if (node.type === "query") {
        // Query node: glowing orb
        const glow = ctx.createRadialGradient(node.x, node.y, r * 0.2, node.x, node.y, r * 2.5);
        glow.addColorStop(0, "rgba(6, 182, 212, 0.3)");
        glow.addColorStop(1, "rgba(6, 182, 212, 0)");
        ctx.fillStyle = glow;
        ctx.beginPath();
        ctx.arc(node.x, node.y, r * 2.5, 0, Math.PI * 2);
        ctx.fill();

        // Core
        const core = ctx.createRadialGradient(node.x, node.y, 0, node.x, node.y, r);
        core.addColorStop(0, "#67e8f9");
        core.addColorStop(1, "#06b6d4");
        ctx.fillStyle = core;
        ctx.beginPath();
        ctx.arc(node.x, node.y, r, 0, Math.PI * 2);
        ctx.fill();

        // Label
        ctx.font = `bold ${12 / k}px "Plus Jakarta Sans", system-ui, sans-serif`;
        ctx.fillStyle = "#fff";
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillText(node.label, node.x, node.y);
      } else {
        // Run node: circle with glow
        const color = relevanceColor(node.relevance);
        const sColor = statusColor(node.status);

        // Glow for selected/hovered
        if (isSelected || isHovered) {
          const glow = ctx.createRadialGradient(node.x, node.y, r * 0.5, node.x, node.y, r * 2.2);
          glow.addColorStop(0, withAlpha(color, 0.4));
          glow.addColorStop(1, withAlpha(color, 0));
          ctx.fillStyle = glow;
          ctx.beginPath();
          ctx.arc(node.x, node.y, r * 2.2, 0, Math.PI * 2);
          ctx.fill();
        }

        // Outer ring
        ctx.beginPath();
        ctx.arc(node.x, node.y, r, 0, Math.PI * 2);
        ctx.fillStyle = isSelected ? withAlpha(color, 0.25) : nodeFill;
        ctx.fill();
        ctx.strokeStyle = isSelected ? color : isHovered ? color : withAlpha(color, 0.5);
        ctx.lineWidth = (isSelected || isHovered ? 2.5 : 1.5) / k;
        ctx.stroke();

        // Status dot (top-right)
        const dotR = 4 / k;
        const dotAngle = -Math.PI / 4;
        const dotX = node.x + (r - dotR * 0.5) * Math.cos(dotAngle);
        const dotY = node.y + (r - dotR * 0.5) * Math.sin(dotAngle);
        ctx.beginPath();
        ctx.arc(dotX, dotY, dotR, 0, Math.PI * 2);
        ctx.fillStyle = sColor;
        ctx.fill();

        // Agent name
        ctx.font = `bold ${11 / k}px "Plus Jakarta Sans", system-ui, sans-serif`;
        ctx.fillStyle = isSelected || isHovered ? labelPrimary : labelSecondary;
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillText(node.label, node.x, node.y - 2 / k);

        // Relevance %
        const pct = Math.round(node.relevance * 100);
        ctx.font = `${9 / k}px "Plus Jakarta Sans", system-ui, sans-serif`;
        ctx.fillStyle = withAlpha(color, 0.9);
        ctx.fillText(`${pct}%`, node.x, node.y + 11 / k);
      }
    }

    ctx.restore();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // ---- Interaction helpers ----
  const screenToWorld = useCallback((clientX: number, clientY: number) => {
    const canvas = canvasRef.current!;
    const rect = canvas.getBoundingClientRect();
    const { x: tx, y: ty, k } = transformRef.current;
    const sx = clientX - rect.left;
    const sy = clientY - rect.top;
    const wx = (sx - rect.width / 2 - tx) / k;
    const wy = (sy - rect.height / 2 - ty) / k;
    return { wx, wy };
  }, []);

  const findNodeAt = useCallback(
    (wx: number, wy: number): GraphNode | null => {
      const k = transformRef.current.k;
      // Check in reverse so top-drawn nodes are hit first
      const nodes = nodesRef.current;
      for (let i = nodes.length - 1; i >= 0; i--) {
        const n = nodes[i];
        if (n.x == null || n.y == null) continue;
        const r = n.radius / k;
        const dx = wx - n.x;
        const dy = wy - n.y;
        if (dx * dx + dy * dy < r * r * 1.5) return n;
      }
      return null;
    },
    [],
  );

  // ---- Mouse events ----
  const handleMouseDown = useCallback(
    (e: React.MouseEvent<HTMLCanvasElement>) => {
      const { wx, wy } = screenToWorld(e.clientX, e.clientY);
      const node = findNodeAt(wx, wy);
      if (node) {
        dragRef.current = { node, offsetX: wx - (node.x ?? 0), offsetY: wy - (node.y ?? 0) };
        node.fx = node.x;
        node.fy = node.y;
        simRef.current?.alphaTarget(0.3).restart();
      }
    },
    [screenToWorld, findNodeAt],
  );

  const handleMouseMove = useCallback(
    (e: React.MouseEvent<HTMLCanvasElement>) => {
      const { wx, wy } = screenToWorld(e.clientX, e.clientY);

      if (dragRef.current) {
        const { node, offsetX, offsetY } = dragRef.current;
        node.fx = wx - offsetX;
        node.fy = wy - offsetY;
        draw();
        return;
      }

      const node = findNodeAt(wx, wy);
      const newHovered = node?.id ?? null;
      if (newHovered !== hoveredRef.current) {
        hoveredRef.current = newHovered;
        const canvas = canvasRef.current;
        if (canvas) canvas.style.cursor = newHovered ? "pointer" : "grab";
        draw();
      }
    },
    [screenToWorld, findNodeAt, draw],
  );

  const handleMouseUp = useCallback(() => {
    if (dragRef.current) {
      const { node } = dragRef.current;
      // If it was just a click (no significant drag), select it
      node.fx = null;
      node.fy = null;
      simRef.current?.alphaTarget(0);
      dragRef.current = null;
    }
  }, []);

  const handleClick = useCallback(
    (e: React.MouseEvent<HTMLCanvasElement>) => {
      const { wx, wy } = screenToWorld(e.clientX, e.clientY);
      const node = findNodeAt(wx, wy);
      if (node && node.type === "run") {
        onSelect(node.id);
      }
    },
    [screenToWorld, findNodeAt, onSelect],
  );

  // Zoom
  const handleWheel = useCallback(
    (e: React.WheelEvent<HTMLCanvasElement>) => {
      e.preventDefault();
      const t = transformRef.current;
      const factor = e.deltaY > 0 ? 0.92 : 1.08;
      const newK = Math.max(0.2, Math.min(4, t.k * factor));
      transformRef.current = { ...t, k: newK };
      draw();
    },
    [draw],
  );

  // Pan (middle click or shift+drag on background)
  const panRef = useRef<{ startX: number; startY: number; startTx: number; startTy: number } | null>(null);

  const handlePanStart = useCallback(
    (e: React.MouseEvent<HTMLCanvasElement>) => {
      if (e.button === 1 || (e.button === 0 && !findNodeAt(...Object.values(screenToWorld(e.clientX, e.clientY)) as [number, number]))) {
        const { wx, wy } = screenToWorld(e.clientX, e.clientY);
        const node = findNodeAt(wx, wy);
        if (!node) {
          panRef.current = {
            startX: e.clientX,
            startY: e.clientY,
            startTx: transformRef.current.x,
            startTy: transformRef.current.y,
          };
        }
      }
    },
    [screenToWorld, findNodeAt],
  );

  const handlePanMove = useCallback(
    (e: React.MouseEvent<HTMLCanvasElement>) => {
      if (panRef.current && !dragRef.current) {
        const dx = e.clientX - panRef.current.startX;
        const dy = e.clientY - panRef.current.startY;
        transformRef.current = {
          ...transformRef.current,
          x: panRef.current.startTx + dx,
          y: panRef.current.startTy + dy,
        };
        draw();
      }
    },
    [draw],
  );

  const handlePanEnd = useCallback(() => {
    panRef.current = null;
  }, []);

  return (
    <div ref={containerRef} className="w-full h-full relative">
      <canvas
        ref={canvasRef}
        className="absolute inset-0"
        style={{ cursor: "grab" }}
        onMouseDown={(e) => { handlePanStart(e); handleMouseDown(e); }}
        onMouseMove={(e) => { handlePanMove(e); handleMouseMove(e); }}
        onMouseUp={() => { handlePanEnd(); handleMouseUp(); }}
        onClick={handleClick}
        onWheel={handleWheel}
      />
      {/* Legend */}
      <div className="absolute bottom-4 left-4 bg-surface/80 backdrop-blur border border-border rounded-xl px-3 py-2.5 text-[11px] text-text-muted space-y-1.5">
        <div className="flex items-center gap-2">
          <span className="w-2 h-2 rounded-full bg-cyan-500 inline-block" />
          <span>Query</span>
        </div>
        <div className="flex items-center gap-2">
          <span className="w-2 h-2 rounded-full bg-emerald-400 inline-block" />
          <span>&gt;80% relevance</span>
        </div>
        <div className="flex items-center gap-2">
          <span className="w-2 h-2 rounded-full bg-amber-400 inline-block" />
          <span>50-80%</span>
        </div>
        <div className="flex items-center gap-2">
          <span className="w-2 h-2 rounded-full bg-slate-500 inline-block" />
          <span>&lt;20%</span>
        </div>
      </div>
      {/* Zoom controls */}
      <div className="absolute bottom-4 right-4 flex flex-col gap-1">
        <button
          onClick={() => { transformRef.current = { ...transformRef.current, k: Math.min(4, transformRef.current.k * 1.3) }; draw(); }}
          className="w-7 h-7 rounded-lg bg-surface/80 backdrop-blur border border-border text-text-secondary hover:bg-hover flex items-center justify-center text-sm transition-colors"
        >+</button>
        <button
          onClick={() => { transformRef.current = { ...transformRef.current, k: Math.max(0.2, transformRef.current.k / 1.3) }; draw(); }}
          className="w-7 h-7 rounded-lg bg-surface/80 backdrop-blur border border-border text-text-secondary hover:bg-hover flex items-center justify-center text-sm transition-colors"
        >&minus;</button>
        <button
          onClick={() => { transformRef.current = { x: 0, y: 0, k: 1 }; draw(); }}
          className="w-7 h-7 rounded-lg bg-surface/80 backdrop-blur border border-border text-text-secondary hover:bg-hover flex items-center justify-center text-xs transition-colors"
          title="Reset view"
        >&#x2316;</button>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Result Card                                                        */
/* ------------------------------------------------------------------ */

function ResultCard({ result, onClick }: { result: SearchResult; onClick: () => void }) {
  const pct = Math.round(result.relevance_score * 100);
  const color = relevanceColor(result.relevance_score);

  return (
    <button
      type="button"
      onClick={onClick}
      className="w-full text-left rounded-xl border border-border bg-surface hover:border-border-hover hover:bg-hover p-3 transition-colors cursor-pointer"
    >
      <div className="flex items-center justify-between mb-1">
        <div className="flex items-center gap-2 min-w-0">
          {result.meta?.status && (
            <span className="w-2 h-2 rounded-full shrink-0 inline-block" style={{ backgroundColor: statusColor(result.meta.status) }} />
          )}
          {result.meta?.agent_name && (
            <span className="text-sm font-medium text-text-primary truncate">{result.meta.agent_name}</span>
          )}
        </div>
        <span className="text-xs font-semibold tabular-nums" style={{ color }}>{pct}%</span>
      </div>
      <p className="text-xs text-text-muted font-mono mb-1">{result.run_id.slice(0, 16)}...</p>
      <p className="text-xs text-text-secondary line-clamp-2">{result.snippet}</p>
    </button>
  );
}

/* ------------------------------------------------------------------ */
/*  Detail Panel                                                       */
/* ------------------------------------------------------------------ */

function DetailPanel({
  result,
  navigate,
  onClose,
}: {
  result: SearchResult;
  navigate: ReturnType<typeof useNavigate>;
  onClose: () => void;
}) {
  const meta = result.meta ?? {};

  return (
    <div className="flex-1 overflow-y-auto bg-surface rounded-xl border border-border p-4 space-y-4">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          {meta.agent_name && <span className="text-sm font-semibold text-text-primary">{meta.agent_name}</span>}
          {meta.status && <StatusBadge status={meta.status} />}
        </div>
        <button onClick={onClose} className="text-text-muted hover:text-text-secondary text-xs cursor-pointer transition-colors">Close</button>
      </div>

      <div className="flex gap-4">
        <ScoreMeter label="Relevance" value={result.relevance_score} />
        {meta.vector_score != null && <ScoreMeter label="Vector" value={meta.vector_score} />}
      </div>

      <div className="flex flex-wrap gap-3 text-xs text-text-muted">
        {meta.model && <span>Model: <code className="text-text-secondary font-mono">{meta.model}</code></span>}
        {meta.iteration_count != null && <span>Iterations: {meta.iteration_count}</span>}
        {meta.delegation_level != null && meta.delegation_level > 0 && <span>Depth: {meta.delegation_level}</span>}
        {meta.created_at && <span>{new Date(meta.created_at).toLocaleString()}</span>}
      </div>

      <div>
        <p className="text-[11px] font-semibold uppercase tracking-wider text-text-muted mb-1.5">Input</p>
        <div className="bg-base rounded-lg border border-border p-3 text-sm text-text-secondary max-h-32 overflow-y-auto whitespace-pre-wrap font-mono text-xs">
          {result.snippet || "\u2014"}
        </div>
      </div>

      {meta.output && (
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-wider text-text-muted mb-1.5">Output</p>
          <div className="bg-base rounded-lg border border-border p-3 text-sm text-text-secondary max-h-64 overflow-y-auto whitespace-pre-wrap font-mono text-xs">
            {meta.output}
          </div>
        </div>
      )}

      <div className="pt-3 border-t border-border">
        <p className="text-[11px] font-semibold uppercase tracking-wider text-text-muted mb-1">Run ID</p>
        <code className="text-xs text-text-secondary font-mono block mb-3">{result.run_id}</code>
        <button
          onClick={() => navigate(`/runs/${result.run_id}`)}
          className="text-sm text-accent hover:text-cyan-300 cursor-pointer transition-colors"
        >
          View Full Run Details &rarr;
        </button>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Shared UI                                                          */
/* ------------------------------------------------------------------ */

function StatusBadge({ status }: { status: string }) {
  const cls =
    status === "success"
      ? "bg-emerald-500/10 text-emerald-400 ring-emerald-500/20"
      : status === "error"
        ? "bg-red-500/10 text-red-400 ring-red-500/20"
        : "bg-slate-500/10 text-slate-400 ring-slate-500/20";
  return <span className={`text-[11px] font-medium px-2 py-0.5 rounded-md ring-1 ring-inset ${cls}`}>{status}</span>;
}

function ScoreMeter({ label, value }: { label: string; value: number }) {
  const pct = Math.round(value * 100);
  const barColor =
    pct >= 80 ? "bg-emerald-500" : pct >= 50 ? "bg-amber-500" : "bg-slate-600";
  return (
    <div className="flex-1">
      <div className="flex justify-between text-xs text-text-muted mb-1">
        <span>{label}</span>
        <span className="tabular-nums">{pct}%</span>
      </div>
      <div className="h-1.5 bg-elevated rounded-full overflow-hidden">
        <div className={`h-full ${barColor} rounded-full transition-all`} style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Utility                                                            */
/* ------------------------------------------------------------------ */

function withAlpha(hex: string, alpha: number): string {
  const r = parseInt(hex.slice(1, 3), 16);
  const g = parseInt(hex.slice(3, 5), 16);
  const b = parseInt(hex.slice(5, 7), 16);
  return `rgba(${r},${g},${b},${alpha})`;
}
