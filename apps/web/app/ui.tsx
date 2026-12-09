"use client";
import { useState } from "react";
import { Braces, Check, Copy, Fingerprint, Terminal } from "lucide-react";
import type { z } from "zod";
import { codeValue, evidenceSchema } from "./client";

export function Brand() {
  return <span className="brand"><span className="brand-icon"><Fingerprint size={21}/></span>Falsify</span>;
}

export function CopyButton({text}: {text: string}) {
  const [copied,setCopied] = useState(false);
  return <button className="icon-btn" aria-label={copied ? "Copied" : "Copy"} onClick={async () => {
    try { await navigator.clipboard.writeText(text); setCopied(true); } catch { setCopied(false); }
  }}>{copied ? <Check size={15}/> : <Copy size={15}/>}</button>;
}

export function Code({text, file, language="python"}: {text:string; file:string; language?:string}) {
  return <div className="code-block"><div className="code-top"><span><Braces size={15}/>{file}</span><span className="subtle">{language}<CopyButton text={text}/></span></div>
      <pre>{text.split("\n").map((line,i) => <span className="code-line" key={i}><span className="number">{i+1}</span><code>{line.split(/(\b(?:def|if|return|ensures|input|contract|domain|result|implies|int)\b)/g).map((part,j)=>
        <span className={j % 2 ? "keyword" : undefined} key={j}>{part}</span>)}</code></span>)}</pre></div>;
}

export function Evidence({data, recorded}: {data:z.infer<typeof evidenceSchema>; recorded:boolean}) {
  return <section className="evidence">
    <div className="evidence-title"><span className="status-dot"/><span>Confirmed violation</span><span className="tag">{recorded ? "Recorded" : "Docker replay"}</span></div>
    <h3>{data.target}</h3><p>{data.requirement}</p>
    <div className="values"><div><span>Expected</span><strong>{data.expected_result == null ? "See contract" : codeValue(data.expected_result)}</strong></div><div><span>Observed</span><strong className="error-text">{codeValue(data.actual_result ?? data.actual)}</strong></div></div>
    <div className="input-line"><Terminal size={15}/>{Object.entries(data.inputs).map(([key,value]) => `${key}=${codeValue(value)}`).join("  ·  ")}</div>
  </section>;
}
