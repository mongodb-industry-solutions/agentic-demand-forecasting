export const TALK_TRACK = [
  {
    heading: "How to Demo",
    content: [
      {
        heading: "The big idea (30-second pitch)",
        body: [
          "This demo replays real weekly sales from two Rossmann stores where a competitor opened nearby. When demand shifts, a forecast left on a fixed schedule stays wrong for months.",
          "Two separate things happen at once: the model produces a demand recommendation, and a human planner decides what becomes the official published forecast.",
          "Traditional models are refreshed only quarterly or yearly; an agentic model adapts weekly as new sales arrive. Either way, the agent never publishes on its own — it watches between reviews, raises alarms early, and brings evidence to the planner.",
        ],
      },
      {
        heading: "Live demo walkthrough",
        body: [
          "Press Start. Sales arrive one week at a time. Gray is actual sales; Green (Agentic Model Recommendation) adapts every week; Dotted purple (Manual Published Forecast) is a planner reviewing alone once a month; Solid purple (Agent-Assisted Published Forecast) is you.",
          "Make your call at each pause: Adjust publishes the model's recommendation, while Hold keeps your current official forecast. The first few weeks are calm, so Hold is usually right.",
          "What is reaction speed (alpha)? Alpha controls how quickly the forecast reacts to recent sales. A higher alpha follows recent changes fast (helpful during a real shift); a lower alpha smooths out one-off ups and downs (like a holiday or promotion).",
          "Ask the AI Agent (optional): click Ask AI Agent for a second opinion backed by sales history, promotions, holidays, simulated local news and weather, and reaction-speed comparisons. You can then Adjust forecast, Adjust parameter (change alpha for future weeks), Adjust both, or Hold.",
          "Open the Chatbot (bottom right): every time you ask the AI Agent, the Chatbot automatically updates with everything known up to that point. Ask why the AI made its call, or expand Decision trace to see the exact steps, tools, and MongoDB procedure it used.",
          "The reveal: at the end, the chart shows when the competitor actually opened and compares your typical weekly miss (RMSE — lower is better) against the manual planner.",
        ],
      },
      {
        heading: "Static results tab",
        body: [
          "Compare the full post-event results for each store using RMSE (typical miss in sales units) and MAPE (typical miss as a percentage), both overall and on normal six-day weeks without holiday distortion.",
          "Use the sliders below the chart to see how sensitive a manual monthly planner is to their miss threshold and review timing — only the published-forecast line changes; the model lines stay fixed.",
        ],
      },
    ],
  },
  {
    heading: "Behind the Scenes",
    content: [
      {
        heading: "Four lines, two layers",
        body: [
          "Baseline and Static Model Recommendation use simple exponential smoothing fit before the shock (Baseline never updates; Static Model updates at a fixed reaction speed).",
          "Agentic Model Recommendation runs a deterministic LangGraph loop that re-tunes its reaction speed (alpha) weekly from recent misses — unless you override alpha with Adjust parameter.",
          "Manual Published Forecast and Agent-Assisted Published Forecast are step lines that only change when a planner decides. The difference is timing (monthly-only vs. early alarms) and evidence.",
        ],
      },
      {
        heading: "AI Agent & MongoDB procedures",
        body: [
          "When you click Ask AI Agent, a LangGraph workflow reads the procedures collection in MongoDB, selects the right procedure for the decision, and binds only that procedure's tools.",
          "Every tool enforces a strict point-in-time cutoff at the decision week so the model can never peek at future sales or news.",
          "Every step — selected procedure, reasoning, tool calls, tool results, and final suggestion — is saved as a LangGraph checkpoint in MongoDB.",
        ],
      },
      {
        heading: "Chatbot & decision trace",
        body: [
          "The bottom-right Chatbot reads those saved checkpoints (advisor_checkpoints and advisor_checkpoint_writes) to explain the advisor's thinking in plain language without inventing numbers.",
        ],
      },
    ],
  },
  {
    heading: "Why MongoDB?",
    content: [
      {
        heading: "One platform for operational data, context, and AI config",
        body: "Weekly sales, store metadata, simulated local news and weather, forecast results, and the agent's procedures catalog all live together as flexible documents — no rigid joins across silos when each source has a different shape.",
      },
      {
        heading: "Built-in agent memory & audit trail",
        body: "langgraph-checkpoint-mongodb saves every reasoning step, tool call, and procedure choice automatically. That gives planners a transparent audit trail, powers the Chatbot and Decision trace viewer, and lets old demo runs expire cleanly using a TTL index on created_at.",
      },
      {
        heading: "Dynamic procedures & point-in-time queries",
        body: "Storing procedure definitions in MongoDB lets teams control which tools an agent can bind without rewriting code, while indexed date-range queries ensure the agent only sees information available up to the decision week.",
      },
    ],
  },
];
