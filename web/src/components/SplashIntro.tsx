import { Github } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';

interface SplashIntroProps {
  onFinish: () => void;
}

export function SplashIntro({ onFinish }: SplashIntroProps) {
  const [phase, setPhase] = useState<'credit' | 'loading'>('credit');
  const [progress, setProgress] = useState(0);
  const [fading, setFading] = useState(false);

  const startLoading = useCallback(() => {
    setPhase((cur) => (cur === 'credit' ? 'loading' : cur));
  }, []);

  // Allow Space or Enter to continue from credit screen
  useEffect(() => {
    if (phase !== 'credit') return;
    const onKey = (e: KeyboardEvent) => {
      if (e.code === 'Space' || e.key === 'Enter') {
        e.preventDefault();
        startLoading();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [phase, startLoading]);

  // Smooth quick loading animation once user taps anywhere
  useEffect(() => {
    if (phase !== 'loading') return;
    const start = performance.now();
    const duration = 1100;

    const timer = window.setInterval(() => {
      const elapsed = performance.now() - start;
      const pct = Math.min(100, Math.round((elapsed / duration) * 100));
      setProgress(pct);
      if (elapsed >= duration) {
        window.clearInterval(timer);
        setFading(true);
        window.setTimeout(onFinish, 280);
      }
    }, 30);

    return () => window.clearInterval(timer);
  }, [phase, onFinish]);

  return (
    <div
      className={`splash-overlay ${fading ? 'is-fading' : ''} ${phase === 'credit' ? 'is-clickable' : ''}`}
      onClick={phase === 'credit' ? startLoading : undefined}
      role={phase === 'credit' ? 'button' : undefined}
      tabIndex={phase === 'credit' ? 0 : undefined}
      aria-label="Chạm vào bất kỳ đâu để tiếp tục"
    >
      <div className="splash-card">
        <div className="splash-badge">✨ PTIT • Lịch sử Đảng Cộng sản Việt Nam</div>

        <div className="splash-logo-ring" aria-hidden="true">
          📚✨
        </div>

        <h1 className="splash-title">LSĐ PTIT — Ôn Tập Phản Xạ</h1>

        <div className="splash-credit-box">
          <div className="splash-author-row">
            <span>
              Xây dựng & chuẩn hóa dữ liệu bởi <strong>Hà Tiến Triệu</strong>
            </span>
            <a
              href="https://github.com/trieuwu"
              target="_blank"
              rel="noreferrer"
              className="splash-github-pill"
              onClick={(e) => e.stopPropagation()}
            >
              <Github size={13} />
              @trieuwu
            </a>
          </div>
          <p className="splash-desc">
            Đã rà soát, chuẩn hóa thông tin đối chiếu với <strong>Giáo trình Lịch sử Đảng</strong> và tạo nên web ôn thi phản xạ nhanh này.
          </p>
        </div>

        <div className="splash-copyright-box">
          💛 Bản quyền trí tuệ tài liệu gốc (<code>LSĐ.docx</code>) thuộc về{' '}
          <strong>chị Văn Thị Mai Linh</strong> – D23 CNTT PTIT – CLB Lập Trình PTIT.
        </div>

        {phase === 'credit' ? (
          <div className="splash-tap-hint">
            ✨ Chạm vào bất kỳ đâu để tiếp tục ✨
            <span className="splash-tap-sub">(hoặc nhấn Space / Enter)</span>
          </div>
        ) : (
          <div style={{ width: '100%', marginTop: 6 }}>
            <div
              style={{
                display: 'flex',
                justifyContent: 'space-between',
                fontSize: '0.78rem',
                fontWeight: 800,
                color: 'var(--pink-primary)',
                marginBottom: 6,
              }}
            >
              <span>🚀 Đang tải vào phòng ôn tập…</span>
              <span>{progress}%</span>
            </div>
            <div className="progress-track">
              <div className="progress-fill" style={{ width: `${progress}%` }} />
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
