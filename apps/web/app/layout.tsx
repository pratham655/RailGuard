import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "RailGuard — AI Railway Journey Intelligence",
  description:
    "A journey-aware railway assistant that actively protects and assists passengers throughout their train journey.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-[#090d16] text-gray-100 antialiased">
        {children}
      </body>
    </html>
  );
}
