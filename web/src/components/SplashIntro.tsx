import { ArrowRight, Github } from 'lucide-react';
import { useEffect, useState } from 'react';

interface SplashIntroProps {
  onFinish: () => void;
}

export function SplashIntro({ onFinish }: SplashIntroProps) {
  const [progress, setProgress] = useState(12);
  const [fading, setFading] = useState(false);

  useEffect(() => {
    const start = performance.now();
    const duration = 2400;

    const timer = window.setInterval(() => {
      const elapsed = performance.now() - start;
      const pct = Math.min(100, Math.round(12 + (elapsed / duration) * 88));
      setProgress(pct);
      if (elapsed >= duration) {
        window.clearInterval(timer);
        setFading(true);
        window.setTimeout(onFinish, 320);
      }
    }, 40);

    return () => window.clearInterval(timer);
  }, [onFinish]);

  const handleSkip = () => {
    setFading(true);
    window.setTimeout(onFinish, 180);
  };

  return (
    <div className={`splash-overlay ${fading ? 'is-fading' : ''}`}>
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

        <div style={{ width: '100%', marginTop: 6 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.76rem', fontWeight: 800, color: 'var(--ink-muted)', marginBottom: 6 }}>
            <span>Đang chuẩn bị bộ câu hỏi & mini-game…</span>
            <span>{progress}%</span>
          </div>
          <div className="progress-track">
            <div className="progress-fill" style={{ width: `${progress}%` }} />
          </div>
        </div>

        <button type="button" className="btn btn-pink btn-sm" style={{ marginTop: 4 }} onClick={handleSkip}>
          Vào học ngay
          <ArrowRight size={14} />
        </button>
      </div>
    </div>
  );
}
