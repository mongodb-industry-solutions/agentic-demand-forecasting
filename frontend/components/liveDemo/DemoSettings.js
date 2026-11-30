import { GRID_COLOR, TEXT_SECONDARY } from "@/lib/const/chart";
import { FORECAST_MODES } from "@/lib/const/liveDemo";
import { STORE_IDS } from "@/lib/const/stores";
import SweepControls from "../consultantSweep/SweepControls";

/**
 * Always-visible settings beside the live demo: the store, how the agent's forecast reacts, and the
 * consultant rule's threshold, review timing and miss measure. Any change restarts the run.
 * @param demo state and setters from useLiveDemo
 * @param threshold the threshold in effect (the documented default until the presenter moves it)
 * @param defaultThreshold the documented default, or null until a run has loaded
 */
export default function DemoSettings({ demo, threshold, defaultThreshold }) {
  const handleStoreChange = (event) => demo.setStoreId(Number(event.target.value));
  const handleModeChange = (event) => demo.setForecastMode(event.target.value);
  const handleThresholdReset = () => demo.setThreshold(null);

  return (
    <aside
      aria-label="Demo settings"
      className="flex flex-col gap-5 self-start rounded-lg p-4 text-sm"
      style={{ border: `1px solid ${GRID_COLOR}` }}
    >
      <div className="flex flex-col gap-1">
        <h3 className="text-base font-semibold">Settings</h3>
        <p style={{ color: TEXT_SECONDARY }}>Changing a setting restarts the demo.</p>
      </div>

      <label className="flex flex-col gap-1">
        <span className="font-semibold">Store</span>
        <select className="rounded border px-2 py-1 font-[inherit]" value={demo.storeId} onChange={handleStoreChange}>
          {STORE_IDS.map((id) => (
            <option key={id} value={id}>
              Store {id}
            </option>
          ))}
        </select>
      </label>

      <fieldset className="flex flex-col gap-2">
        <legend className="mb-1 font-semibold">Agent forecast</legend>
        {FORECAST_MODES.map((mode) => (
          <label key={mode.value} className="flex items-start gap-2">
            <input
              type="radio"
              name="forecast-mode"
              className="mt-1"
              value={mode.value}
              checked={demo.forecastMode === mode.value}
              onChange={handleModeChange}
            />
            <span>
              <span className="font-semibold">{mode.label}:</span>{" "}
              <span style={{ color: TEXT_SECONDARY }}>{mode.hint}</span>
            </span>
          </label>
        ))}
      </fieldset>

      <details className="flex flex-col gap-3 pt-2" style={{ borderTop: `1px solid ${GRID_COLOR}` }}>
        <summary className="cursor-pointer select-none font-semibold">
          Advanced rule settings
        </summary>
        <div className="mt-3 flex flex-col gap-4">
          <SweepControls
            stacked
            hideStore
            storeId={demo.storeId}
            onStoreChange={demo.setStoreId}
            threshold={threshold}
            defaultThreshold={defaultThreshold}
            onThresholdChange={demo.setThreshold}
            onReset={handleThresholdReset}
            seed={demo.seed}
            onSeedChange={demo.setSeed}
            onReroll={demo.handleReroll}
            metric={demo.metric}
            onMetricChange={demo.setMetric}
          />
          <p className="text-xs" style={{ color: TEXT_SECONDARY }}>
            The miss limit is the rule Consultant alone follows and also sets when the agent flags a gap
            from your forecast. When Consultant alone adjusts, it switches to the Fixed-alpha reference line.
          </p>
        </div>
      </details>
    </aside>
  );
}
