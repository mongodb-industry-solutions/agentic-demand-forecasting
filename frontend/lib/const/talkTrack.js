export const TALK_TRACK = [
  {
    heading: "Instructions and Talk Track",
    content: [
      {
        heading: "Solution Overview",
        body: [
          "Stores sell less when a competitor opens nearby. A sales forecast that was made before that day keeps predicting the old, higher sales, and gets things wrong for years.",
          "This demo compares two forecasts for the same store: one that never finds out about the competitor (the baseline), and one that notices the event and keeps adjusting (the agentic forecast).",
          "The data is real daily sales from Rossmann, a German drugstore chain, for two stores where a competitor opened during the history.",
        ],
      },
      {
        heading: "How to Demo",
        body: [
          "Pick a store at the top of the page. The chart, the numbers and the table all switch to that store.",
          "Gray line: what the store actually sold each week. The vertical line marks the week the competitor opened.",
          "Blue line (baseline): the forecast that never learns about the event. It stays flat and high, far above the real sales.",
          "Green line (agentic): the forecast that adjusts. It follows the real sales down and stays much closer.",
          "The cards show how far off each forecast is. Lower is better, and the green forecast is lower in every card.",
          "The table at the bottom has every weekly number behind the chart.",
        ],
      },
      {
        heading: "Reading the numbers",
        body: [
          "RMSE: the typical miss, in sales units. A smaller number means a better forecast.",
          "MAPE: the typical miss as a percent of what was really sold. 20% means the forecast is usually off by about a fifth.",
          "Normal weeks: the same measures, but only for full six-day weeks. Holiday and short weeks are the hardest to predict, so this shows how each forecast does on an ordinary week.",
        ],
      },
    ],
  },
  {
    heading: "Behind the Scenes",
    content: [
      {
        heading: "The baseline",
        body: [
          "It looks at the weeks before the competitor opened and works out a typical sales level for the store.",
          "Then it predicts that same level for every week afterwards. It never updates, because it has no way to know anything changed.",
          "This is deliberately simple. It stands for a forecast that was set up once and then left alone.",
        ],
      },
      {
        heading: "The agentic forecast",
        body: [
          "It is a small workflow with two steps. Step 1: check whether this store had a competitor opening. Step 2: only if it did, build a forecast that adjusts.",
          "It starts from the same typical level as the baseline. Then, week by week, it moves its estimate a little toward what the store really sold. Each prediction only uses weeks that had already happened, so it never peeks at the answer.",
          "If a store had no competitor opening, the workflow stops after step 1 and makes no forecast.",
          "The steps are fixed. No AI model decides what to do. The explanation layer is a separate piece that can summarize results afterwards.",
        ],
      },
      {
        heading: "What to keep in mind",
        body: [
          "The baseline never updates on purpose. A real forecast would normally be refreshed now and then, so this shows the value of reacting to the event, not the best a forecaster can do.",
          "The green forecast is much closer but not perfect. It reacts slowly at first, and it does not know about holidays or short weeks, which is where its biggest misses are.",
          "The competitor's opening date comes from the store's records. It is looked up, not detected from the sales numbers.",
        ],
      },
    ],
  },
  {
    heading: "Why MongoDB?",
    content: [
      {
        heading: "A saved record of every step",
        body: "After each step, the workflow saves its progress in MongoDB: the store, the event it found, and the forecast it made. Each save is a flexible document, so the workflow's state can hold nested data without a fixed table layout.",
      },
      {
        heading: "Resume and inspect",
        body: "Because progress is stored, a run can be looked at afterwards, step by step, to see what the workflow knew and decided at each point. That kind of audit trail matters when automated steps make decisions.",
      },
    ],
  },
];
