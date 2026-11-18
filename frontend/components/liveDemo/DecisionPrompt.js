import Button from "@leafygreen-ui/button";
import { palette } from "@leafygreen-ui/palette";

import { TEXT_PRIMARY, TEXT_SECONDARY } from "@/lib/const/chart";
import { formatDate, formatSales } from "@/lib/utils/forecastChart";
import { formatSignedPercent } from "@/lib/utils/liveDemo";

const REASON_TEXT = {
  scheduled: "Monthly review",
  agent_flag: "Agent alert: its event check raised a flag. It suggests reviewing now.",
  agent_gap: "Agent alert: the gap between your published forecast and the agent's next-week forecast is large enough to review.",
};

const ALPHA_REASON = {
  event_flag: "the agent flagged a change",
  sustained_drop: "sales were more than 5% below the store's fitted forecast for at least two consecutive weeks",
};

/**
 * The presenter's decision card: what the forecast has done, what the agent says, what the rule
 * advises, and the two choices. Adjust shows what it would change before it is clicked.
 * @param prompt the replay's pending prompt
 * @param isBusy true while the next stretch of the replay is loading
 * @param onDecide called with "adjust" or "hold"
 * @param onAutopilot called when the presenter wants the rule to decide the rest
 */
export default function DecisionPrompt({ prompt, isBusy, onDecide, onAutopilot }) {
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
          {model.alpha > model.base_alpha
            ? `The agent is using alpha ${model.alpha.toFixed(2)} instead of ${model.base_alpha.toFixed(2)} because ${ALPHA_REASON[model.reason]}. This gives the latest sales more weight.`
            : `The agent is using the store's fitted alpha (${model.base_alpha.toFixed(2)}) for next week.`}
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
        <Button size="small" onClick={onAutopilot} disabled={isBusy}>
          Follow the rule&apos;s advice at all remaining prompts
        </Button>
      </div>
    </section>
  );
}
