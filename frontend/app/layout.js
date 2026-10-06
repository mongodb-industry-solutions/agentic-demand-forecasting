import "./globals.css";
import { Providers } from "./providers";
import Navbar from "@/components/navBar/NavBar";

export const metadata = {
  title: "Agentic Demand Forecasting",
  description: "Baseline vs agentic demand forecasting around a competitor opening",
};

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <body>
        <Providers>
          <Navbar />
          <main className="pt-16">{children}</main>
        </Providers>
      </body>
    </html>
  );
}
