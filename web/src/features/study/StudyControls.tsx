import { AlertTriangle, CheckCircle2, ChevronLeft, ChevronRight, HelpCircle } from 'lucide-react';
import type { CardProgress, FactCheckStatus, MasteryStatus } from '../../types/flashcard';

interface StudyControlsProps {
  progress: CardProgress;
  canPrev: boolean;
  canNext: boolean;
  activePdfPage: number | null;
  onPrev: () => void;
  onNext: () => void;
  onRate: (status: MasteryStatus) => void;
  onFactChange: (status: FactCheckStatus, pdfPage?: number) => void;
  onNoteChange: (note: string) => void;
}

export function StudyControls({
  progress,
  canPrev,
  canNext,
  activePdfPage,
  onPrev,
  onNext,
  onRate,
  onFactChange,
  onNoteChange,
}: StudyControlsProps) {
  return (
    <div className="fact-check-bar">
      {/* Row 1: Navigation + Mastery Rating */}
      <div className="fact-row">
        <div style={{ display: 'flex', gap: 8 }}>
          <button type="button" className="btn btn-soft" onClick={onPrev} disabled={!canPrev}>
            <ChevronLeft size={16} />
            Trước
          </button>
          <button type="button" className="btn btn-soft" onClick={onNext} disabled={!canNext}>
            Sau
            <ChevronRight size={16} />
          </button>
        </div>

        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <button
            type="button"
            className={`btn btn-sm ${progress.mastery === 'again' ? 'btn-pink' : 'btn-soft'}`}
            onClick={() => onRate('again')}
          >
            😅 Chưa thuộc (1)
          </button>
          <button
            type="button"
            className={`btn btn-sm ${progress.mastery === 'hard' ? 'btn-sun' : 'btn-soft'}`}
            onClick={() => onRate('hard')}
          >
            🤔 Hơi nhớ (2)
          </button>
          <button
            type="button"
            className={`btn btn-sm ${progress.mastery === 'mastered' ? 'btn-mint' : 'btn-soft'}`}
            onClick={() => onRate('mastered')}
          >
            🌟 Đã thuộc! (3)
          </button>
        </div>
      </div>

      {/* Row 2: Fact-Check Status against PDF */}
      <div
        className="fact-row"
        style={{
          paddingTop: 12,
          borderTop: '2px dashed #f3e4d6',
        }}
      >
        <span style={{ fontSize: '0.82rem', fontWeight: 800, color: 'var(--ink-secondary)' }}>
          🧐 Double-check Fact với Giáo trình PDF:
        </span>

        <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
          <button
            type="button"
            className={`btn btn-sm ${progress.factStatus === 'verified' ? 'btn-mint' : 'btn-ghost'}`}
            onClick={() => onFactChange('verified', activePdfPage ?? undefined)}
          >
            <CheckCircle2 size={14} />
            Đúng giáo trình{activePdfPage ? ` (lưu tr.${activePdfPage})` : ''}
          </button>

          <button
            type="button"
            className={`btn btn-sm ${progress.factStatus === 'flagged' ? 'btn-pink' : 'btn-ghost'}`}
            onClick={() => onFactChange('flagged', activePdfPage ?? undefined)}
          >
            <AlertTriangle size={14} />
            Có sai/lệch
          </button>

          <button
            type="button"
            className={`btn btn-sm ${progress.factStatus === 'unchecked' ? 'btn-soft' : 'btn-ghost'}`}
            onClick={() => onFactChange('unchecked')}
          >
            <HelpCircle size={14} />
            Chưa check
          </button>
        </div>
      </div>

      {/* Row 3: Personal Correction / Memory Note */}
      <div>
        <textarea
          className="note-textarea"
          placeholder="📝 Ghi chú cá nhân / đính chính theo giáo trình PDF (ví dụ: 'Giáo trình tr.45 ghi Khai thác thuộc địa lần 2 là 1919–1929') — tự động lưu..."
          value={progress.note}
          onChange={(e) => onNoteChange(e.target.value)}
        />
      </div>
    </div>
  );
}
