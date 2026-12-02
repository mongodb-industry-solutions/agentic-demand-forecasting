import Button from "@leafygreen-ui/button";
import { palette } from "@leafygreen-ui/palette";

import { TEXT_PRIMARY, TEXT_SECONDARY } from "@/lib/const/chart";
import { AI_TOOL_LABELS } from "@/lib/const/liveDemo";
import { formatSales } from "@/lib/utils/forecastChart";
import { describeReactionSpeed, formatSignedPercent } from "@/lib/utils/liveDemo";

const PANEL_STYLE = { background: palette.blue.light3, border: `1px solid ${palette.blue.light2}` };

/**
 * The AI agent's second opinion inside the decision card: loading, error, or its recommendation with
 * its amount and reasons. When it recommends adjusting, the presenter can publish its amount.
 * @param ai state from useAiSuggestion
 * @param prompt the pending prompt, for the current and forecasting agent's forecasts
 * @param isBusy true while the next stretch of the replay is loading
 * @param onDecide called with "adjust", or "custom" and the AI's amount
 */
export default function AiSuggestion({ ai, prompt, isBusy, onDecide }) {
  if (ai.status === "idle") return null;

  if (ai.status === "loading") {
    return (
      <div className="flex items-center gap-2 rounded p-3 text-sm" style={PANEL_STYLE} aria-live="polite">
        <span aria-hidden className="h-2 w-2 animate-pulse rounded-full" style={{ background: palette.blue.base }} />
        The AI agent is reviewing sales history, promotions, holidays, local news, weather, and how faster- or slower-reacting forecasts would do…
      </div>
    );
  }

  if (ai.status === "error") {
    return (
      <p role="alert" className="rounded p-3 text-sm" style={{ ...PANEL_STYLE, color: palette.red.dark2 }}>
        {ai.error}
      </p>
    );
  }

  const { recommendation, forecast, alpha, base_alpha: baseAlpha, confidence, rationale, factors } = ai.suggestion;
  const isAdjust = recommendation === "adjust";
  const change = formatSignedPercent((forecast / prompt.published - 1) * 100);
  // Publishing the forecasting agent's own number is a plain Adjust, so it reads that way in the summary
  const matchesAgent = forecast === Math.round(prompt.agent_forecast);
  const reviewed = ai.suggestion.tools_used.map((name) => AI_TOOL_LABELS[name] ?? name).join(", ");
  const handleUse = () => (matchesAgent ? onDecide("adjust") : onDecide("custom", forecast));

  return (
    <section aria-label="AI Agent suggestion" className="flex flex-col gap-2 rounded p-3 text-sm" style={PANEL_STYLE}>
      <p style={{ color: TEXT_PRIMARY }}>
        <strong style={{ color: palette.blue.dark2 }}>
          AI Agent suggests: {isAdjust ? `Adjust to ${formatSales(forecast)} (${change} vs yours)` : `Hold at ${formatSales(forecast)}`}
        </strong>{" "}
        ({confidence} confidence)
        {recommendation !== prompt.rule_advice && <span style={{ color: TEXT_SECONDARY }}> · differs from the simple rule</span>}
      </p>
      {isAdjust && (
        <p style={{ color: TEXT_SECONDARY }}>
          {matchesAgent ? "Same as the forecasting agent's forecast." : `The forecasting agent suggests ${formatSales(prompt.agent_forecast)}.`}
          {alpha != null &&
            ` Its forecast reacts to recent sales ${describeReactionSpeed(alpha, baseAlpha)} (alpha ${alpha.toFixed(2)} vs. the store's ${baseAlpha.toFixed(2)}).`}
        </p>
      )}
      <p style={{ color: TEXT_PRIMARY }}>{rationale}</p>
      {factors.length > 0 && (
        <ul className="list-disc pl-5" style={{ color: TEXT_SECONDARY }}>
          {factors.map((factor) => (
            <li key={factor}>{factor}</li>
          ))}
        </ul>
      )}
      {isAdjust && (
        <div>
          <Button size="small" variant="primaryOutline" onClick={handleUse} disabled={isBusy}>
            Use AI forecast: {formatSales(forecast)}
          </Button>
        </div>
      )}
      <p className="text-xs" style={{ color: TEXT_SECONDARY }}>
        Advisory: you choose whether to use it.{reviewed && ` Reviewed: ${reviewed}.`} Model: {ai.suggestion.model}.
      </p>
    </section>
  );
}
