/**
 * Landing page content. Each capability carries a build status; promote a status only once the
 * capability works in the demo, so the page never claims more than the code does.
 */
export const BUILD_STATUS = {
  DEMO: "demo",
  PARTIAL: "partial",
  NEXT: "next",
};

export const BUILD_STATUS_LABELS = {
  [BUILD_STATUS.DEMO]: "In the demo",
  [BUILD_STATUS.PARTIAL]: "Partly built",
  [BUILD_STATUS.NEXT]: "Next",
};

export const DEMO_PATH = "/demo";

export const HERO = {
  title: "Your forecast updates on schedule. Demand doesn't.",
  body: "The model produces a fresh demand recommendation as new data arrives. An agent watches for a meaningful gap, while planners decide which number becomes the official published forecast.",
  cta: "Try the live demo",
  note: "Replays real weekly sales from two Rossmann stores where a competitor opened nearby.",
};

export const PROBLEM = {
  heading: "A model recommendation is not the same as a published forecast",
  body: [
    "Models may be reviewed quarterly, twice a year, or annually. Agentic models can adjust selected parameters more often as evidence changes.",
    "Separately, planning teams review forecasts on their business schedule and decide the official number to publish.",
    "If demand shifts between reviews, a useful model recommendation can still wait before it becomes an official forecast—or be adopted sooner with agent-assisted human review.",
    "The data needed to notice sooner is often spread across sales history, store records, and event data.",
  ],
};

export const HOW_IT_WORKS = {
  heading: "The model recommends; the planner publishes",
  intro: "The agent can update model recommendations between formal reviews without taking ownership away from the planner.",
  steps: [
    {
      title: "New data arrives",
      body: "A week of sales or a store event lands in MongoDB.",
      status: BUILD_STATUS.PARTIAL,
      note: "The demo replays weekly sales. Change-stream triggers are next.",
    },
    {
      title: "The agent checks the published forecast",
      body: "It compares the model recommendation and published forecast with recent sales and known events.",
      status: BUILD_STATUS.DEMO,
    },
    {
      title: "The agent raises an alarm",
      body: "The alert shows what changed and recommends a new number to publish.",
      status: BUILD_STATUS.DEMO,
      note: "The agent tunes how quickly the suggestion reacts to recent sales.",
    },
    {
      title: "The planner decides",
      body: "Adjust publishes the recommendation, or Hold keeps the current official forecast.",
      status: BUILD_STATUS.PARTIAL,
      note: "Storing decisions in MongoDB is next.",
    },
  ],
};

export const TECHNOLOGIES = {
  heading: "Technologies used",
  intro: "MongoDB keeps the operational data, its context, and the agent's work on one platform.",
  items: [
    {
      title: "MongoDB documents",
      body: "Keep weekly sales, store profiles, and events together, even when each source has a different shape.",
      status: BUILD_STATUS.PARTIAL,
      note: "Weekly sales, store data, and forecast results load into MongoDB today.",
    },
    {
      title: "LangGraph with MongoDB checkpoints",
      body: "Runs the agent's steps and saves each one so it can be reviewed.",
      status: BUILD_STATUS.PARTIAL,
      note: "The live agent's weekly tuning runs on LangGraph. The offline pipeline saves its steps to MongoDB; saving live alerts and decisions is next.",
    },
    {
      title: "MongoDB change streams",
      body: "Start a check as soon as new sales or events arrive, instead of waiting for a scheduled job.",
      status: BUILD_STATUS.NEXT,
    },
    {
      title: "Atlas Vector Search",
      body: "Find similar past situations to support an alarm.",
      status: BUILD_STATUS.NEXT,
    },
  ],
};
