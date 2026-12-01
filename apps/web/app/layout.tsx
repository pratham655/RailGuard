import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "RailGuard — Railway Travel Intelligence & Passenger Companion",
  description:
    "Discover trains, track live journeys with verified provenance, explore destinations, and keep loved ones informed effortlessly.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-[#f8fafc] text-slate-900 antialiased selection:bg-sky-600 selection:text-white">
        {children}
      </body>
    </html>
  );
}
