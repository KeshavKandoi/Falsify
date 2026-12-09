"use client";

import { ArrowLeft, ArrowRight } from "lucide-react";
import { useRef, useState } from "react";

export interface FixtureDisc {
  key: string;
  code: string;
  title: string;
  target: string;
  domain: string;
  engine: string;
  boundary: string;
  variant: "stripe" | "prism" | "sunburst" | "orbit" | "wave";
}

const FIXTURE_DISCS: FixtureDisc[] = [
  {
    key: "inventory",
    code: "SIGNAL / NOISE",
    title: "Inventory",
    target: "inventory.reserve",
    domain: "Stock guard",
    engine: "Z3 · Hypothesis",
    boundary: "256 MB isolated",
    variant: "stripe",
  },
  {
    key: "refunds",
    code: "PRISM",
    title: "Refunds",
    target: "refunds.issue_refund",
    domain: "Ledger balance",
    engine: "Symbolic · Boundary",
    boundary: "Dual-process replay",
    variant: "prism",
  },
  {
    key: "wallet",
    code: "HALCYON",
    title: "Wallet",
    target: "wallet.withdraw",
    domain: "Arithmetic",
    engine: "Z3 · 122 paths/s",
    boundary: "1 confirmed violation",
    variant: "sunburst",
  },
  {
    key: "payments",
    code: "LOW-ORBIT",
    title: "Payments",
    target: "payments.capture",
    domain: "Idempotency",
    engine: "Adaptive · SIE",
    boundary: "Strict state guard",
    variant: "orbit",
  },
  {
    key: "permissions",
    code: "NOCTURA",
    title: "Permissions",
    target: "auth.can_access",
    domain: "Access policy",
    engine: "Property · Z3",
    boundary: "Zero-trust model",
    variant: "wave",
  },
];

function DiscArtwork({ disc, idSuffix }: { disc: FixtureDisc; idSuffix: string }) {
  const pathId = `nc-rim-${disc.key}-${idSuffix}`;

  return (
    <svg viewBox="0 0 240 240" className="nc-disc-svg" aria-hidden="true">
      <defs>
        <clipPath id={`clip-${pathId}`}>
          <circle cx="120" cy="120" r="114" />
        </clipPath>
        <path id={pathId} d="M 120,120 m -92,0 a 92,92 0 1,1 184,0 a 92,92 0 1,1 -184,0" />
      </defs>

      <g clipPath={`url(#clip-${pathId})`}>
        {disc.variant === "sunburst" && (
          <>
            <circle cx="120" cy="120" r="114" fill="#09070f" />
            {Array.from({ length: 24 }).map((_, i) => {
              const a1 = (i * 15 * Math.PI) / 180;
              const a2 = ((i * 15 + 7.5) * Math.PI) / 180;
              const x1 = 120 + 120 * Math.cos(a1);
              const y1 = 120 + 120 * Math.sin(a1);
              const x2 = 120 + 120 * Math.cos(a2);
              const y2 = 120 + 120 * Math.sin(a2);
              return (
                <path
                  key={i}
                  d={`M120,120 L${x1},${y1} A120,120 0 0,1 ${x2},${y2} Z`}
                  fill="#ff33a8"
                />
              );
            })}
            <circle cx="120" cy="120" r="56" fill="#09070f" />
            <circle cx="120" cy="120" r="46" fill="#63d8ff" />
            <circle cx="120" cy="120" r="39" fill="none" stroke="#09070f" strokeDasharray="3 4" strokeWidth="3" />
          </>
        )}

        {disc.variant === "orbit" && (
          <>
            <circle cx="120" cy="120" r="114" fill="#f3f6ff" />
            <circle cx="120" cy="120" r="105" fill="#09070f" />
            <circle cx="120" cy="120" r="92" fill="#6ee0ff" />
            <circle cx="120" cy="120" r="78" fill="#09070f" />
            <circle cx="120" cy="120" r="65" fill="#f3f6ff" />
            <circle cx="120" cy="120" r="52" fill="#5cd3ff" />
            <circle cx="120" cy="120" r="40" fill="#171422" />
          </>
        )}

        {disc.variant === "prism" && (
          <>
            <circle cx="120" cy="120" r="114" fill="#f6f4ff" />
            <g transform="rotate(24 120 120)">
              {Array.from({ length: 8 }).map((_, r) =>
                Array.from({ length: 8 }).map((__, c) => {
                  const even = (r + c) % 2 === 0;
                  const accent = (r * 3 + c) % 5 === 0;
                  return (
                    <rect
                      key={`${r}-${c}`}
                      x={r * 30}
                      y={c * 30}
                      width="30"
                      height="30"
                      fill={accent ? "#ff33a8" : even ? "#09070f" : "#f6f4ff"}
                    />
                  );
                })
              )}
              <circle cx="70" cy="80" r="14" fill="#ff33a8" />
              <circle cx="168" cy="155" r="16" fill="#09070f" />
            </g>
            <circle cx="120" cy="120" r="42" fill="#c9efff" />
          </>
        )}

        {disc.variant === "stripe" && (
          <>
            <circle cx="120" cy="120" r="114" fill="#f6f4ff" />
            <g transform="rotate(-28 120 120)">
              {Array.from({ length: 14 }).map((_, i) => (
                <rect
                  key={i}
                  x={i * 20 - 20}
                  y="-20"
                  width="11"
                  height="280"
                  fill={i % 3 === 0 ? "#ff33a8" : "#2563eb"}
                />
              ))}
            </g>
            <circle cx="120" cy="120" r="44" fill="#d9f4ff" />
          </>
        )}

        {disc.variant === "wave" && (
          <>
            <circle cx="120" cy="120" r="114" fill="#0d081a" />
            <circle cx="120" cy="120" r="102" fill="none" stroke="#9353ff" strokeWidth="10" />
            <circle cx="120" cy="120" r="82" fill="none" stroke="#ff33a8" strokeWidth="8" strokeDasharray="16 8" />
            <circle cx="120" cy="120" r="64" fill="none" stroke="#7ce3ff" strokeWidth="6" />
            <circle cx="120" cy="120" r="45" fill="#1b1236" />
          </>
        )}

        {/* Inner metallic spindle & CD center hole */}
        <circle cx="120" cy="120" r="34" fill="#0d0b14" opacity="0.28" />
        <circle cx="120" cy="120" r="24" fill="#e5e8f2" opacity="0.92" />
        <circle cx="120" cy="120" r="16" fill="#06050a" />
        <circle cx="120" cy="120" r="113" fill="none" stroke="rgba(255,255,255,0.22)" strokeWidth="1.5" />

        {/* Rim typography */}
        <text
          fill={disc.variant === "orbit" || disc.variant === "sunburst" || disc.variant === "wave" ? "#ffffff" : "#07060b"}
          fontFamily="Impact, 'Arial Narrow', system-ui, sans-serif"
          fontSize="20"
          fontWeight="800"
          letterSpacing="3"
        >
          <textPath href={`#${pathId}`} startOffset="22%">
            {disc.code}
          </textPath>
        </text>
        <text
          fill={disc.variant === "orbit" || disc.variant === "sunburst" || disc.variant === "wave" ? "#d9d4eb" : "#221d33"}
          fontFamily="'SFMono-Regular', Consolas, monospace"
          fontSize="8.5"
          fontWeight="600"
          letterSpacing="2"
        >
          <textPath href={`#${pathId}`} startOffset="68%">
            FALSIFY · {disc.target.toUpperCase()}
          </textPath>
        </text>
      </g>
    </svg>
  );
}

interface DiscShowcaseProps {
  activeFixture?: string | null;
  repositoryName?: string;
  revisionLabel: string;
  evidenceMode: string;
  outcomeLabel: string;
  canLoadFixture: boolean;
  busy: boolean;
  onSelectFixture?: (fixtureKey: string) => void;
}

export default function DiscShowcase({
  activeFixture,
  repositoryName,
  revisionLabel,
  evidenceMode,
  outcomeLabel,
  canLoadFixture,
  busy,
  onSelectFixture,
}: DiscShowcaseProps) {
  const initialIndex = Math.max(
    0,
    FIXTURE_DISCS.findIndex((d) => d.key === (activeFixture || "wallet"))
  );
  const [selectedIndex, setSelectedIndex] = useState(initialIndex);
  const dragStartX = useRef<number | null>(null);

  const current = FIXTURE_DISCS[selectedIndex] ?? FIXTURE_DISCS[2];
  const displayTitle =
    activeFixture && activeFixture === current.key && repositoryName
      ? repositoryName.split(" ")[0]
      : current.title;

  const step = (delta: number) => {
    setSelectedIndex((prev) => (prev + delta + FIXTURE_DISCS.length) % FIXTURE_DISCS.length);
  };

  return (
    <section className="nc-showcase" aria-label="Fixture showcase">
      {/* Top Editorial Header + Hairline Ledger */}
      <div className="nc-showcase-head">
        <div className="nc-ledger-col">
          <div className="nc-serif-row">
            <h2 className="nc-serif-title">{displayTitle}</h2>
            <div className="nc-on-wax">
              <strong>On deck</strong>
              <span>Five fixtures available</span>
            </div>
          </div>

          <dl className="nc-ledger">
            <div>
              <dt>TARGET</dt>
              <dd className="mono">{current.target}</dd>
            </div>
            <div>
              <dt>DOMAIN</dt>
              <dd>{current.domain}</dd>
            </div>
            <div>
              <dt>REVISION</dt>
              <dd className="mono">{revisionLabel}</dd>
            </div>
            <div>
              <dt>OUTCOME</dt>
              <dd>{outcomeLabel}</dd>
            </div>
          </dl>
        </div>

        <div className="nc-showcase-actions">
          <span className="nc-mode-badge">{evidenceMode}</span>
          {canLoadFixture && onSelectFixture && (
            <button
              type="button"
              className="nc-pill-btn"
              disabled={busy}
              onClick={() => onSelectFixture(current.key)}
            >
              Inspect {current.title}
            </button>
          )}
        </div>
      </div>

      {/* Overlapping Spinning Vinyl / CD Carousel */}
      <div
        className="nc-disc-stage"
        onPointerDown={(e) => {
          dragStartX.current = e.clientX;
        }}
        onPointerUp={(e) => {
          if (dragStartX.current === null) return;
          const dx = e.clientX - dragStartX.current;
          dragStartX.current = null;
          if (dx > 36) step(-1);
          else if (dx < -36) step(1);
        }}
      >
        <div className="nc-disc-row">
          {FIXTURE_DISCS.map((disc, idx) => {
            const offset = idx - selectedIndex;
            const isActive = idx === selectedIndex;
            return (
              <button
                key={disc.key}
                type="button"
                className={`nc-disc-btn ${isActive ? "is-active" : ""}`}
                style={{
                  transform: `translateY(${Math.abs(offset) * 18}px) scale(${isActive ? 1.05 : 0.92})`,
                  zIndex: isActive ? 5 : 4 - Math.abs(offset),
                }}
                aria-label={`Select ${disc.title} fixture (${disc.target})`}
                aria-pressed={isActive}
                onClick={() => setSelectedIndex(idx)}
              >
                <span className={`nc-disc-spin ${isActive ? "spin-fast" : "spin-slow"}`}>
                  <DiscArtwork disc={disc} idSuffix="deck" />
                </span>
              </button>
            );
          })}
        </div>
      </div>

      {/* Bottom Showcase Telemetry + Pagination Controls */}
      <div className="nc-showcase-foot">
        <span className="nc-drag-hint">DRAG ← →</span>

        <div className="nc-foot-stats">
          <div>
            <span>ENGINE</span>
            <strong>{current.engine}</strong>
          </div>
          <div>
            <span>BOUNDARY</span>
            <strong>{current.boundary}</strong>
          </div>
        </div>

        <div className="nc-pager">
          <button
            type="button"
            className="nc-circle-btn"
            aria-label="Previous fixture disc"
            onClick={() => step(-1)}
          >
            <ArrowLeft size={14} />
          </button>
          <span className="mono">
            {String(selectedIndex + 1).padStart(2, "0")} / {String(FIXTURE_DISCS.length).padStart(2, "0")}
          </span>
          <button
            type="button"
            className="nc-circle-btn"
            aria-label="Next fixture disc"
            onClick={() => step(1)}
          >
            <ArrowRight size={14} />
          </button>
        </div>
      </div>
    </section>
  );
}
