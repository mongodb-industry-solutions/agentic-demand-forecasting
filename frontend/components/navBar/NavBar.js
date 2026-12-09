"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import LeafyGreenProvider from "@leafygreen-ui/leafygreen-provider";
import { palette } from "@leafygreen-ui/palette";
import { Body } from "@leafygreen-ui/typography";

import InfoWizard from "@/components/infoWizard/InfoWizard";

const APP_NAME = "Agentic Demand Forecasting";
const NAV_LINKS = [
  { href: "/", label: "Overview" },
  { href: "/demo", label: "Live demo" },
];
const BASE_FONT_SIZE = 16;
const LINK_FONT_SIZE = 14;

/**
 * Fixed top navigation bar, styled after the track-and-trace demo (LeafyGreen Body, mono font,
 * green selected state) with the "Tell me more" talk track on the right. Pages render below it,
 * so the layout adds top padding for the bar.
 */
export default function Navbar() {
  const pathname = usePathname();

  return (
    <LeafyGreenProvider baseFontSize={BASE_FONT_SIZE}>
      <nav className="w-full bg-white shadow-md fixed top-0 left-0 z-50">
        <div className="absolute left-0 top-0 pl-5 pt-2">
          <Link href="/" className="flex items-center" style={{ height: 40 }}>
            <Body
              className="m-0 p-0 font-mono font-semibold"
              as="span"
              baseFontSize={BASE_FONT_SIZE}
              style={{ color: palette.green.dark2 }}
            >
              {APP_NAME}
            </Body>
          </Link>
        </div>

        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex items-center h-16">
          <div className="w-full flex justify-center">
            <div className="flex space-x-1">
              {NAV_LINKS.map(({ href, label }) => {
                const isSelected = href === "/" ? pathname === "/" : pathname.startsWith(href);
                return (
                  <Link
                    key={href}
                    href={href}
                    className="transition-colors px-3 py-1.5 rounded-md"
                    style={{
                      background: isSelected ? palette.green.light3 : "transparent",
                      border: isSelected
                        ? `1px solid ${palette.green.light2}`
                        : "1px solid transparent",
                    }}
                  >
                    <Body
                      className="m-0 p-0 font-mono"
                      as="span"
                      baseFontSize={LINK_FONT_SIZE}
                      style={{ color: isSelected ? palette.green.dark2 : palette.gray.dark1 }}
                    >
                      {label}
                    </Body>
                  </Link>
                );
              })}
            </div>
          </div>
        </div>

        <div className="absolute right-0 top-0 pr-5 pt-2">
          <InfoWizard />
        </div>
      </nav>
    </LeafyGreenProvider>
  );
}
