import Link from "next/link";
import { Activity, Braces, CircleCheck, Github, Layers3, Terminal } from "lucide-react";
import { Brand } from "./ui";
import WalletPreview from "./wallet-preview";

export default function Landing() {
  return <main className="landing">
    <header className="site-head"><Link href="/"><Brand/></Link><nav><a href="#product">Product</a><a href="#workflow">How it works</a><Link href="/workspace?view=benchmarks">Benchmarks</Link><a href="https://github.com/KeshavKandoi/Falsify#readme">Documentation</a></nav><Link className="button primary" href="/workspace">Launch workspace</Link></header>
    <section className="hero" id="product">
      <div className="hero-copy"><div className="eyebrow"><span/> Specification-driven verification</div>
        <h1>Your tests pass.<br/>Your code can <em>still be wrong.</em></h1>
        <p>Turn software requirements into executable contracts, challenge implementations with symbolic and adversarial testing, and reproduce the failures you find.</p>
        <div className="actions"><Link className="button primary" href="/workspace"><Activity size={17}/>Start verifying</Link><a className="button secondary" href="https://github.com/KeshavKandoi/Falsify"><Github size={17}/>Explore GitHub</a></div>
        <div className="hero-meta"><span><CircleCheck size={15}/> Reviewed contracts</span><span><CircleCheck size={15}/> Isolated replay</span></div>
      </div>
      <WalletPreview/>
    </section>
    <section className="workflow" id="workflow"><div className="workflow-heading"><span className="eyebrow">HOW IT WORKS</span><h2>From requirement to evidence.</h2></div>
      <div className="steps"><article><Braces size={24}/><h3>Review a specification</h3><p>Bind a typed contract to an implementation and approve the exact revision you intend to test.</p></article>
      <article><Layers3 size={24}/><h3>Challenge the code</h3><p>Falsify investigates approved obligations with Z3, boundary analysis, and Hypothesis.</p></article>
      <article><Terminal size={24}/><h3>Replay the failure</h3><p>Inspect concrete inputs and independently reproduced results. Download a regression to keep the evidence.</p></article></div>
      <Link className="inline-link" href="/workspace">Open the workspace</Link>
    </section>
  </main>;
}
