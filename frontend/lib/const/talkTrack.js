export const TALK_TRACK = [
  {
    heading: "Instructions and Talk Track",
    content: [
      {
        heading: "Solution Overview",
        body: [
          "Stores sell less when a competitor opens nearby. A sales forecast that was made before that day keeps predicting the old, higher sales, and gets things wrong for years.",
          "This demo separates two decisions that are often blended together: the model produces a demand recommendation, and a planner decides which number becomes the official published forecast.",
          "A static model may be reviewed quarterly, twice a year, or annually. An agentic model can adapt selected parameters much more often. In both cases, the planner still owns whether the recommendation is published.",
          "The data is real daily sales from Rossmann, a German drugstore chain, for two stores where a competitor opened during the history.",
        ],
      },
      {
        heading: "Live demo: you are the consultant",
        body: [
          "Press Start. Sales arrive one week at a time. The green line, Agentic Model Recommendation, is the model adapting as evidence arrives. The dotted purple line, Manual Published Forecast, shows a consultant reviewing alone. The thick purple line, Agent-Assisted Published Forecast, is yours.",
          "Every few weeks the demo stops and asks for your call. You see how sales compared with the official forecast and what the agentic model recommends. Adjust publishes the recommendation; Hold keeps the current published number.",
          "The first few reviews are calm weeks, so Hold is usually right. Nothing tells you when something changes: you have to notice it in the numbers, or in the agent's alert.",
          "The agent's help is timing and evidence. It can raise a flag the week something changes and offer a model recommendation, but it does not publish the official forecast without the planner.",
          "If you hold through the change, your line stays stuck high and the typical weekly miss shows the cost. 'Let the simple rule decide the rest' lets the automatic consultant finish the run.",
          "At the end the demo scrolls to the reveal: when the competitor opened, and each of your calls next to what the simple rule said.",
        ],
      },
      {
        heading: "How to Demo (static results tab)",
        body: [
          "Pick a store at the top of the page. The chart, the numbers and the table all switch to that store.",
          "Gray line: what the store actually sold each week. The vertical line marks the week the competitor opened.",
          "Blue line (baseline): the forecast that never learns about the event. It stays flat and high, far above the real sales.",
          "Green line (Agentic Model Recommendation): the model output that adjusts as new evidence arrives.",
          "The cards show how far off each forecast is. Lower is better, and the green forecast is lower in every card.",
          "The table at the bottom has every weekly number behind the chart.",
        ],
      },
      {
        heading: "Try the consultant yourself",
        body: [
          "Below the first chart, a purple line shows a human planner. They review about once a month, and only change the forecast if it has clearly missed. Most real planning works this way.",
          "Move the miss limit slider: this is how big a miss has to be before the planner reacts. The mark on the slider is the starting value, chosen from how noisy the store was before the event, not tuned to look good.",
          "Re-roll the review timing: real reviews are a few days early or late, and each number gives a different schedule.",
          "The chart below the numbers shows the same test run over 30 different timings. The shaded band is the best and worst case. Where the line is flat, the exact threshold does not matter.",
          "The model recommendations do not change when you move the planning controls. Only the published-forecast line is recomputed.",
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
        heading: "Agentic model recommendation",
        body: [
          "It is a small workflow with two steps. Step 1: check whether this store had a competitor opening. Step 2: only if it did, build a forecast that adjusts.",
          "It starts from the same typical level as the baseline. Then, week by week, it moves its estimate a little toward what the store really sold. Each prediction only uses weeks that had already happened, so it never peeks at the answer.",
          "If a store had no competitor opening, the workflow stops after step 1 and makes no forecast.",
          "The model can tune how strongly it reacts to recent sales. That changes its recommendation; it does not automatically change the official published forecast.",
        ],
      },
      {
        heading: "The simulated consultant",
        body: [
          "Same forecasting method as the other two, but it only gets a fresh look roughly every four weeks, and it only changes its forecast if the last month's miss was bigger than a set threshold.",
          "It is not told about the competitor. It reacts only because its forecast has drifted too far from what sold.",
          "It sits between the other two: the baseline never updates, the agentic model can recommend a change every week, and the consultant publishes monthly and only when it matters. Watch out for reacting to noise: set the threshold very low and the planner starts publishing ordinary ups and downs.",
        ],
      },
      {
        heading: "What to keep in mind",
        body: [
          "The baseline never updates on purpose. A real forecast would normally be refreshed now and then, so this shows the value of reacting to the event, not the best a forecaster can do.",
          "The green model recommendation is much closer but not perfect. It reacts slowly at first, and it does not know about holidays or short weeks, which is where its biggest misses are.",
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
