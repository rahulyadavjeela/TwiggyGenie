import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Twiggy Genie — AI Food Ordering via MCP",
  description: "Order food with AI over MCP. Dietary, allergen & confirmation guardrails enforced.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="antialiased bg-[#0B0D10] text-[#F5F7FA]">{children}</body>
    </html>
  );
}
