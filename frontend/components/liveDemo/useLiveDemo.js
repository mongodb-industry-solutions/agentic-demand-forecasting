"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { getReplay } from "@/lib/actions/replay";
import { DEFAULT_METRIC, DEFAULT_SEED, SEED_MAX } from "@/lib/const/consultantSweep";
import { AUTOPILOT_DELAY_MS, DEFAULT_SPEED, SPEEDS, STATUS } from "@/lib/const/liveDemo";
import { STORE_IDS } from "@/lib/const/stores";
import { getWeekSequence } from "@/lib/utils/liveDemo";

const STEP_MS_BY_SPEED = Object.fromEntries(SPEEDS.map((speed) => [speed.value, speed.stepMs]));

/**
 * State machine for the live demo.
 *
 * The backend replays from the start and returns every week before the next undecided prompt, so the
 * hook keeps the presenter's decisions and re-asks after each one. Each revealed week plays through
 * the weekly loop one step per tick (`phase`), then the next week is revealed; playback stops at a
 * prompt (status AWAITING) until the presenter decides. Changing a setting or restarting discards
 * the run, and a late response from a discarded run is ignored.
 * @returns settings and setters, `status`, `data` (config/rows/pending/summary), `revealed`, `phase`, and the controls
 */
export const useLiveDemo = () => {
  const [storeId, setStoreId] = useState(STORE_IDS[0]);
  const [threshold, setThreshold] = useState(null);
  const [seed, setSeed] = useState(DEFAULT_SEED);
  const [metric, setMetric] = useState(DEFAULT_METRIC);
  const [forecastMode, setForecastMode] = useState("fixed");
  const [speed, setSpeed] = useState(DEFAULT_SPEED);
  const [isAutopilot, setIsAutopilot] = useState(false);
  const [status, setStatus] = useState(STATUS.IDLE);
  const [data, setData] = useState(null);
  const [decisions, setDecisions] = useState([]);
  const [revealed, setRevealed] = useState(0);
  const [phase, setPhase] = useState(0);
  const [error, setError] = useState(null);
  const runId = useRef(0);

  const rows = data?.rows ?? [];
  const pending = data?.pending ?? null;

  const fetchReplay = useCallback(
    (nextDecisions) => {
      const thisRun = runId.current;
      setStatus(STATUS.LOADING);
      getReplay({ storeId, decisions: nextDecisions, threshold, seed, metric, forecastMode })
        .then((result) => {
          if (thisRun !== runId.current) return;
          if (result.error) {
            setError(result.error);
            setStatus(STATUS.IDLE);
            return;
          }
          setError(null);
          setData(result.data);
          setStatus(STATUS.PLAYING);
        })
        .catch(() => {
          if (thisRun !== runId.current) return;
          setError("Request failed");
          setStatus(STATUS.IDLE);
        });
    },
    [storeId, threshold, seed, metric, forecastMode]
  );

  const resetRun = useCallback(() => {
    runId.current += 1;
    setData(null);
    setDecisions([]);
    setRevealed(0);
    setPhase(0);
    setError(null);
    setIsAutopilot(false);
    setStatus(STATUS.IDLE);
  }, []);

  // Play the latest week's loop one step per tick, then reveal the next week; stop at a prompt or the end
  useEffect(() => {
    if (status !== STATUS.PLAYING) return undefined;
    const timer = setTimeout(() => {
      const lastPhase = getWeekSequence(rows, revealed, pending).length - 1;
      if (revealed > 0 && phase < lastPhase) {
        setPhase(phase + 1);
      } else if (revealed < rows.length) {
        setRevealed(revealed + 1);
        setPhase(0);
      } else {
        setStatus(pending ? STATUS.AWAITING : STATUS.DONE);
      }
    }, STEP_MS_BY_SPEED[speed]);
    return () => clearTimeout(timer);
  }, [status, revealed, phase, rows, pending, speed]);

  const handleDecide = useCallback(
    (action, forecast) => {
      if (!pending) return;
      const decision = { week: pending.week_index, action, ...(action === "custom" ? { forecast } : {}) };
      const next = [...decisions, decision];
      setDecisions(next);
      fetchReplay(next);
    },
    [pending, decisions, fetchReplay]
  );

  // "Let the rule decide": answer each prompt with the rule's advice, after a short visible pause
  useEffect(() => {
    if (!isAutopilot || status !== STATUS.AWAITING || !pending) return undefined;
    const timer = setTimeout(() => handleDecide(pending.rule_advice), AUTOPILOT_DELAY_MS);
    return () => clearTimeout(timer);
  }, [isAutopilot, status, pending, handleDecide]);

  // Also used by "Run again", so it clears everything from the previous run, autopilot included
  const handleStart = () => {
    resetRun();
    fetchReplay([]);
  };
  const handlePauseToggle = () =>
    setStatus((current) => (current === STATUS.PLAYING ? STATUS.PAUSED : STATUS.PLAYING));
  // Stepping shows the whole next week at once, with its loop already played through
  const handleStep = () => {
    if (revealed >= rows.length) return;
    setRevealed(revealed + 1);
    setPhase(getWeekSequence(rows, revealed + 1, pending).length - 1);
  };
  const handleAutopilot = () => setIsAutopilot(true);
  const handleReroll = () => {
    resetRun();
    setSeed(Math.floor(Math.random() * (SEED_MAX + 1)));
  };

  // Any setting change starts over, so the numbers on screen always match the settings shown
  const withReset = (setter) => (value) => {
    resetRun();
    setter(value);
  };

  return {
    storeId, setStoreId: withReset(setStoreId),
    threshold, setThreshold: withReset(setThreshold),
    seed, setSeed: withReset(setSeed),
    metric, setMetric: withReset(setMetric),
    forecastMode, setForecastMode: withReset(setForecastMode),
    speed, setSpeed,
    isAutopilot,
    status, data, rows, pending, revealed, phase, decisions, error,
    handleStart, handlePauseToggle, handleStep, handleDecide, handleAutopilot, handleReroll,
    handleRestart: resetRun,
  };
};
