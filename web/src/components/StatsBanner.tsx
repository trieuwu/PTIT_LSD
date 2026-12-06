interface StatsBannerProps {
  totalCards: number;
  mastered: number;
  verified: number;
  flagged: number;
  percent: number;
}

export function StatsBanner({
  totalCards,
  mastered,
  verified,
  flagged,
  percent,
}: StatsBannerProps) {
  return (
    <div className="stats-strip">
      <div className="stat-card">
        <div className="stat-icon" style={{ background: 'var(--pink-soft)' }}>
          📚
        </div>
        <div>
          <div className="stat-val">{totalCards}</div>
          <div className="stat-lbl">Tổng thẻ</div>
        </div>
      </div>

      <div className="stat-card">
        <div className="stat-icon" style={{ background: 'var(--mint-soft)' }}>
          🌟
        </div>
        <div>
          <div className="stat-val">
            {mastered} <span style={{ fontSize: '0.78rem', color: 'var(--mint-dark)' }}>({percent}%)</span>
          </div>
          <div className="stat-lbl">Đã thuộc</div>
        </div>
      </div>

      <div className="stat-card">
        <div className="stat-icon" style={{ background: 'var(--sky-soft)' }}>
          ✅
        </div>
        <div>
          <div className="stat-val">{verified}</div>
          <div className="stat-lbl">Đã check PDF</div>
        </div>
      </div>

      <div className="stat-card">
        <div className="stat-icon" style={{ background: 'var(--coral-soft)' }}>
          ⚠️
        </div>
        <div>
          <div className="stat-val">{flagged}</div>
          <div className="stat-lbl">Cần đính chính</div>
        </div>
      </div>
    </div>
  );
}
