import Button from "@leafygreen-ui/button";

import { TEXT_SECONDARY } from "@/lib/const/chart";
import {
  METRIC_OPTIONS,
  SEED_MAX,
  SEED_MIN,
  THRESHOLD_MAX,
  THRESHOLD_MIN,
  THRESHOLD_STEP,
} from "@/lib/const/consultantSweep";
import { STORE_IDS } from "@/lib/const/stores";

const DEFAULT_TICKS_ID = "consultant-default-threshold";

/**
 * Threshold slider, timing-seed control and deviation-metric toggle for the consultant.
 * @param threshold current threshold in % (the default's value until the viewer moves it)
 * @param defaultThreshold the documented default in %, marked on the slider; null until first load
 * @param seed current jitter seed
 * @param metric "mape" or "bias"
 * @param storeId selected store
 * @param hideStore true when the page already has its own store picker
 * @param stacked true to lay the controls out in one column, e.g. in a narrow side panel
 * @param onStoreChange, onThresholdChange, onSeedChange, onMetricChange, onReroll, onReset change handlers
 */
export default function SweepControls({
  storeId,
  hideStore = false,
  stacked = false,
  onStoreChange,
  threshold,
  defaultThreshold,
  onThresholdChange,
  onReset,
  seed,
  onSeedChange,
  onReroll,
  metric,
  onMetricChange,
}) {
  const handleStore = (event) => onStoreChange(Number(event.target.value));
  const handleThreshold = (event) => onThresholdChange(Number(event.target.value));
  const handleSeed = (event) => {
    const value = Math.round(Number(event.target.value));
    if (Number.isFinite(value)) onSeedChange(Math.min(SEED_MAX, Math.max(SEED_MIN, value)));
  };
  const handleMetric = (event) => onMetricChange(event.target.value);

  const isAtDefault = defaultThreshold == null || threshold === defaultThreshold;

  return (
    <section
      aria-label="Consultant controls"
      className={stacked ? "flex flex-col gap-5" : "grid grid-cols-1 md:grid-cols-3 gap-6"}
    >
      {!hideStore && (
        <div className="flex flex-col gap-1">
          <label className="flex items-center gap-2">
            Store
            <select
              className="border rounded px-2 py-1 font-[inherit]"
              value={storeId}
              onChange={handleStore}
            >
              {STORE_IDS.map((id) => (
                <option key={id} value={id}>
                  {id}
                </option>
              ))}
            </select>
          </label>
        </div>
      )}

      <div className="flex flex-col gap-1">
        <label htmlFor="consultant-threshold" className="font-semibold">
          Miss limit: {threshold == null ? "Set when run starts" : `${threshold.toFixed(1)}%`}
        </label>
        <input
          id="consultant-threshold"
          type="range"
          min={THRESHOLD_MIN}
          max={THRESHOLD_MAX}
          step={THRESHOLD_STEP}
          value={threshold ?? 0}
          disabled={threshold == null}
          list={DEFAULT_TICKS_ID}
          onChange={handleThreshold}
        />
        {defaultThreshold != null && (
          <datalist id={DEFAULT_TICKS_ID}>
            <option value={Math.min(defaultThreshold, THRESHOLD_MAX)} />
          </datalist>
        )}
        <p className="text-sm flex items-center gap-2" style={{ color: TEXT_SECONDARY }}>
          Default for this store: {defaultThreshold == null ? "Set on start" : `${defaultThreshold.toFixed(1)}%`}
          <Button size="xsmall" onClick={onReset} disabled={isAtDefault}>
            Reset
          </Button>
        </p>
        <p className="text-sm" style={{ color: TEXT_SECONDARY }}>
          The consultant only changes the forecast at a monthly review, and only if it has missed by
          more than this.
        </p>
      </div>

      <div className="flex flex-col gap-4">
        <div className="flex flex-col gap-1">
          <label htmlFor="consultant-seed" className="font-semibold">
            Review timing
          </label>
          <div className="flex items-center gap-2">
            <input
              id="consultant-seed"
              type="number"
              className="border rounded px-2 py-1 w-24 font-[inherit]"
              min={SEED_MIN}
              max={SEED_MAX}
              step={1}
              value={seed}
              onChange={handleSeed}
            />
            <Button size="small" onClick={onReroll}>
              Re-roll
            </Button>
          </div>
          <p className="text-sm" style={{ color: TEXT_SECONDARY }}>
            Reviews land a few days early or late, like real ones. Each number gives a different schedule.
          </p>
        </div>

        <fieldset className="flex flex-col gap-1.5">
          <legend className="mb-1 font-semibold">How a miss is measured</legend>
          {METRIC_OPTIONS.map((option) => (
            <label key={option.value} className="flex items-start gap-2">
              <input
                type="radio"
                name="consultant-metric"
                className="mt-1 shrink-0"
                value={option.value}
                checked={metric === option.value}
                onChange={handleMetric}
              />
              <span>
                <span>{option.label}</span>{" "}
                <span className="text-xs" style={{ color: TEXT_SECONDARY }}>
                  ({option.hint})
                </span>
              </span>
            </label>
          ))}
        </fieldset>
      </div>
    </section>
  );
}
