import Button from "@leafygreen-ui/button";

import { SPEEDS, STATUS } from "@/lib/const/liveDemo";

/**
 * Start, pause and step the replay, change its speed, or restart it.
 * @param status one of STATUS
 * @param speed current speed value
 * @param onStart, onPauseToggle, onStep, onRestart, onSpeedChange handlers
 */
export default function PlaybackControls({ status, speed, onStart, onPauseToggle, onStep, onRestart, onSpeedChange }) {
  const handleSpeed = (event) => onSpeedChange(event.target.value);
  const isIdle = status === STATUS.IDLE;
  const isDone = status === STATUS.DONE;
  const isPlaying = status === STATUS.PLAYING;
  const canStep = status === STATUS.PAUSED;

  return (
    <div className="flex flex-wrap items-center gap-3">
      {isIdle ? (
        <Button variant="primary" onClick={onStart}>
          Start the demo
        </Button>
      ) : (
        <>
          <Button onClick={onPauseToggle} disabled={isDone || status === STATUS.AWAITING || status === STATUS.LOADING}>
            {isPlaying ? "Pause" : "Resume"}
          </Button>
          <Button onClick={onStep} disabled={!canStep}>
            Step one week
          </Button>
          <Button onClick={onRestart}>Restart</Button>
        </>
      )}
      <label className="flex items-center gap-2 text-sm">
        Speed
        <select className="border rounded px-2 py-1 font-[inherit]" value={speed} onChange={handleSpeed}>
          {SPEEDS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      </label>
    </div>
  );
}
