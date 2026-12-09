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
  [BUILD_STATUS.DEMO]: "Built",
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
      status: BUILD_STATUS.DEMO,
      note: "Weekly sales, local news, weather, and agent procedures are stored in MongoDB.",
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
      status: BUILD_STATUS.DEMO,
      note: "Planners can also ask the AI Agent for a second opinion and tune reaction speed (alpha).",
    },
  ],
};

export const TECHNOLOGIES = {
  heading: "Technologies used",
  intro: "MongoDB keeps the operational data, its context, and the agent's work on one platform.",
  items: [
    {
      title: "MongoDB documents",
      body: "Keep weekly sales, store profiles, local events, and agent procedures together, even when each source has a different shape.",
      status: BUILD_STATUS.DEMO,
      note: "Weekly sales, store metadata, simulated news and weather, forecast results, and advisor procedures live in MongoDB.",
    },
    {
      title: "LangGraph with MongoDB checkpoints",
      body: "Runs the agent's steps and saves each one so it can be reviewed.",
      status: BUILD_STATUS.DEMO,
      note: "The adaptive model and AI Advisor run on LangGraph; advisor checkpoints are saved in MongoDB to power the Chatbot and decision trace.",
    },
  ],
};
