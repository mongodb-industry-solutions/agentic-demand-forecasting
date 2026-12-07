"use client";

import { Tab, Tabs } from "@leafygreen-ui/tabs";
import { useCallback, useState } from "react";

import { STORE_IDS } from "@/lib/const/stores";
import AdvisorChatbot from "../chatbot/AdvisorChatbot";
import ConsultantSweep from "../consultantSweep/ConsultantSweep";
import ForecastDashboard from "../forecastDashboard/ForecastDashboard";
import LiveDemo from "../liveDemo/LiveDemo";
import { useIsClient } from "./useIsClient";

/**
 * The live demo first; the static results and the consultant sweep stay available in the second tab.
 * Tabs render on the client only: LeafyGreen Tabs makes random ids while rendering, so server HTML
 * would not match what the browser renders.
 */
export default function DemoTabs() {
  const [selected, setSelected] = useState(0);
  const [activeStoreId, setActiveStoreId] = useState(STORE_IDS[0]);
  const [latestSessionRun, setLatestSessionRun] = useState(null);
  const [runsRefreshKey, setRunsRefreshKey] = useState(0);
  const isClient = useIsClient();

  const handleSuggestionReady = useCallback((sessionRun) => {
    if (sessionRun?.threadId) {
      setLatestSessionRun(sessionRun);
    }
    setRunsRefreshKey((count) => count + 1);
  }, []);

  const handleSessionReset = useCallback(() => {
    setLatestSessionRun(null);
  }, []);

  if (!isClient) {
    return <p className="p-8">Loading…</p>;
  }

  return (
    <div className="w-full px-8">
      <Tabs aria-label="Demo views" selected={selected} setSelected={setSelected}>
        <Tab name="Live demo">
          <LiveDemo
            onStoreChange={setActiveStoreId}
            onSuggestionReady={handleSuggestionReady}
            onSessionReset={handleSessionReset}
          />
        </Tab>
        <Tab name="Static results">
          <div className="flex flex-col items-center">
            <ForecastDashboard />
            <ConsultantSweep />
          </div>
        </Tab>
      </Tabs>
      <AdvisorChatbot
        activeStoreId={activeStoreId}
        latestSessionRun={latestSessionRun}
        refreshKey={runsRefreshKey}
      />
    </div>
  );
}
