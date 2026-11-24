import DemoTabs from "@/components/demoTabs/DemoTabs";

export const metadata = {
  title: "Live demo | Agentic Demand Forecasting",
};

export default function DemoPage() {
  return (
    <div className="flex flex-col items-center">
      <DemoTabs />
    </div>
  );
}
