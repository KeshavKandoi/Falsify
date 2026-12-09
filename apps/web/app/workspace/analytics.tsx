"use client";
import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Background, BackgroundVariant, Controls, ReactFlow } from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { z } from "zod";
import { api } from "../client";

const metric = z.object({defects_found:z.number(), used_slots:z.number(), first_round_defects:z.number()});
const benchmark = z.object({
  fixtures:z.number(), implementations:z.number(), splits:z.object({heldout:z.object({
    budgeted_investigation:z.record(z.string(),metric),
    retrieval:z.object({metrics:z.record(z.string(),z.object({recall_at_5:z.number(),mrr_at_6:z.number()}))}),
  })}),
});
export const mutants = z.object({
  killed:z.number(), denominator:z.number(), excluded:z.number(),
  status_counts:z.record(z.string(),z.number()),
  mutants:z.array(z.object({status:z.string(),before:z.string(),after:z.string(),explanation:z.string().nullable().optional()})),
});
type Mutation = z.infer<typeof mutants>;

export function Benchmarks() {
  const [data,setData]=useState<z.infer<typeof benchmark>>();
  const [error,setError]=useState("");
  useEffect(()=>{api("benchmarks",benchmark).then(setData).catch((e:Error)=>setError(e.message));},[]);
  if (!data) return <p className="empty">{error || "Loading committed benchmark records…"}</p>;
  const heldout=data.splits.heldout;
  const bars=Object.entries(heldout.budgeted_investigation).map(([name,row])=>({
    name, round1:row.first_round_defects, total:row.defects_found,
  }));
  return <div className="analytics"><header><span className="eyebrow">RECORDED BENCHMARK</span><h2>Verification benchmarks</h2>
    <p>{data.fixtures} fixture pairs · {data.implementations} implementations</p></header>
    <section className="panel chart"><h3>Held-out defects found</h3><p>Two rounds with equal target budgets.</p><div className="legend"><i/> First round <i/> After two rounds</div>
    <ResponsiveContainer width="100%" height={250}><BarChart data={bars} margin={{left:-25,top:10}}><CartesianGrid vertical={false} stroke="#293142"/>
      <XAxis dataKey="name" stroke="#a7b3c7"/><YAxis allowDecimals={false} stroke="#a7b3c7" domain={[0,11]}/><Tooltip cursor={{fill:"#22283a"}} contentStyle={{background:"#181f29",border:"1px solid #353e52",borderRadius:8}}/>
      <Bar name="First round" dataKey="round1" fill="#5b5294" radius={[4,4,0,0]}/><Bar name="After two rounds" dataKey="total" fill="#b29aff" radius={[4,4,0,0]}/></BarChart></ResponsiveContainer></section>
    <section className="panel"><h3>Retrieval quality</h3><div className="table-scroll"><table><thead><tr><th>Strategy</th><th>Recall@5</th><th>MRR@6</th></tr></thead>
    <tbody>{Object.entries(heldout.retrieval.metrics).map(([name,v])=><tr key={name}><td>{name.replaceAll("_"," ")}</td><td>{(v.recall_at_5*100).toFixed(1)}%</td><td>{v.mrr_at_6.toFixed(3)}</td></tr>)}</tbody></table></div></section></div>;
}

export function Mutations({live}: {live?:Mutation}) {
  const [data,setData] = useState<Mutation>();
  const [error,setError] = useState("");
  useEffect(()=>{api("mutation-baseline",z.object({expanded_after:mutants})).then(value=>setData(value.expanded_after)).catch((e:Error)=>setError(e.message));},[]);
  const result=live ?? data;
  if (!result) return <p className="empty">{error || "Loading mutation evidence…"}</p>;
  return <div className="analytics"><header><span className="eyebrow">{live?"FIXTURE EXECUTION":"RECORDED WALLET RUN"}</span><h2>Mutation analysis</h2>
    <p>{result.killed} killed / {result.denominator} eligible · {result.excluded} excluded</p></header>
    <section className="panel table-scroll"><table><thead><tr><th>Mutation</th><th>Outcome</th></tr></thead><tbody>
      {result.mutants.map((row,i)=><tr key={i}><td><code>{row.before}</code><br/><code className="subtle">{row.after}</code>{row.explanation && <p>{row.explanation}</p>}</td><td>{row.status.replaceAll("_"," ")}</td></tr>)}</tbody></table></section></div>;
}

export function Graph({repository}: {repository:string}) {
  const [data,setData]=useState<{nodes:string[];edges:[string,string][]}>();
  const [error,setError]=useState("");
  useEffect(()=>{api(`repositories/${repository}/graph`,z.object({nodes:z.array(z.string()),edges:z.array(z.tuple([z.string(),z.string()]))})).then(setData).catch((e:Error)=>setError(e.message));},[repository]);
  if (!data) return <p className="empty">{error || "Loading code graph…"}</p>;
  return <div className="graph"><ReactFlow colorMode="dark" fitView nodes={data.nodes.map((id,i)=>({
    id, position:{x:(i%3)*230,y:Math.floor(i/3)*100}, data:{label:id}, style:{width:200,fontSize:12},
  }))} edges={data.edges.map(([source,target])=>({id:`${source}:${target}`,source,target}))}>
    <Background variant={BackgroundVariant.Dots}/><Controls/></ReactFlow></div>;
}
