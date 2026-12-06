import { BookOpenCheck, Download, List, Shuffle, Sparkles, Upload } from 'lucide-react';
import { useRef } from 'react';

interface HeaderProps {
  totalCards: number;
  isPdfPanelOpen: boolean;
  pdfFileName: string | null;
  onTogglePdfPanel: () => void;
  onOpenCardList: () => void;
  onShuffle: () => void;
  onExportProgress: () => void;
  onImportProgress: (file: File) => void;
}

export function Header({
  totalCards,
  isPdfPanelOpen,
  pdfFileName,
  onTogglePdfPanel,
  onOpenCardList,
  onShuffle,
  onExportProgress,
  onImportProgress,
}: HeaderProps) {
  const importRef = useRef<HTMLInputElement>(null);

  return (
    <header className="app-header">
      <div className="brand">
        <div className="brand-logo" aria-hidden="true">
          ✨
        </div>
        <div>
          <h1 className="brand-title">LSĐ PTIT Flashcards</h1>
          <p className="brand-sub">
            {totalCards} thẻ ôn tập đầy đủ từ <strong>LSĐ.docx</strong> • Tươi sáng & Check Fact PDF
          </p>
        </div>
      </div>

      <div className="header-actions">
        <button type="button" className="btn btn-soft btn-sm" onClick={onShuffle} title="Xáo trộn thứ tự thẻ">
          <Shuffle size={15} />
          Xáo trộn
        </button>

        <button type="button" className="btn btn-soft btn-sm" onClick={onOpenCardList} title="Xem tất cả thẻ dạng danh sách">
          <List size={15} />
          Danh sách thẻ
        </button>

        <button
          type="button"
          className={`btn btn-sm ${isPdfPanelOpen ? 'btn-pink' : 'btn-sky'}`}
          onClick={onTogglePdfPanel}
          title="Mở/Đóng khung import PDF giáo trình để double-check fact"
        >
          <BookOpenCheck size={15} />
          {pdfFileName ? `PDF: ${pdfFileName.slice(0, 18)}${pdfFileName.length > 18 ? '…' : ''}` : 'Soi PDF Giáo trình'}
        </button>

        <button type="button" className="btn btn-ghost btn-sm" onClick={onExportProgress} title="Xuất tiến độ & ghi chú ra JSON">
          <Download size={14} />
          Lưu JSON
        </button>

        <button
          type="button"
          className="btn btn-ghost btn-sm"
          onClick={() => importRef.current?.click()}
          title="Nhập lại file tiến độ JSON"
        >
          <Upload size={14} />
          Nạp JSON
        </button>
        <input
          ref={importRef}
          type="file"
          accept="application/json"
          style={{ display: 'none' }}
          onChange={(e) => {
            const file = e.target.files?.[0];
            if (file) onImportProgress(file);
            e.target.value = '';
          }}
        />
      </div>
    </header>
  );
}

export function SparkleTag({ children }: { children: React.ReactNode }) {
  return (
    <span className="pill pill-yellow">
      <Sparkles size={13} />
      {children}
    </span>
  );
}
