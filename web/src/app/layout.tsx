import type { Metadata, Viewport } from "next";
import { Frame } from "@/components/Frame";
import { ChatProvider } from "@/lib/ChatProvider";
import "@fontsource-variable/commissioner";
import "@fontsource-variable/source-serif-4";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "AI Act assistant", template: "%s | AI Act assistant" },
  description: "Questions about the EU AI Act, answered with the article beside the answer.",
};

// The colors of --bar in globals.css.
export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#005767" },
    { media: "(prefers-color-scheme: dark)", color: "#063c47" },
  ],
};

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <ChatProvider>
          <Frame>{children}</Frame>
        </ChatProvider>
      </body>
    </html>
  );
}
