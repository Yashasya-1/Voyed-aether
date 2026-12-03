import type { Metadata, Viewport } from "next";
import "./globals.css";
import { THEME_BOOTSTRAP } from "@/lib/theme-bootstrap";

export const metadata: Metadata = {
  title: { default: "Voyed Aether", template: "%s · Voyed Aether" },
  description: "Earth and space infrastructure intelligence by Voyed.",
  robots: { index: false, follow: false },
};

export const viewport: Viewport = { themeColor: [{ media: "(prefers-color-scheme: dark)", color: "#0b0f14" }, { media: "(prefers-color-scheme: light)", color: "#f6f7f9" }], colorScheme: "dark light" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en-GB" data-theme="dark" suppressHydrationWarning>
      <head>
        {/* applies the saved theme before first paint; the only inline script, contains no data */}
        <script dangerouslySetInnerHTML={{ __html: THEME_BOOTSTRAP }} />
      </head>
      <body className="min-h-dvh">
        <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-[100] focus:rounded-md focus:bg-accent-strong focus:px-3 focus:py-2 focus:text-white">Skip to content</a>
        {children}
      </body>
    </html>
  );
}
