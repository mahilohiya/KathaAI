import type { Metadata } from "next";
import { Fraunces, Noto_Sans, Noto_Sans_Devanagari, Noto_Sans_Kannada, Noto_Sans_Tamil } from "next/font/google";
import "./globals.css";

const display = Fraunces({
  variable: "--font-display",
  subsets: ["latin"],
});

const sans = Noto_Sans({
  variable: "--font-sans",
  subsets: ["latin"],
});

const hindi = Noto_Sans_Devanagari({
  variable: "--font-hindi",
  subsets: ["devanagari"],
});

const kannada = Noto_Sans_Kannada({
  variable: "--font-kannada",
  subsets: ["kannada"],
});

const tamil = Noto_Sans_Tamil({
  variable: "--font-tamil",
  subsets: ["tamil"],
});

export const metadata: Metadata = {
  title: "KathaAI",
  description: "Interactive Hindi, Kannada, and Tamil stories for children",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className={`${display.variable} ${sans.variable} ${hindi.variable} ${kannada.variable} ${tamil.variable} h-full antialiased`}
    >
      <body className="flex min-h-full flex-col bg-[#f6ead7] text-[#3f2a20]">{children}</body>
    </html>
  );
}
