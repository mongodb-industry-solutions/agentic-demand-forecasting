import Button from "@leafygreen-ui/button";
import Icon from "@leafygreen-ui/icon";
import { palette } from "@leafygreen-ui/palette";

import { TEXT_PRIMARY, TEXT_SECONDARY } from "@/lib/const/chart";
import { formatDate, formatSales } from "@/lib/utils/forecastChart";
import { formatSignedPercent } from "@/lib/utils/liveDemo";
import AiSuggestion from "./AiSuggestion";

const REASON_TEXT = {
  scheduled: "Monthly review",
  agent_flag: "Agent alert: its event check raised a flag. It suggests reviewing now.",
  agent_gap: "Agent alert: the gap between your published forecast and the agent's next-week forecast is large enough to review.",
};

/**
 * The presenter's decision card: what the forecast has done, what the agent says, what the rule
 * advises, and the two choices. Adjust shows what it would change before it is clicked.
 * @param prompt the replay's pending prompt
 * @param isBusy true while the next stretch of the replay is loading
 * @param onDecide called with "adjust" or "hold"
 * @param onAutopilot called when the presenter wants the rule to decide the rest
 * @param ai state from useAiSuggestion: the AI agent's second opinion on this decision, with its own amount
 */
export default function DecisionPrompt({ prompt, isBusy, onDecide, onAutopilot, ai }) {
  const handleAdjust = () => onDecide("adjust");
  const handleHold = () => onDecide("hold");
  const ruleSaysAdjust = prompt.rule_advice === "adjust";
  const metricLabel = prompt.metric === "mape" ? "average miss" : "lean";
  // Before the event the agent has not started learning, and right after an Adjust it equals yours.
  const agentAgrees = formatSales(prompt.agent_forecast) === formatSales(prompt.published);
  const model = prompt.agent_model;

  return (
    <section
      aria-label="Your decision"
      className="rounded p-4 flex flex-col gap-3"
      style={{ background: palette.purple.light3, border: `1px solid ${palette.purple.light2}` }}
    >
      <header>
        <h3 className="font-semibold" style={{ color: TEXT_PRIMARY }}>
          Forecast for the week of {formatDate(prompt.week_start)}: your call
        </h3>
        <p className="text-sm" style={{ color: TEXT_SECONDARY }}>
          {REASON_TEXT[prompt.reason]}
        </p>
      </header>

      <dl className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-sm">
        <div>
          <dt style={{ color: TEXT_SECONDARY }}>Your current forecast</dt>
          <dd className="text-xl font-semibold">{formatSales(prompt.published)}</dd>
          <dd style={{ color: TEXT_SECONDARY }}>
            {prompt.weeks_since_last} {prompt.weeks_since_last === 1 ? "week" : "weeks"} since your last call
          </dd>
        </div>
        <div>
          <dt style={{ color: TEXT_SECONDARY }}>Agent&apos;s forecast for next week</dt>
          <dd className="text-xl font-semibold">{formatSales(prompt.agent_forecast)}</dd>
          <dd style={{ color: TEXT_SECONDARY }}>
            {agentAgrees ? "Same as yours, nothing to change" : `${formatSignedPercent(prompt.change_pct_if_adjusted)} vs yours`}
            {prompt.agent_flagged ? ", event flag raised" : ""}
          </dd>
        </div>
        <div>
          <dt style={{ color: TEXT_SECONDARY }}>How far off you have been ({metricLabel})</dt>
          <dd className="text-xl font-semibold">{prompt.drift_pct.toFixed(1)}%</dd>
          <dd style={{ color: TEXT_SECONDARY }}>
            The rule recommends <strong style={{ color: TEXT_PRIMARY }}>{ruleSaysAdjust ? "Adjust" : "Hold"}</strong>{" "}
            for your forecast (threshold: {prompt.threshold_pct.toFixed(1)}%). You can choose either.
          </dd>
        </div>
      </dl>

      {model && (
        <p className="text-sm" style={{ color: TEXT_SECONDARY }}>
          {model.reason === "recent_error"
            ? `The LangGraph agent selected alpha ${model.alpha.toFixed(2)} using candidate forecast errors over the last ${model.scored_weeks} observed weeks. Fitted alpha: ${model.base_alpha.toFixed(2)}. Higher alpha gives recent sales more weight.`
            : `The agent is collecting feedback and keeping the fitted alpha (${model.base_alpha.toFixed(2)}). Candidates need different past predictions before their errors can distinguish them.`}
        </p>
      )}

      <div className="flex flex-wrap items-center gap-3">
        <Button variant="primary" onClick={handleAdjust} disabled={isBusy}>
          {agentAgrees
            ? "Adjust (no change)"
            : `Adjust to ${formatSales(prompt.agent_forecast)} (${formatSignedPercent(prompt.change_pct_if_adjusted)})`}
        </Button>
        <Button onClick={handleHold} disabled={isBusy}>
          Hold at {formatSales(prompt.published)}
        </Button>
        <Button leftGlyph={<Icon glyph="Sparkle" />} onClick={ai.handleAsk} disabled={isBusy || ai.status === "loading"}>
          AI Agent suggestion
        </Button>
        <Button size="small" onClick={onAutopilot} disabled={isBusy}>
          Follow the rule&apos;s advice at all remaining prompts
        </Button>
      </div>

      <AiSuggestion ai={ai} prompt={prompt} isBusy={isBusy} onDecide={onDecide} />
    </section>
  );
}
