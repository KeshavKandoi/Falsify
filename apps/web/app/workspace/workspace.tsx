"use client";

import Link from "next/link";
import { Activity, BarChart3, Braces, Check, CircleAlert, Code2, CornerDownRight, Download, FlaskConical, FolderGit2, GitBranch, Github, Network, Play, Radio, ScanLine, ShieldCheck, Square, X } from "lucide-react";
import { useEffect, useState } from "react";
import { z } from "zod";
import { api, codeValue, eventSchema, jobSchema, label, recordedSchema, repoSchema, requirementSchema, resultsSchema } from "../client";
import { Code, Evidence } from "../ui";
import { Benchmarks, Graph, Mutations, mutants } from "./analytics";
import FluidHero from "./fluid-hero";
import "./noctura.css";

type Recorded = z.infer<typeof recordedSchema>;
type Job = z.infer<typeof jobSchema>;
type Event = z.infer<typeof eventSchema>;
type Repository = z.infer<typeof repoSchema>;
type Findings = z.infer<typeof resultsSchema>;

const id = z.object({ id: z.string() });
const fileSchema = z.object({ path: z.string(), text: z.string() });
const views = [
  ["overview", "Overview", ScanLine],
  ["specifications", "Specifications", Braces],
  ["source", "Source", Code2],
  ["verification", "Verification", Activity],
  ["counterexamples", "Counterexample Lab", CircleAlert],
  ["graph", "Code graph", Network],
  ["mutations", "Mutations", FlaskConical],
  ["benchmarks", "Benchmarks", BarChart3],
] as const;

const demoFixtures = [
  ["wallet", "Wallet arithmetic"],
  ["payments", "Duplicate capture"],
  ["refunds", "Excess refund"],
  ["inventory", "Inventory reservation"],
  ["permissions", "Permission decision"],
];

const MARQUEE_ITEMS = [
  "Symbolic Z3",
  "Boundary Search",
  "Hypothesis",
  "Isolated Replay",
  "Mutation Audit",
  "Call Graph",
  "SARIF Export",
];

function MarqueeStrip({ slim = false }: { slim?: boolean }) {
  return (
    <div className={`nc-marquee ${slim ? "nc-marquee-slim" : ""}`} aria-hidden="true">
      <div className="nc-marquee-track">
        {[0, 1].map((dup) => (
          <div className="nc-marquee-group" key={dup}>
            {MARQUEE_ITEMS.map((item) => (
              <span key={`${dup}-${item}`} style={{ display: "inline-flex", alignItems: "center", gap: "22px" }}>
                <span>{item}</span>
                <span className="nc-star">✴</span>
              </span>
            ))}
          </div>
        ))}
      </div>
    </div>
  );
}

export default function Workspace({ initialView }: { initialView?: string }) {
  const [view, setView] = useState(views.some((item) => item[0] === initialView) ? initialView : "overview");
  const [recorded, setRecorded] = useState<Recorded>();
  const [repository, setRepository] = useState<Repository>();
  const [capability, setCapability] = useState(false);
  const [workspaceMode, setWorkspaceMode] = useState("local");
  const [providers, setProviders] = useState({ sie: false, ollama: false, docker: "Checking…", fixture_execution: false, inference_enabled: undefined as boolean | undefined });
  const [requirements, setRequirements] = useState<z.infer<typeof requirementSchema>>();
  const [source, setSource] = useState("");
  const [document, setDocument] = useState<z.infer<typeof fileSchema>>();
  const [paths, setPaths] = useState<string[]>([]);
  const [selectedRequirement, setSelectedRequirement] = useState("");
  const [target, setTarget] = useState("");
  const [approved, setApproved] = useState<string>();
  const [job, setJob] = useState<Job>();
  const [events, setEvents] = useState<Event[]>([]);
  const [results, setResults] = useState<Findings>();
  const [mutation, setMutation] = useState<z.infer<typeof mutants>>();
  const [history, setHistory] = useState<Job[]>([]);
  const [mode, setMode] = useState("deterministic");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [connect, setConnect] = useState(false);
  const [url, setUrl] = useState("");
  const [revision, setRevision] = useState("HEAD");
  const [fixture, setFixture] = useState("wallet");
  const running = job && ["QUEUED", "RUNNING", "CANCELLING"].includes(job.state);

  useEffect(() => {
    api("demo/recorded", recordedSchema).then(setRecorded).catch((e: Error) => setError(e.message));
    api("capabilities", z.object({ fixture_execution: z.boolean(), mode: z.string() }))
      .then((v) => {
        setWorkspaceMode(v.mode);
      })
      .catch(() => {});
    api("providers", z.object({ sie: z.boolean(), ollama: z.boolean(), docker: z.string(), fixture_execution: z.boolean(), inference_enabled: z.boolean().optional() }))
      .then((status) => {
        setProviders({ ...status, inference_enabled: status.inference_enabled ?? false });
        setCapability(status.fixture_execution);
      })
      .catch(() => setProviders({ sie: false, ollama: false, docker: "Status unavailable", fixture_execution: false, inference_enabled: undefined }));
    api("audits", z.array(jobSchema)).then(setHistory).catch(() => {});
    api("repositories", z.array(repoSchema))
      .then(async (items) => {
        const repo = items[0];
        if (!repo) return;
        const [specs, files] = await Promise.all([
          api(`repositories/${repo.id}/requirements`, requirementSchema),
          api(`repositories/${repo.id}/files`, z.array(z.object({ path: z.string() }))),
        ]);
        setRepository(repo);
        setRequirements(specs);
        setSource(specs.contracts[0]?.source ?? "");
        setPaths(files.map((file) => file.path));
        const first = files.find((file) => file.path.endsWith(".py"));
        if (first) setDocument(await api(`repositories/${repo.id}/files?path=${encodeURIComponent(first.path)}`, fileSchema));
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (!job || !running) return;
    const stream = new EventSource(`/api/v1/audits/${job.id}/events`);
    let disposed = false;
    const check = async () => {
      try {
        const item = await api(`audits/${job.id}`, jobSchema);
        if (disposed) return;
        setJob(item);
        if (item.state === "COMPLETED") {
          if (item.task === "audit") setResults(await api(`audits/${job.id}/results`, resultsSchema));
          else setMutation(await api(`audits/${job.id}/results`, mutants));
          setHistory(await api("audits", z.array(jobSchema)));
          setEvents(await api(`audits/${job.id}/events?format=json`, z.array(eventSchema)));
        }
        if (item.error) setError(item.error);
      } catch (e) {
        if (!disposed) setError((e as Error).message);
      }
    };
    stream.onmessage = (message) => {
      const parsed = eventSchema.safeParse(JSON.parse(message.data));
      if (parsed.success) setEvents((previous) => (previous.some((e) => e.id === parsed.data.id) ? previous : [...previous, parsed.data]));
      if (parsed.success && ["job.completed", "job.cancelled", "job.failed"].includes(parsed.data.stage)) void check();
    };
    const timer = setInterval(() => void check(), 1600);
    return () => {
      disposed = true;
      clearInterval(timer);
      stream.close();
    };
  }, [job?.id, running]); // eslint-disable-line react-hooks/exhaustive-deps

  async function action(run: () => Promise<void>) {
    setError("");
    setNotice("");
    setBusy(true);
    try {
      await run();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  function connectRepository(input: { fixture: string } | { url: string; revision: string }) {
    return action(async () => {
      await api("session", z.object({ active: z.boolean() }), {});
      const repo = await api("repositories", repoSchema, input);
      const [specs, files] = await Promise.all([
        api(`repositories/${repo.id}/requirements`, requirementSchema),
        api(`repositories/${repo.id}/files`, z.array(z.object({ path: z.string() }))),
      ]);
      setRepository(repo);
      setRequirements(specs);
      setSource(specs.contracts[0]?.source ?? "");
      setJob(undefined);
      setResults(undefined);
      setMutation(undefined);
      setEvents([]);
      setSelectedRequirement("");
      setTarget("");
      setApproved(undefined);
      setDocument(undefined);
      setPaths(files.map((item) => item.path));
      setConnect(false);
      setView("specifications");
      const file = files.find((item) => item.path.endsWith(".py"));
      if (file) setDocument(await api(`repositories/${repo.id}/files?path=${encodeURIComponent(file.path)}`, fileSchema));
    });
  }

  function contractAction(approve: boolean) {
    return action(async () => {
      if (!repository) return;
      const payload = { repository: repository.id, source, requirement: selectedRequirement || null };
      if (!approve) {
        const checked = await api("contracts/validate", z.object({ target: z.string() }), payload);
        setNotice(`Valid contract for ${checked.target}`);
      } else {
        const saved = await api("contracts", id, payload);
        const approval = await api(`contracts/${saved.id}/approve`, z.object({ id: z.string(), approved: z.boolean() }), {});
        if (approval.approved) {
          setApproved(saved.id);
          setNotice("Contract version approved.");
        }
      }
    });
  }

  function start(task: "audits" | "mutations") {
    return action(async () => {
      if (!repository || !approved) return;
      const next = await api(task, jobSchema, { repository: repository.id, contracts: [approved], mode });
      setResults(undefined);
      setEvents([]);
      setJob(next);
      if (task === "mutations") setMutation(undefined);
      setView(task === "audits" ? "verification" : "mutations");
    });
  }

  function openJob(item: Job) {
    return action(async () => {
      setJob(item);
      setResults(undefined);
      setEvents(await api(`audits/${item.id}/events?format=json`, z.array(eventSchema)));
      setMutation(undefined);
      if (item.state === "COMPLETED") {
        if (item.task === "audit") setResults(await api(`audits/${item.id}/results`, resultsSchema));
        else setMutation(await api(`audits/${item.id}/results`, mutants));
      }
      setView(item.task === "audit" ? "verification" : "mutations");
    });
  }

  const currentCase = results?.requirements.find((row) => row.case);
  const activeEvidence =
    currentCase?.inputs && currentCase.requirement
      ? {
          inputs: currentCase.inputs,
          target: currentCase.target,
          requirement: currentCase.requirement,
          actual: currentCase.actual,
          expected_result: currentCase.expected_result,
        }
      : undefined;
  const showRecorded = !job && (!repository || repository.fixture === "wallet");
  const evidence = activeEvidence ?? (showRecorded ? recorded?.counterexample : undefined);
  const sourceRequirement = requirements?.prose.find((item) => item.id === selectedRequirement);
  const outcomeSummary = results
    ? `${results.requirements.filter((r) => r.case).length} violations`
    : showRecorded
      ? "1 violation"
      : "Awaiting audit";
  const revisionLabel = repository?.revision.slice(0, 9) ?? "Bundled";
  const evidenceModeLabel = job ? "Fixture execution" : "Recorded";

  return (
    <main className="noctura-workspace">
      <header className="nc-head">
        <nav aria-label="Workspace" className="nc-nav-columns">
          {views.map(([key, title]) => (
            <button
              key={key}
              type="button"
              aria-label={title}
              className={`nc-nav-item ${view === key ? "is-active" : ""}`}
              onClick={() => setView(key)}
            >
              {view === key && <span className="nc-nav-dot" aria-hidden="true" />}
              <span>{title}</span>
            </button>
          ))}
        </nav>

        <div className="nc-head-tagline">Where contracts meet counterexamples</div>

        <div className="nc-head-actions">
          <span className="nc-runtime-pill">
            <i aria-hidden="true" />
            {workspaceMode === "local" ? "Local workspace" : "Recorded mode"}
          </span>
          <Link className="nc-home-link" href="/">
            Landing
          </Link>
          <a className="icon-btn" aria-label="GitHub" href="https://github.com/KeshavKandoi/Falsify">
            <Github size={17} />
          </a>
          <button
            type="button"
            aria-label="Connect repository"
            disabled={workspaceMode !== "local"}
            className="nc-cta-pill"
            onClick={() => setConnect(true)}
          >
            <CornerDownRight size={13} />
            <span>Connect repository</span>
          </button>
        </div>
      </header>

      {view === "overview" && (
        <>
          <FluidHero
            title={repository?.name ?? "Wallet arithmetic"}
            subtitle="Review requirements. Reproduce violations."
            telemetry={`${evidenceModeLabel} · ${revisionLabel} · ${outcomeSummary} · Fixture execution boundary`}
            wordmark="FALSIFY"
          />
          <MarqueeStrip />
        </>
      )}

      {view !== "overview" && <MarqueeStrip slim />}

      <div className="nc-workbench">
        <section className="nc-main-col">
          <div className="crumb">
            <GitBranch size={14} />
            {repository?.name ?? "Wallet arithmetic"}
            <span>/</span>
            {views.find((item) => item[0] === view)?.[1] ?? "Overview"}
          </div>

          {history.length > 0 && (
            <div className="nc-recent-bar" aria-label="Recent jobs">
              <span className="nc-recent-label">Recent jobs</span>
              {history.slice(0, 5).map((item) => (
                <button key={item.id} type="button" className="nc-job-chip" onClick={() => void openJob(item)}>
                  <Radio size={13} />
                  <span>
                    {item.task} · {label(item.state)}
                  </span>
                </button>
              ))}
            </div>
          )}

          {error && (
            <div role="alert" className="alert">
              <CircleAlert size={17} />
              {error}
              <button aria-label="Dismiss error" onClick={() => setError("")}>
                <X size={16} />
              </button>
            </div>
          )}
          {notice && (
            <div role="status" className="notice">
              <Check size={17} />
              {notice}
            </div>
          )}

          {view === "overview" && (
            <>
              <div className="stats">
                <div>
                  <span>Evidence mode</span>
                  <strong>{evidenceModeLabel}</strong>
                </div>
                <div>
                  <span>Source revision</span>
                  <strong className="mono">{revisionLabel}</strong>
                </div>
                <div>
                  <span>Outcome</span>
                  <strong>{outcomeSummary}</strong>
                </div>
              </div>
              {recorded && showRecorded && (
                <>
                  <section className="panel requirement-summary">
                    <span className="eyebrow">REVIEWED BEHAVIOR</span>
                    <h3>Invalid withdrawals preserve the balance.</h3>
                    <p>A withdrawal is invalid when its amount is zero, negative, or greater than the available balance.</p>
                  </section>
                  <Code file="withdraw.contract" language="falsify" text={recorded.contract.trim()} />
                </>
              )}
            </>
          )}

          {view === "specifications" && (
            <>
              <div className="section-head">
                <div>
                  <span className="eyebrow">CONTRACT REVIEW</span>
                  <h1>Specifications</h1>
                  <p>Review the source requirement and approve the exact contract version.</p>
                </div>
              </div>
              {!repository ? (
                <button disabled={workspaceMode !== "local"} className="button primary" onClick={() => void connectRepository({ fixture: "wallet" })}>
                  Load wallet fixture
                </button>
              ) : (
                <>
                  <section className="panel spec-controls">
                    <label>
                      Existing contract
                      <select
                        value={requirements?.contracts.findIndex((item) => item.source === source) ?? -1}
                        onChange={(e) => {
                          const draft = requirements?.contracts[Number(e.target.value)];
                          if (draft) {
                            setSource(draft.source);
                            setApproved(undefined);
                          }
                        }}
                      >
                        <option value={-1}>Edited draft</option>
                        {requirements?.contracts.map((item, i) => (
                          <option key={i} value={i}>
                            {item.source.split("\n")[0]} · {item.path}:{item.line}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label>
                      Source requirement
                      <select
                        value={selectedRequirement}
                        onChange={(e) => {
                          setSelectedRequirement(e.target.value);
                          setTarget("");
                          setApproved(undefined);
                        }}
                      >
                        <option value="">Use contract source</option>
                        {requirements?.prose.map((item) => (
                          <option key={item.id} value={item.id}>
                            {item.text}
                          </option>
                        ))}
                      </select>
                    </label>
                    {sourceRequirement && (
                      <>
                        <p>
                          {sourceRequirement.source}:{sourceRequirement.line} · {sourceRequirement.text}
                        </p>
                        <label>
                          Implementation
                          <select value={target} onChange={(e) => setTarget(e.target.value)}>
                            <option value="">Choose a function</option>
                            {sourceRequirement.candidates.map((name) => (
                              <option key={name}>{name}</option>
                            ))}
                          </select>
                        </label>
                        <button
                          disabled={busy || !target || !providers.ollama || !repository.fixture}
                          className="button secondary"
                          onClick={() =>
                            void action(async () => {
                              const draft = await api("contracts/propose", z.object({ contract: z.string() }), {
                                repository: repository.id,
                                requirement: selectedRequirement,
                                target,
                              });
                              setSource(draft.contract);
                              setApproved(undefined);
                              setNotice("Draft generated. Review before approving.");
                            })
                          }
                        >
                          Generate Ollama draft
                        </button>
                      </>
                    )}
                  </section>
                  <label className="editor-label">
                    Falsify contract <span className="tag">{approved ? "Approved" : "Draft"}</span>
                    <textarea
                      spellCheck={false}
                      value={source}
                      onChange={(e) => {
                        setSource(e.target.value);
                        setApproved(undefined);
                      }}
                      rows={12}
                    />
                  </label>
                  <div className="actions">
                    <button className="button secondary" disabled={busy} onClick={() => void contractAction(false)}>
                      Validate
                    </button>
                    <button
                      className="button secondary"
                      disabled={busy}
                      onClick={() => {
                        setApproved(undefined);
                        setSource("");
                        setNotice("Draft discarded.");
                      }}
                    >
                      Discard draft
                    </button>
                    <button className="button primary" disabled={busy || !source.trim()} onClick={() => void contractAction(true)}>
                      <Check size={16} />
                      Approve contract
                    </button>
                  </div>
                </>
              )}
            </>
          )}

          {view === "source" && (
            <>
              <div className="section-head">
                <div>
                  <span className="eyebrow">INDEXED IMPLEMENTATION</span>
                  <h1>Source</h1>
                </div>
              </div>
              {repository && (
                <label className="file-select">
                  Indexed file
                  <select
                    value={document?.path ?? ""}
                    onChange={(e) =>
                      void action(async () =>
                        setDocument(await api(`repositories/${repository.id}/files?path=${encodeURIComponent(e.target.value)}`, fileSchema))
                      )
                    }
                  >
                    <option value="" disabled>
                      Select a file
                    </option>
                    {paths.map((path) => (
                      <option key={path}>{path}</option>
                    ))}
                  </select>
                </label>
              )}
              {(document || (showRecorded && recorded)) && (
                <Code file={document?.path ?? "wallet.py"} text={(document?.text ?? recorded?.source ?? "").trimEnd()} />
              )}
            </>
          )}

          {view === "graph" && (
            <>
              <div className="section-head">
                <div>
                  <span className="eyebrow">STATIC ANALYSIS</span>
                  <h1>Code graph</h1>
                  <p>Indexed functions and resolved call relationships.</p>
                </div>
              </div>
              {repository ? (
                <Graph repository={repository.id} />
              ) : (
                <button disabled={workspaceMode !== "local"} className="button primary" onClick={() => void connectRepository({ fixture: "wallet" })}>
                  Index wallet fixture
                </button>
              )}
            </>
          )}

          {view === "verification" && (
            <>
              <div className="section-head">
                <div>
                  <span className="eyebrow">VERIFICATION ENGINE</span>
                  <h1>Verification</h1>
                  <p>{job ? `Audit status: ${label(job.state)}` : "Run an approved contract against a bundled fixture."}</p>
                </div>
              </div>
              <section className="panel run-controls">
                <label>
                  Inference mode
                  <select value={mode} onChange={(e) => setMode(e.target.value)}>
                    <option value="deterministic">Deterministic fixture</option>
                    <option value="live" disabled={!providers.sie}>
                      Live SIE reranking
                    </option>
                  </select>
                </label>
                <button className="button primary" disabled={!capability || !approved || !repository?.fixture || busy || !!running} onClick={() => void start("audits")}>
                  <Play size={16} />
                  Run verification
                </button>
                {running && job && (
                  <button
                    className="button secondary"
                    onClick={() => void action(async () => setJob(await api(`audits/${job.id}/cancel`, jobSchema, {})))}
                  >
                    <Square size={15} />
                    Cancel
                  </button>
                )}
                {!approved && (
                  <button className="button secondary" onClick={() => setView("specifications")}>
                    Review a contract
                  </button>
                )}
              </section>
              {results && (
                <section className="panel table-scroll">
                  <table>
                    <thead>
                      <tr>
                        <th>Requirement</th>
                        <th>Outcome</th>
                      </tr>
                    </thead>
                    <tbody>
                      {results.requirements.map((row, i) => (
                        <tr key={i}>
                          <td>{row.requirement ?? row.target}</td>
                          <td>
                            {row.case ? (
                              <button className="inline-link" onClick={() => setView("counterexamples")}>
                                {label(row.status)}
                              </button>
                            ) : (
                              label(row.status)
                            )}
                            {row.reason && <p>{row.reason}</p>}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </section>
              )}
              {job && results && (
                <div className="actions">
                  <a className="button secondary" href={`/api/v1/audits/${job.id}/report`}>
                    <Download size={16} />
                    JSON report
                  </a>
                  <a className="button secondary" href={`/api/v1/audits/${job.id}/report?format=sarif`}>
                    <Download size={16} />
                    SARIF report
                  </a>
                </div>
              )}
            </>
          )}

          {view === "counterexamples" && (
            <>
              <div className="section-head">
                <div>
                  <span className="eyebrow">REPRODUCIBLE EVIDENCE</span>
                  <h1>Counterexample Lab</h1>
                  <p>Inspect the observed behavior and the regression that captures it.</p>
                </div>
              </div>
              {evidence && <Evidence data={evidence} recorded={!activeEvidence} />}
              {job && currentCase?.case ? (
                <div className="actions">
                  <button
                    className="button primary"
                    disabled={busy}
                    onClick={() =>
                      void action(async () => {
                        const out = await api(`counterexamples/${job.id}/${currentCase.case}/replay`, z.object({ actual: z.unknown() }), {});
                        setNotice(`Reproduced. Observed ${codeValue(out.actual)}.`);
                      })
                    }
                  >
                    Replay counterexample
                  </button>
                  <a className="button secondary" href={`/api/v1/counterexamples/${job.id}/${currentCase.case}/regression`}>
                    <Download size={16} />
                    Download regression
                  </a>
                </div>
              ) : (
                showRecorded &&
                recorded && (
                  <div className="actions">
                    <a className="button secondary" download="test_regression.py" href={`data:text/plain;charset=utf-8,${encodeURIComponent(recorded.regression)}`}>
                      <Download size={16} />
                      Download recorded regression
                    </a>
                  </div>
                )
              )}
              {showRecorded && recorded && !activeEvidence && <Code file="test_regression.py" text={recorded.regression.trimEnd()} />}
            </>
          )}

          {view === "benchmarks" && <Benchmarks />}

          {view === "mutations" && (
            <>
              <div className="actions">
                <button
                  className="button primary"
                  disabled={!capability || !repository?.fixture || !approved || !!running || busy}
                  onClick={() => void start("mutations")}
                >
                  <FlaskConical size={17} />
                  Run mutation audit
                </button>
                {running && <span className="tag">Fixture job running</span>}
              </div>
              <Mutations live={mutation} />
            </>
          )}
        </section>

        <aside className="nc-rail-col">
          <div className="rail-head">
            <Activity size={17} />
            <strong>Activity</strong>
            <span className="tag">{job ? "Live job" : showRecorded ? "Recorded" : "Idle"}</span>
          </div>
          <div className="timeline">
            {events.length
              ? events.map((event) => (
                  <div key={event.id}>
                    <span className="timeline-dot" />
                    <strong>{label(event.stage)}</strong>
                    <small>
                      {typeof event.result.target === "string"
                        ? event.result.target
                        : typeof event.result.status === "string"
                          ? label(event.result.status)
                          : new Date(event.timestamp * 1000).toLocaleTimeString()}
                    </small>
                  </div>
                ))
              : showRecorded &&
                recorded?.inference.requests.slice(0, 4).map((event, i) => (
                  <div key={i}>
                    <span className="timeline-dot" />
                    <strong>SIE {event.capability === "score" ? "reranking" : "embedding"}</strong>
                    <small>
                      {event.model} · {Math.round(event.seconds * 1000)} ms
                    </small>
                  </div>
                ))}
          </div>
          {view !== "counterexamples" && evidence && (
            <>
              <div className="rail-head findings">
                <CircleAlert size={17} />
                <strong>Finding</strong>
              </div>
              <Evidence data={evidence} recorded={!activeEvidence} />
              <button className="button secondary rail-button" onClick={() => setView("counterexamples")}>
                Open Counterexample Lab
              </button>
            </>
          )}
          <div className="providers">
            <strong>Local capabilities</strong>
            <span>
              <i className={providers.sie ? "available" : ""} /> Superlinked SIE{" "}
              <small>{providers.sie ? "Available" : providers.inference_enabled === false ? "Disabled" : "Unavailable"}</small>
            </span>
            <span>
              <i className={providers.ollama ? "available" : ""} /> Ollama <small>{providers.ollama ? "Available" : providers.inference_enabled === false ? "Disabled" : "Unavailable"}</small>
            </span>
            <span>
              <i className={providers.docker === "ready" ? "available" : ""} /> Docker
              <small>{providers.fixture_execution ? "Fixture execution ready" : providers.docker === "ready" ? "Fixture execution disabled" : providers.docker}</small>
            </span>
          </div>
          <div className="nc-boundary-foot">
            <span>
              <ShieldCheck size={15} /> Fixture execution boundary
            </span>
            {repository && (
              <button
                className="inline-link"
                disabled={busy || !!running}
                onClick={() =>
                  void action(async () => {
                    if (!window.confirm("Delete this local workspace and its audit history?")) return;
                    const result = await fetch("/api/v1/session", { method: "DELETE", headers: { "x-falsify-workspace": "1" } });
                    if (!result.ok) throw new Error("Workspace could not be deleted.");
                    setRepository(undefined);
                    setHistory([]);
                    setJob(undefined);
                    setResults(undefined);
                    setApproved(undefined);
                    setEvents([]);
                    setView("overview");
                  })
                }
              >
                Delete workspace
              </button>
            )}
          </div>
        </aside>
      </div>

      {connect && (
        <div className="overlay" onClick={() => setConnect(false)}>
          <section role="dialog" aria-modal="true" aria-labelledby="connect-title" className="dialog" onClick={(e) => e.stopPropagation()}>
            <div className="dialog-title">
              <FolderGit2 size={21} />
              <h2 id="connect-title">Connect repository</h2>
              <button aria-label="Close dialog" className="icon-btn" onClick={() => setConnect(false)}>
                <X size={18} />
              </button>
            </div>
            {error && (
              <p role="alert" className="alert">
                {error}
              </p>
            )}
            <label>
              Bundled fixture
              <select value={fixture} onChange={(e) => setFixture(e.target.value)}>
                {demoFixtures.map(([key, name]) => (
                  <option key={key} value={key}>
                    {name}
                  </option>
                ))}
              </select>
            </label>
            <button className="button primary" disabled={busy} onClick={() => void connectRepository({ fixture })}>
              Load fixture
            </button>
            <div className="dialog-rule" />
            <label>
              Public GitHub URL
              <input type="url" value={url} placeholder="https://github.com/owner/repository" onChange={(e) => setUrl(e.target.value)} />
            </label>
            <label>
              Revision
              <input value={revision} onChange={(e) => setRevision(e.target.value)} />
            </label>
            <button className="button secondary" disabled={busy || !url} onClick={() => void connectRepository({ url, revision })}>
              Index repository
            </button>
          </section>
        </div>
      )}
    </main>
  );
}
