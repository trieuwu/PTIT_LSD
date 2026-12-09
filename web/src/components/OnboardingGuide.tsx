import { ArrowLeft, ArrowRight, Check, X } from 'lucide-react';
import { useState } from 'react';

interface OnboardingGuideProps {
  onClose: () => void;
}

const SLIDES = [
  {
    emoji: '🌙⚡',
    pill: 'Bước 1 / 3 • Lộ trình nhớ nhanh trong 1 đêm',
    title: 'Đừng học vẹt từng câu — hãy đi theo 3 bước phản xạ!',
    items: [
      {
        icon: '🗺️',
        bg: 'var(--sky-soft)',
        head: '1. Lướt Dòng thời gian & 5 Bảng Chống Nhầm (5 phút)',
        desc: 'Nắm khung 1858 → 2011 và các mốc hay nhầm nhất (đổi tên Đảng, Đại hội I–XI, Mặt trận, chiến lược Mỹ).',
      },
      {
        icon: '🧩',
        bg: 'var(--pink-soft)',
        head: '2. Chơi Ghép cặp tốc độ (3–5 ván)',
        desc: 'Bật công tắc “Bộ Siêu Dễ Nhầm” để tạo phản xạ nhanh; các đầu mục ghép sai sẽ tự lưu vào “Kiến thức chưa nhớ”.',
      },
      {
        icon: '⚡',
        bg: 'var(--sun-soft)',
        head: '3. Cày Trắc nghiệm 4 đáp án & ôn lại câu sai',
        desc: 'Làm vòng 10 hoặc 20 câu. Sai câu nào hệ thống tự gom lại để bấm “Ôn lại ngay câu sai” cuối vòng.',
      },
    ],
  },
  {
    emoji: '🎮✨',
    pill: 'Bước 2 / 3 • Thao tác & Phím tắt siêu nhanh',
    title: 'Học bằng máy tính hay điện thoại đều cực mượt',
    items: [
      {
        icon: '⚡',
        bg: 'var(--sun-soft)',
        head: 'Ở tab Trắc nghiệm',
        desc: 'Bấm đáp án trực tiếp hoặc nhấn phím 1, 2, 3, 4 để chọn và Space / Enter để qua câu tiếp theo.',
      },
      {
        icon: '🧩',
        bg: 'var(--pink-soft)',
        head: 'Ở tab Ghép cặp (Match Game)',
        desc: 'Chạm 1 thẻ cột trái (hồng) rồi chạm đáp án tương ứng cột phải (xanh). Đầu mục ghép sai tự lưu vào “Kiến thức chưa nhớ”.',
      },
    ],
  },
  {
    emoji: '🎯🏆',
    pill: 'Bước 3 / 3 • Mẹo chạy deadline sát giờ thi',
    title: 'Tập trung đúng trọng tâm để đạt điểm cao!',
    items: [
      {
        icon: '🌈',
        bg: 'var(--lavender-soft)',
        head: 'Lọc theo từng Chương trên thanh trên cùng',
        desc: 'Học dứt điểm từng Chương (I → II → III) rồi mới trộn “Tất cả 3 chương” để tổng kiểm tra.',
      },
      {
        icon: '🖍️',
        bg: 'var(--sun-soft)',
        head: 'Ưu tiên “Bộ Siêu Dễ Nhầm” & 83 câu Trắc nghiệm',
        desc: 'Nếu thời gian gấp, hãy quét sạch 83 câu trắc nghiệm + Bộ Siêu Dễ Nhầm ở Ghép cặp + 5 bảng so sánh là rất chắc tay.',
      },
      {
        icon: '✅',
        bg: 'var(--mint-soft)',
        head: 'Tiến độ tự lưu trên trình duyệt',
        desc: 'Toàn bộ câu đã nhớ và kỷ lục ghép cặp được lưu tự động trên máy của bạn. Bấm nút “?” góc trên nếu cần xem lại hướng dẫn.',
      },
    ],
  },
];

export function OnboardingGuide({ onClose }: OnboardingGuideProps) {
  const [step, setStep] = useState(0);
  const current = SLIDES[step];
  const isLast = step === SLIDES.length - 1;

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="guide-sheet" onClick={(e) => e.stopPropagation()}>
        <div className="guide-top">
          <span className="pill pill-pink">{current.pill}</span>
          <button type="button" className="btn btn-ghost btn-sm" onClick={onClose} aria-label="Đóng hướng dẫn">
            <X size={15} />
          </button>
        </div>

        <div className="guide-content">
          <div style={{ fontSize: '2.3rem', marginBottom: 4 }}>{current.emoji}</div>
          <h2 className="guide-title">{current.title}</h2>

          <div className="guide-list">
            {current.items.map((it, i) => (
              <div key={i} className="guide-item">
                <div className="guide-item-icon" style={{ background: it.bg }}>
                  {it.icon}
                </div>
                <div>
                  <div className="guide-item-head">{it.head}</div>
                  <div className="guide-item-desc">{it.desc}</div>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="guide-footer">
          <div className="guide-dots">
            {SLIDES.map((_, i) => (
              <button
                key={i}
                type="button"
                className={`guide-dot ${i === step ? 'active' : ''}`}
                onClick={() => setStep(i)}
                aria-label={`Trang ${i + 1}`}
              />
            ))}
          </div>

          <div style={{ display: 'flex', gap: 8 }}>
            {step > 0 && (
              <button type="button" className="btn btn-soft btn-sm" onClick={() => setStep((s) => s - 1)}>
                <ArrowLeft size={14} />
                Trước
              </button>
            )}
            {isLast ? (
              <button type="button" className="btn btn-mint" onClick={onClose}>
                <Check size={16} />
                Bắt đầu ôn ngay!
              </button>
            ) : (
              <button type="button" className="btn btn-pink" onClick={() => setStep((s) => s + 1)}>
                Tiếp theo
                <ArrowRight size={15} />
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
