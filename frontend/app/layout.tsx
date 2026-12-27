import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "TWIGGY GENIE — Your AI Food Ordering Assistant",
  description: "AI-powered food ordering with MCP and strict dietary/allergen guardrails.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="antialiased bg-[#080c17] text-white">{children}</body>
    </html>
  );
}
