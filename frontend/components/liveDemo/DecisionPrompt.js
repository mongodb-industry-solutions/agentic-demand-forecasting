import Button from "@leafygreen-ui/button";
import Icon from "@leafygreen-ui/icon";
import { palette } from "@leafygreen-ui/palette";

import { LIVE_LABELS, TEXT_PRIMARY, TEXT_SECONDARY } from "@/lib/const/chart";
import { formatDate, formatSales } from "@/lib/utils/forecastChart";
import { describeRecentSales, describeReactionSpeed, formatSignedPercent } from "@/lib/utils/liveDemo";
import AiSuggestion from "./AiSuggestion";

const REASON_TEXT = {
  scheduled: "The monthly review is asking whether to publish a different official forecast.",
  agent_flag: "The agent spotted a shift in this store's sales and flagged it between monthly reviews.",
  agent_gap: "The model's recommendation moved far enough from the published forecast to flag a review.",
};

const CARD_STYLES = {
  alarm: {
    card: { background: palette.red.light3, border: `2px solid ${palette.red.base}` },
    badge: { background: palette.red.base, color: palette.white },
    badgeLabel: "Agent alarm",
    glyph: "Bell",
  },
  review: {
    card: { background: palette.purple.light3, border: `1px solid ${palette.purple.light2}` },
    badge: { background: palette.purple.light2, color: palette.purple.dark2 },
    badgeLabel: "Monthly review",
    glyph: "Calendar",
  },
};

/**
 * The presenter's decision card, in plain words: how sales compared with your forecast, what the
 * agent forecasts, and what Hold and Adjust do. The simple rule's numbers sit in the small print.
 * @param prompt the replay's pending prompt
 * @param rows replay rows so far, used to describe recent sales
 * @param isBusy true while the next stretch of the replay is loading
 * @param onDecide called with "adjust", "hold", or "custom" and an amount
 * @param onAutopilot called when the presenter wants the simple rule to decide the rest
 * @param ai state from useAiSuggestion: the AI agent's second opinion on this decision, with its own amount
 */
export default function DecisionPrompt({ prompt, rows, isBusy, onDecide, onAutopilot, ai }) {
  const handleAdjust = () => onDecide("adjust");
  const handleHold = () => onDecide("hold");
  const isAlarm = prompt.reason === "agent_flag" || prompt.reason === "agent_gap";
  const theme = isAlarm ? CARD_STYLES.alarm : CARD_STYLES.review;
  const ruleAdvice = prompt.rule_advice === "adjust" ? "Adjust" : "Hold";
  const isOverLimit = prompt.rule_advice === "adjust";
  const windowLabel =
    prompt.weeks_since_last === 1
      ? "over the 1 week since your last call"
      : `over the last ${prompt.weeks_since_last} weeks since your last call`;
  const missText =
    prompt.metric === "mape"
      ? `your forecast error (MAPE) is ${prompt.drift_pct.toFixed(1)}% ${windowLabel}`
      : `your misses have leaned ${prompt.drift_pct.toFixed(1)}% to one side ${windowLabel}`;
  // Before the event the agent has not started learning, and right after an Adjust it equals yours.
  const agentAgrees = formatSales(prompt.agent_forecast) === formatSales(prompt.published);
  const change = formatSignedPercent(prompt.change_pct_if_adjusted);
  const recentSales = describeRecentSales(rows, prompt);
  const model = prompt.agent_model;

  const adjustButton = (
    <Button variant={agentAgrees ? "default" : "primary"} onClick={handleAdjust} disabled={isBusy}>
      {agentAgrees
        ? "Adjust & publish (no change)"
        : `Adjust & publish ${formatSales(prompt.agent_forecast)} (${change})`}
    </Button>
  );
  const holdButton = (
    <Button variant={agentAgrees ? "primary" : "default"} onClick={handleHold} disabled={isBusy}>
      Hold at {formatSales(prompt.published)}
    </Button>
  );

  return (
    <section
      aria-label="Your decision"
      className="flex flex-col gap-2.5 rounded-lg p-3.5"
      style={theme.card}
    >
      <header className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span
            className="inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold"
            style={theme.badge}
          >
            <Icon glyph={theme.glyph} size={14} />
            {theme.badgeLabel}
          </span>
          <h3 className="font-semibold" style={{ color: TEXT_PRIMARY }}>
            Your call: publish the forecast for {formatDate(prompt.week_start)} (Week {prompt.week_index + 1})
          </h3>
        </div>
        <span className="text-xs font-medium" style={{ color: palette.purple.dark2 }}>
          {LIVE_LABELS.assisted}
        </span>
      </header>

      {REASON_TEXT[prompt.reason] && (
        <p className="text-sm" style={{ color: TEXT_SECONDARY }}>
          {REASON_TEXT[prompt.reason]}
        </p>
      )}

      <p className="text-sm" style={{ color: TEXT_PRIMARY }}>
        {recentSales && <strong>{recentSales} </strong>}
        {agentAgrees
          ? "The agentic model recommendation matches the published forecast, so Adjust would change nothing."
          : `The agentic model recommends ${formatSales(prompt.agent_forecast)} for next week (${change} vs. the published ${formatSales(prompt.published)}).`}
      </p>
      <p className="text-xs" style={{ color: TEXT_SECONDARY }}>
        Adjust makes the recommendation official for future weeks. Hold keeps the current published
        forecast. Neither action changes the underlying model.
      </p>

      <ul className="flex flex-col gap-1 text-xs" style={{ color: TEXT_SECONDARY }}>
        <li>
          Simple rule: <strong style={{ color: TEXT_PRIMARY }}>{ruleAdvice}</strong> — {missText},{" "}
          {isOverLimit ? "over" : "within"} its {prompt.threshold_pct.toFixed(1)}% limit.
          {isAlarm && ` (${LIVE_LABELS.alone} checks on its own monthly schedule, not on alarms.)`}
        </li>
        {model && (
          <li>
            {model.reason === "manual_override"
              ? `The model's reaction speed is set to alpha ${model.alpha.toFixed(2)} (override from the store's ${model.base_alpha.toFixed(2)}).`
              : model.reason === "recent_error"
                ? `The agent is reacting to recent sales ${describeReactionSpeed(model.alpha, model.base_alpha)} (alpha ${model.alpha.toFixed(2)} vs. the store's ${model.base_alpha.toFixed(2)}), because that missed least over the last ${model.scored_weeks} weeks.`
                : `The agent reacts to recent sales at the store's usual speed (alpha ${model.base_alpha.toFixed(2)}) until it has enough weeks to compare.`}
          </li>
        )}
      </ul>

      <div className="flex flex-wrap items-center gap-2.5">
        {agentAgrees ? (
          <>
            {holdButton}
            {adjustButton}
          </>
        ) : (
          <>
            {adjustButton}
            {holdButton}
          </>
        )}
        <Button leftGlyph={<Icon glyph="Sparkle" />} onClick={ai.handleAsk} disabled={isBusy || ai.status === "loading"}>
          Ask AI Agent
        </Button>
        <Button size="small" onClick={onAutopilot} disabled={isBusy}>
          Let the simple rule decide the rest
        </Button>
      </div>

      <AiSuggestion ai={ai} prompt={prompt} isBusy={isBusy} onDecide={onDecide} />
    </section>
  );
}
