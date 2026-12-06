import { useState } from 'react';
import type { ComparisonTable, TimelineEra } from '../../types/flashcard';

interface TimelineModeProps {
  timeline: TimelineEra[];
  comparisons: ComparisonTable[];
}

export function TimelineMode({ timeline, comparisons }: TimelineModeProps) {
  const [subView, setSubView] = useState<'timeline' | 'tables'>('timeline');

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <div style={{ display: 'flex', justifyContent: 'center', gap: 8, flexWrap: 'wrap' }}>
        <button
          type="button"
          className={`btn btn-sm ${subView === 'timeline' ? 'btn-pink' : 'btn-ghost'}`}
          onClick={() => setSubView('timeline')}
        >
          ⏳ Dòng thời gian (1858 → 2011)
        </button>
        <button
          type="button"
          className={`btn btn-sm ${subView === 'tables' ? 'btn-sky' : 'btn-ghost'}`}
          onClick={() => setSubView('tables')}
        >
          ⚖️ 5 Bảng So sánh Chống Nhầm
        </button>
      </div>

      {subView === 'timeline' ? (
        <div className="stage-card">
          {timeline.map((era) => (
            <div key={era.eraId} className="era-block">
              <div className="era-header" style={{ background: era.color }}>
                <span>{era.emoji}</span>
                <span>{era.eraTitle}</span>
              </div>

              <div className="timeline-list">
                {era.events.map((ev, idx) => (
                  <div key={idx} className="timeline-item">
                    <span className="timeline-dot" style={{ background: era.color }} />
                    <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap', marginBottom: 4 }}>
                      <span className="pill pill-yellow">{ev.year}</span>
                      <strong style={{ fontFamily: 'var(--font-display)', fontSize: '1rem' }}>
                        {ev.title}
                      </strong>
                    </div>
                    <p style={{ margin: 0, fontSize: '0.9rem', color: 'var(--ink-secondary)' }}>
                      {ev.detail}
                    </p>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
          {comparisons.map((tbl) => (
            <div key={tbl.id} className="stage-card" style={{ padding: '20px 22px' }}>
              <h3
                style={{
                  margin: '0 0 4px',
                  fontFamily: 'var(--font-display)',
                  fontWeight: 900,
                  fontSize: '1.05rem',
                }}
              >
                {tbl.emoji} {tbl.title}
              </h3>

              <div className="cmp-table-wrap">
                <table className="cmp-table">
                  <thead>
                    <tr>
                      {tbl.headers.map((h, i) => (
                        <th key={i}>{h}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {tbl.rows.map((row, rIdx) => (
                      <tr key={rIdx}>
                        {row.map((cell, cIdx) => (
                          <td key={cIdx} style={cIdx === 0 ? { fontWeight: 800, whiteSpace: 'nowrap' } : undefined}>
                            {cell}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
