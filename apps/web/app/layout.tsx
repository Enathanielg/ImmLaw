import "./globals.css";
import type { ReactNode } from "react";

export const metadata = {
  title: "US Immigration Updates",
  description: "Twice-daily immigration law intelligence with direct source links.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
