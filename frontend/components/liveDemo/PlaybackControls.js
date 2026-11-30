import Button from "@leafygreen-ui/button";
import Icon from "@leafygreen-ui/icon";
import { palette } from "@leafygreen-ui/palette";

import { SPEEDS, STATUS } from "@/lib/const/liveDemo";

/**
 * Start, pause and step the replay, change its speed, or restart it. Once the run is over, offers
 * running it again and jumping back to the results.
 * @param status one of STATUS
 * @param speed current speed value
 * @param onStart, onPauseToggle, onStep, onRestart, onSpeedChange, onShowResults handlers
 */
export default function PlaybackControls({
  status,
  speed,
  onStart,
  onPauseToggle,
  onStep,
  onRestart,
  onSpeedChange,
  onShowResults,
}) {
  const handleSpeed = (event) => onSpeedChange(event.target.value);
  const isIdle = status === STATUS.IDLE;
  const isDone = status === STATUS.DONE;
  const isPlaying = status === STATUS.PLAYING;
  const canStep = status === STATUS.PAUSED;

  const renderButtons = () => {
    if (isIdle) {
      return (
        <Button variant="primary" onClick={onStart}>
          Start the demo
        </Button>
      );
    }
    if (isDone) {
      return (
        <>
          <span className="flex items-center gap-1 text-sm font-semibold" style={{ color: palette.green.dark2 }}>
            <Icon glyph="CheckmarkWithCircle" /> Run finished
          </span>
          <Button variant="primary" onClick={onShowResults}>
            See the results
          </Button>
          <Button onClick={onStart}>Run again</Button>
        </>
      );
    }
    return (
      <>
        <Button onClick={onPauseToggle} disabled={status === STATUS.AWAITING || status === STATUS.LOADING}>
          {isPlaying ? "Pause" : "Resume"}
        </Button>
        <Button onClick={onStep} disabled={!canStep}>
          Step one week
        </Button>
        <Button onClick={onRestart}>Restart</Button>
      </>
    );
  };

  return (
    <div className="flex flex-wrap items-center gap-3">
      {renderButtons()}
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
