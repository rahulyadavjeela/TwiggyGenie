import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Twiggy Genie — AI Food Ordering Assistant",
  description: "Order food with AI over MCP. Dietary, allergen & confirmation guardrails enforced.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="antialiased bg-[#f8f5f2] text-[#1c1c1c]">{children}</body>
    </html>
  );
}
