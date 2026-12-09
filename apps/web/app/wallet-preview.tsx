"use client";
import { useEffect, useState } from "react";
import { Terminal, Workflow } from "lucide-react";
import type { z } from "zod";
import { api, recordedSchema } from "./client";
import { Code, Evidence } from "./ui";

export default function WalletPreview() {
  const [recorded, setRecorded] = useState<z.infer<typeof recordedSchema>>();
  const [error, setError] = useState("");
  const [source, setSource] = useState(false);
  useEffect(() => {api("demo/recorded", recordedSchema).then(setRecorded).catch((err:Error)=>setError(err.message));}, []);
  return <div className="preview">
    <div className="preview-header"><span className="preview-mark"><Workflow size={17}/> Wallet audit</span><span className="tag">Recorded evidence</span></div>
    {recorded ? <div className="preview-body"><div className="tabstrip"><button className={!source?"active":""} onClick={()=>setSource(false)}>Contract</button><button className={source?"active":""} onClick={()=>setSource(true)}>Python source</button></div>
      <Code file={source?"wallet.py":"withdraw.contract"} language={source?"python":"falsify"} text={(source?recorded.source:recorded.contract).trim()}/>
      <Evidence data={recorded.counterexample} recorded/>
      <div className="preview-foot"><Terminal size={15}/> ./scripts/reproduce-demo.sh</div></div>
      : <p className="empty">{error || "Loading recorded evidence…"}</p>}
  </div>;
}
