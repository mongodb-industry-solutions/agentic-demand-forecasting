"use client";

import { Tab, Tabs } from "@leafygreen-ui/tabs";
import { useState } from "react";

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
  const isClient = useIsClient();

  if (!isClient) {
    return <p className="p-8">Loading…</p>;
  }

  return (
    <div className="w-full px-8">
      <Tabs aria-label="Demo views" selected={selected} setSelected={setSelected}>
        <Tab name="Live demo">
          <LiveDemo />
        </Tab>
        <Tab name="Static results">
          <div className="flex flex-col items-center">
            <ForecastDashboard />
            <ConsultantSweep />
          </div>
        </Tab>
      </Tabs>
    </div>
  );
}
