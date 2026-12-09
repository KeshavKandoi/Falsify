import type { Metadata } from "next";
import "./style.css";

export const metadata: Metadata = {
  title: "Falsify | Developer verification",
  description: "Turn reviewed requirements into executable checks and reproducible evidence.",
};

export default function Layout({children}: {children: React.ReactNode}) {
  return <html lang="en"><body>{children}</body></html>;
}
