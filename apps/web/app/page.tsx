import Link from "next/link";
import { Github } from "lucide-react";
import { Brand } from "./ui";
import WalletPreview from "./wallet-preview";
import "./homepage.css";

export default function Landing() {
  return (
    <main className="landing">
      <header className="site-head">
        <Link href="/" aria-label="Falsify home"><Brand /></Link>
        <nav aria-label="Main navigation">
          <Link href="/workspace?view=benchmarks">Benchmarks</Link>
          <a href="https://github.com/KeshavKandoi/Falsify#readme">Docs</a>
          <a href="https://github.com/KeshavKandoi/Falsify" aria-label="GitHub"><Github size={19} /></a>
        </nav>
      </header>
      <section className="hero">
        <div className="hero-copy">
          <h1>Your tests pass.<br />Your code can still be wrong.</h1>
          <p>Check Python code against explicit contracts. Find a failing input, then replay it to see exactly where the implementation breaks the contract.</p>
          <div className="actions">
            <Link className="button primary" href="/workspace">Start verifying</Link>
          </div>
        </div>
        <WalletPreview />
      </section>
      <footer className="home-footer">
        <p>Local-first Python verification</p>
        <a href="https://github.com/KeshavKandoi/Falsify/blob/main/LICENSE">MIT License</a>
      </footer>
    </main>
  );
}
