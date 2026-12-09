"use client";

import Icon from "@leafygreen-ui/icon";
import { palette } from "@leafygreen-ui/palette";

import { GRID_COLOR, TEXT_PRIMARY, TEXT_SECONDARY } from "@/lib/const/chart";
import { AI_TOOL_LABELS } from "@/lib/const/liveDemo";
import { formatSales } from "@/lib/utils/forecastChart";

const STEP_BADGES = {
  question: { label: "Question", bg: palette.gray.light2, fg: palette.gray.dark3 },
  procedure: { label: "Procedure", bg: palette.green.light3, fg: palette.green.dark2 },
  model: { label: "Reasoning", bg: palette.blue.light3, fg: palette.blue.dark2 },
  tool_call: { label: "Tool call", bg: palette.purple.light3, fg: palette.purple.dark2 },
  tool_result: { label: "Tool result", bg: palette.gray.light3, fg: palette.gray.dark2 },
};

const formatToolLabel = (name) => AI_TOOL_LABELS[name] ?? name;

/**
 * Collapsible panel inside the chatbot drawer showing the selected checkpoint's raw reasoning trace
 * from advisor_checkpoints and advisor_checkpoint_writes.
 */
export default function TracePanel({
  selectedRun,
  trace,
  loading,
  error,
  expanded,
  onToggle,
}) {
  if (!selectedRun) return null;

  const procedure = trace?.selected_procedure ?? selectedRun.selected_procedure;
  const stepCount = trace?.steps?.length ?? selectedRun.step_count ?? 0;

  return (
    <div style={{ borderBottom: `1px solid ${GRID_COLOR}`, background: palette.gray.light3 }}>
      <button
        type="button"
        onClick={onToggle}
        aria-expanded={expanded}
        className="flex w-full cursor-pointer items-center justify-between gap-2 px-3.5 py-2 text-left text-xs font-semibold"
        style={{ color: TEXT_PRIMARY }}
      >
        <span className="flex items-center gap-1.5">
          <Icon
            glyph="ChevronDown"
            size={14}
            className={`transition-transform ${expanded ? "rotate-180" : ""}`}
          />
          <span>Decision trace</span>
          <span className="font-normal" style={{ color: TEXT_SECONDARY }}>
            ({stepCount} {stepCount === 1 ? "step" : "steps"})
          </span>
        </span>
        {procedure?.name && (
          <span
            className="truncate rounded-full px-2 py-0.5 text-[11px] font-medium"
            style={{ background: palette.green.light3, color: palette.green.dark2, border: `1px solid ${palette.green.light2}` }}
            title={`MongoDB procedure: ${procedure.procedure_id}`}
          >
            {procedure.name}
          </span>
        )}
      </button>

      {expanded && (
        <div
          className="flex max-h-56 flex-col gap-2 overflow-y-auto px-3.5 pb-3 text-xs"
          style={{ borderTop: `1px solid ${GRID_COLOR}`, background: palette.white }}
        >
          {loading && (
            <p className="py-2" style={{ color: TEXT_SECONDARY }}>
              Loading checkpoint trace…
            </p>
          )}
          {error && (
            <p role="alert" className="py-2" style={{ color: palette.red.dark2 }}>
              {error}
            </p>
          )}
          {trace && !loading && (
            <>
              <div className="flex flex-wrap gap-x-3 gap-y-1 pt-2 text-[11px]" style={{ color: TEXT_SECONDARY }}>
                {trace.metadata?.store_id != null && <span>Store {trace.metadata.store_id}</span>}
                {trace.metadata?.decision_week != null && <span>Week {trace.metadata.decision_week}</span>}
                {trace.metadata?.model && <span>Model: {trace.metadata.model}</span>}
                {trace.checkpoints_count != null && (
                  <span>
                    {trace.checkpoints_count} checkpoints
                    {trace.writes_count != null ? ` · ${trace.writes_count} writes` : ""}
                  </span>
                )}
              </div>

              <ol className="flex flex-col gap-1.5">
                {trace.steps.map((step, index) => {
                  const badge = STEP_BADGES[step.kind] ?? STEP_BADGES.model;
                  return (
                    <li
                      key={`${step.kind}-${index}`}
                      className="rounded p-2"
                      style={{ border: `1px solid ${GRID_COLOR}`, background: palette.gray.light3 }}
                    >
                      <div className="mb-1 flex flex-wrap items-center gap-1.5">
                        <span
                          className="rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase"
                          style={{ background: badge.bg, color: badge.fg }}
                        >
                          {badge.label}
                        </span>
                        {step.tool && (
                          <span className="font-mono text-[11px] font-semibold" style={{ color: TEXT_PRIMARY }}>
                            {step.tool}
                          </span>
                        )}
                        {step.tool && (
                          <span className="text-[11px]" style={{ color: TEXT_SECONDARY }}>
                            ({formatToolLabel(step.tool)})
                          </span>
                        )}
                      </div>

                      {step.kind === "procedure" && (
                        <div className="flex flex-col gap-0.5" style={{ color: TEXT_PRIMARY }}>
                          <p className="font-semibold">
                            {step.name} <span className="font-mono font-normal">({step.procedure_id})</span>
                          </p>
                          {step.reason && <p style={{ color: TEXT_SECONDARY }}>{step.reason}</p>}
                          {step.tools?.length > 0 && (
                            <p className="font-mono text-[10px]" style={{ color: TEXT_SECONDARY }}>
                              Tools bound: {step.tools.join(", ")}
                            </p>
                          )}
                        </div>
                      )}

                      {(step.kind === "question" || step.kind === "model") && (
                        <p className="whitespace-pre-wrap" style={{ color: TEXT_PRIMARY }}>
                          {step.content}
                        </p>
                      )}

                      {step.kind === "tool_call" && (
                        <pre
                          className="overflow-x-auto whitespace-pre-wrap font-mono text-[10px]"
                          style={{ color: TEXT_SECONDARY }}
                        >
                          {JSON.stringify(step.args)}
                        </pre>
                      )}

                      {step.kind === "tool_result" && (
                        <details>
                          <summary className="cursor-pointer text-[11px]" style={{ color: TEXT_SECONDARY }}>
                            View returned data
                          </summary>
                          <pre
                            className="mt-1 max-h-28 overflow-auto whitespace-pre-wrap font-mono text-[10px]"
                            style={{ color: TEXT_PRIMARY }}
                          >
                            {step.parsed ? JSON.stringify(step.parsed, null, 2) : step.content}
                          </pre>
                        </details>
                      )}
                    </li>
                  );
                })}
              </ol>

              {trace.suggestion && (
                <div
                  className="rounded p-2"
                  style={{ background: palette.blue.light3, border: `1px solid ${palette.blue.light2}` }}
                >
                  <p className="font-semibold" style={{ color: palette.blue.dark2 }}>
                    Final suggestion: {trace.suggestion.recommendation}
                    {trace.suggestion.forecast != null ? ` → ${formatSales(trace.suggestion.forecast)}` : ""} (
                    {trace.suggestion.confidence} confidence)
                  </p>
                  <p className="mt-0.5" style={{ color: TEXT_PRIMARY }}>
                    {trace.suggestion.rationale}
                  </p>
                </div>
              )}
            </>
          )}
        </div>
      )}
    </div>
  );
}
