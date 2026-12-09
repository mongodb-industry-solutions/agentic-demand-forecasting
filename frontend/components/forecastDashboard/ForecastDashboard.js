"use client";

import { Body, H2 } from "@leafygreen-ui/typography";

import { CHART_HEIGHT, SERIES_BY_KEY, TEXT_SECONDARY } from "@/lib/const/chart";
import { STORE_IDS } from "@/lib/const/stores";
import { formatDate } from "@/lib/utils/forecastChart";
import ForecastChart from "./ForecastChart";
import ForecastTable from "./ForecastTable";
import MetricCards from "./MetricCards";
import { useForecast } from "./useForecast";

/** Store selector, forecast chart, metric cards and table view for the selected store. */
export default function ForecastDashboard() {
  const { storeId, setStoreId, forecast, error, isLoading } = useForecast();

  const handleStoreChange = (event) => {
    setStoreId(Number(event.target.value));
  };

  return (
    <Body as="div" className="flex flex-col gap-4 p-8 w-full max-w-5xl">
      <label className="flex items-center gap-2">
        Store
        <select
          className="border rounded px-2 py-1 font-[inherit]"
          value={storeId}
          onChange={handleStoreChange}
        >
          {STORE_IDS.map((id) => (
            <option key={id} value={id}>
              {id}
            </option>
          ))}
        </select>
      </label>

      <div className="flex flex-col gap-4" style={{ minHeight: CHART_HEIGHT }}>
        {isLoading && <p>Loading…</p>}
        {error && <p role="alert">{error}</p>}
        {forecast && (
          <>
            <header>
              <H2>Weekly sales, store {forecast.store}</H2>
              <p className="text-sm" style={{ color: TEXT_SECONDARY }}>
                Competitor opened {formatDate(forecast.event_date)}. Baseline forecasts from before the
                event and never updates; {SERIES_BY_KEY.agentic.label} keeps learning from each new week.
              </p>
            </header>
            <ForecastChart series={forecast.series} eventDate={forecast.event_date} />
            <MetricCards metrics={forecast.metrics} />
            <ForecastTable series={forecast.series} />
          </>
        )}
      </div>
    </Body>
  );
}
