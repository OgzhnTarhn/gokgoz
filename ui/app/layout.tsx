import "@fontsource/barlow/latin-ext-400.css";
import "@fontsource/barlow/latin-400.css";
import "@fontsource/barlow/latin-ext-500.css";
import "@fontsource/barlow/latin-500.css";
import "@fontsource/barlow/latin-ext-600.css";
import "@fontsource/barlow/latin-600.css";
import "@fontsource/barlow-semi-condensed/latin-ext-500.css";
import "@fontsource/barlow-semi-condensed/latin-500.css";
import "@fontsource/barlow-semi-condensed/latin-ext-600.css";
import "@fontsource/barlow-semi-condensed/latin-600.css";
import "@fontsource/barlow-semi-condensed/latin-ext-700.css";
import "@fontsource/barlow-semi-condensed/latin-700.css";
import "./tokens.css";
import "./globals.css";
import type { Metadata } from "next";
import type { ReactNode } from "react";

export const metadata: Metadata = {
  title: "Gökgöz: gökyüzü izleme oturumu",
  description: "Kendini geçen uçaklardan kalibre eden gökyüzü kamerasının oturum oynatıcısı.",
};

const tema = `try{var t=localStorage.getItem("tema")}catch(e){}document.documentElement.dataset.theme=t||(matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light")`;

export default function Layout({ children }: { children: ReactNode }) {
  return (
    <html lang="tr" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: tema }} />
      </head>
      <body>{children}</body>
    </html>
  );
}
