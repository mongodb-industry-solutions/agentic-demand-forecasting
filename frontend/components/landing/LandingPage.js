"use client";

import Button from "@leafygreen-ui/button";
import { palette } from "@leafygreen-ui/palette";
import { Body, H1, H2, Overline, Subtitle } from "@leafygreen-ui/typography";

import { DEMO_PATH, HERO, HOW_IT_WORKS, PROBLEM, TECHNOLOGIES } from "@/lib/const/landing";
import StatusBadge from "./StatusBadge";

const TEXT_SECONDARY = { color: palette.gray.dark1 };
const CARD_STYLE = { background: palette.white, border: `1px solid ${palette.gray.light2}` };
const DIVIDER = { borderTop: `1px solid ${palette.gray.light2}` };

/**
 * Title with an optional build status on the right.
 */
function TitleWithStatus({ title, status }) {
  return (
    <div className="flex items-start justify-between gap-2">
      <Subtitle className="min-w-0">{title}</Subtitle>
      {status && (
        <span className="shrink-0">
          <StatusBadge status={status} />
        </span>
      )}
    </div>
  );
}

/**
 * One step of the agent's loop, as a compact bordered card.
 * @param number step number shown above the title
 */
function StepCard({ number, title, status, body, note }) {
  return (
    <div className="flex h-full flex-col gap-1.5 rounded-lg p-4" style={CARD_STYLE}>
      <Overline style={{ color: palette.green.dark2 }}>Step {number}</Overline>
      <TitleWithStatus title={title} status={status} />
      <Body>{body}</Body>
      {note && <p className="text-xs" style={TEXT_SECONDARY}>{note}</p>}
    </div>
  );
}

/**
 * Single-screen overview: the problem, how the agent's alerts work, and the technologies behind
 * them, each capability labeled with its build status. Columns stack on narrow screens.
 */
export default function LandingPage() {
  return (
    <div className="flex min-h-[calc(100vh-4rem)] w-full flex-col">
      <section className="w-full px-8 py-8 lg:px-12" style={{ background: palette.green.light3 }}>
        <div className="flex flex-col gap-6 lg:flex-row lg:items-end lg:justify-between">
          <div className="flex max-w-4xl flex-col gap-3">
            <H1>{HERO.title}</H1>
            <Body baseFontSize={16}>{HERO.body}</Body>
          </div>
          <div className="flex shrink-0 flex-col gap-2 lg:items-end">
            <Button variant="primary" size="large" href={DEMO_PATH}>
              {HERO.cta}
            </Button>
            <p className="max-w-xs text-sm lg:text-right" style={TEXT_SECONDARY}>
              {HERO.note}
            </p>
          </div>
        </div>
      </section>

      <div className="grid w-full flex-1 grid-cols-1 gap-10 px-8 py-8 lg:grid-cols-12 lg:px-12">
        <section className="flex flex-col gap-3 lg:col-span-3">
          <H2>{PROBLEM.heading}</H2>
          {PROBLEM.body.map((paragraph) => (
            <Body key={paragraph}>{paragraph}</Body>
          ))}
        </section>

        <section className="flex flex-col gap-3 lg:col-span-5">
          <H2>{HOW_IT_WORKS.heading}</H2>
          <Body style={TEXT_SECONDARY}>{HOW_IT_WORKS.intro}</Body>
          <ol className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            {HOW_IT_WORKS.steps.map((step, index) => (
              <li key={step.title}>
                <StepCard number={index + 1} {...step} />
              </li>
            ))}
          </ol>
        </section>

        <section className="flex flex-col gap-3 lg:col-span-4">
          <H2>{TECHNOLOGIES.heading}</H2>
          <Body style={TEXT_SECONDARY}>{TECHNOLOGIES.intro}</Body>
          <ul className="flex flex-col">
            {TECHNOLOGIES.items.map((item) => (
              <li key={item.title} className="flex flex-col gap-1 py-3" style={DIVIDER}>
                <TitleWithStatus title={item.title} status={item.status} />
                <Body>{item.body}</Body>
                {item.note && <p className="text-xs" style={TEXT_SECONDARY}>{item.note}</p>}
              </li>
            ))}
          </ul>
        </section>
      </div>
    </div>
  );
}
