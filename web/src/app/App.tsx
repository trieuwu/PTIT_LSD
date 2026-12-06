import { useCallback, useEffect, useMemo, useState } from 'react';
import { Header } from '../components/Header';
import { StatsBanner } from '../components/StatsBanner';
import { CardListModal } from '../features/deck/CardListModal';
import { DeckSidebar } from '../features/deck/DeckSidebar';
import { PdfCheckerPanel } from '../features/pdf-checker/PdfCheckerPanel';
import { FlashcardStage } from '../features/study/FlashcardStage';
import { StudyControls } from '../features/study/StudyControls';
import { useKeyboardShortcuts } from '../hooks/useKeyboardShortcuts';
import { useStudyProgress } from '../hooks/useStudyProgress';
import { fetchFlashcardDeck } from '../services/deckService';
import type { LoadedPdfDocument } from '../services/pdfService';
import type { FilterMode, Flashcard, FlashcardDeck, MasteryStatus } from '../types/flashcard';
import { normalizeVietnamese } from '../utils/textUtils';

export function App() {
  const [deck, setDeck] = useState<FlashcardDeck | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Study filters & session state
  const [selectedChapter, setSelectedChapter] = useState<string>('all');
  const [filterMode, setFilterMode] = useState<FilterMode>('all');
  const [searchQuery, setSearchQuery] = useState('');
  const [shuffleOrder, setShuffleOrder] = useState<string[] | null>(null);
  const [currentIndex, setCurrentIndex] = useState(0);
  const [isFlipped, setIsFlipped] = useState(false);
  const [isCardListOpen, setIsCardListOpen] = useState(false);

  // PDF Fact-Checker state
  const [isPdfPanelOpen, setIsPdfPanelOpen] = useState(true);
  const [pdfDocState, setPdfDocState] = useState<LoadedPdfDocument | null>(null);
  const [activePdfPage, setActivePdfPage] = useState(1);
  const [requestedPdfQuery, setRequestedPdfQuery] = useState('');
  const [requestedPdfQuerySeq, setRequestedPdfQuerySeq] = useState(0);

  useEffect(() => {
    fetchFlashcardDeck()
      .then((data) => {
        setDeck(data);
        setLoading(false);
      })
      .catch((err) => {
        setError(err instanceof Error ? err.message : 'Lỗi tải dữ liệu flashcard');
        setLoading(false);
      });
  }, []);

  const totalCards = deck?.cards.length ?? 0;
  const {
    progressMap,
    getProgress,
    setMastery,
    setFactStatus,
    setNote,
    exportProgressJson,
    importProgressJson,
    stats,
  } = useStudyProgress(totalCards);

  const filteredCards: Flashcard[] = useMemo(() => {
    if (!deck) return [];
    const normQ = normalizeVietnamese(searchQuery);

    let list = deck.cards.filter((card) => {
      if (selectedChapter !== 'all' && card.chapterId !== selectedChapter) {
        return false;
      }

      const p = progressMap[card.id];
      if (filterMode === 'yellow' && !card.hasYellowHighlight) return false;
      if (filterMode === 'mastered' && p?.mastery !== 'mastered') return false;
      if (filterMode === 'unmastered' && p?.mastery === 'mastered') return false;
      if (filterMode === 'flagged' && p?.factStatus !== 'flagged') return false;
      if (filterMode === 'unchecked' && p?.factStatus && p.factStatus !== 'unchecked') return false;
      if (filterMode === 'noted' && !(p?.note && p.note.trim().length > 0)) return false;

      if (normQ) {
        const hay = normalizeVietnamese(
          `${card.order} ${card.section} ${card.front} ${card.sourceText} ${p?.note ?? ''}`
        );
        if (!hay.includes(normQ)) return false;
      }
      return true;
    });

    if (shuffleOrder) {
      const rank = new Map(shuffleOrder.map((id, i) => [id, i]));
      list = [...list].sort((a, b) => (rank.get(a.id) ?? 9999) - (rank.get(b.id) ?? 9999));
    }

    return list;
  }, [deck, selectedChapter, filterMode, searchQuery, progressMap, shuffleOrder]);

  // Clamp index when filter shrinks list
  const safeIndex = Math.min(currentIndex, Math.max(filteredCards.length - 1, 0));
  const currentCard = filteredCards[safeIndex] ?? null;
  const currentProgress = currentCard ? getProgress(currentCard.id) : getProgress('__none__');

  const handleFlip = useCallback(() => {
    setIsFlipped((f) => !f);
  }, []);

  const handlePrev = useCallback(() => {
    setCurrentIndex((i) => Math.max(0, i - 1));
    setIsFlipped(false);
  }, []);

  const handleNext = useCallback(() => {
    setCurrentIndex((i) => Math.min(filteredCards.length - 1, i + 1));
    setIsFlipped(false);
  }, [filteredCards.length]);

  const handleRate = useCallback(
    (status: MasteryStatus) => {
      if (!currentCard) return;
      setMastery(currentCard.id, status);
      if (safeIndex < filteredCards.length - 1) {
        setCurrentIndex(safeIndex + 1);
        setIsFlipped(false);
      }
    },
    [currentCard, setMastery, safeIndex, filteredCards.length]
  );

  const handleShuffle = useCallback(() => {
    if (!deck) return;
    const ids = deck.cards.map((c) => c.id);
    for (let i = ids.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [ids[i], ids[j]] = [ids[j], ids[i]];
    }
    setShuffleOrder(ids);
    setCurrentIndex(0);
    setIsFlipped(false);
  }, [deck]);

  const handleSearchInPdf = useCallback((query: string) => {
    setIsPdfPanelOpen(true);
    setRequestedPdfQuery(query);
    setRequestedPdfQuerySeq((s) => s + 1);
  }, []);

  useKeyboardShortcuts({
    onFlip: handleFlip,
    onPrev: handlePrev,
    onNext: handleNext,
    onRateAgain: () => handleRate('again'),
    onRateHard: () => handleRate('hard'),
    onRateMastered: () => handleRate('mastered'),
  });

  if (loading) {
    return (
      <div style={{ minHeight: '100vh', display: 'grid', placeItems: 'center', padding: 24 }}>
        <div className="cute-panel" style={{ textAlign: 'center', maxWidth: 420 }}>
          <div style={{ fontSize: '2.5rem', marginBottom: 8 }}>🌱✨</div>
          <h2 style={{ margin: 0, fontFamily: 'var(--font-display)' }}>Đang nạp bộ Flashcards LSĐ…</h2>
        </div>
      </div>
    );
  }

  if (error || !deck) {
    return (
      <div style={{ minHeight: '100vh', display: 'grid', placeItems: 'center', padding: 24 }}>
        <div className="cute-panel" style={{ textAlign: 'center', maxWidth: 460 }}>
          <div style={{ fontSize: '2.4rem', marginBottom: 8 }}>😿</div>
          <h2 style={{ margin: '0 0 8px' }}>Không thể mở dữ liệu Flashcards</h2>
          <p style={{ color: 'var(--coral-danger)', fontWeight: 700 }}>{error}</p>
        </div>
      </div>
    );
  }

  return (
    <div className="app-shell">
      <Header
        totalCards={deck.meta.totalCards}
        isPdfPanelOpen={isPdfPanelOpen}
        pdfFileName={pdfDocState?.fileName ?? null}
        onTogglePdfPanel={() => setIsPdfPanelOpen((v) => !v)}
        onOpenCardList={() => setIsCardListOpen(true)}
        onShuffle={handleShuffle}
        onExportProgress={exportProgressJson}
        onImportProgress={(file) => {
          importProgressJson(file).catch(() => {
            alert('File JSON tiến độ không hợp lệ!');
          });
        }}
      />

      <main className={`workspace-grid ${isPdfPanelOpen ? 'with-pdf' : ''}`}>
        <DeckSidebar
          chapters={deck.chapters}
          totalCards={deck.meta.totalCards}
          yellowTotal={deck.meta.yellowHighlightCards}
          selectedChapter={selectedChapter}
          filterMode={filterMode}
          searchQuery={searchQuery}
          filteredCount={filteredCards.length}
          progressPercent={stats.percent}
          onSelectChapter={(ch) => {
            setSelectedChapter(ch);
            setCurrentIndex(0);
            setIsFlipped(false);
          }}
          onSelectFilter={(mode) => {
            setFilterMode(mode);
            setCurrentIndex(0);
            setIsFlipped(false);
          }}
          onSearchChange={(q) => {
            setSearchQuery(q);
            setCurrentIndex(0);
            setIsFlipped(false);
          }}
          onResetFilters={() => {
            setSelectedChapter('all');
            setFilterMode('all');
            setSearchQuery('');
            setShuffleOrder(null);
            setCurrentIndex(0);
            setIsFlipped(false);
          }}
        />

        <div className="study-column">
          <StatsBanner
            totalCards={deck.meta.totalCards}
            mastered={stats.mastered}
            verified={stats.verified}
            flagged={stats.flagged}
            percent={stats.percent}
          />

          {currentCard ? (
            <>
              <FlashcardStage
                card={currentCard}
                cardIndex={safeIndex}
                totalInFilter={filteredCards.length}
                isFlipped={isFlipped}
                progress={currentProgress}
                onFlip={handleFlip}
                onSearchInPdf={handleSearchInPdf}
              />

              <StudyControls
                progress={currentProgress}
                canPrev={safeIndex > 0}
                canNext={safeIndex < filteredCards.length - 1}
                activePdfPage={pdfDocState ? activePdfPage : null}
                onPrev={handlePrev}
                onNext={handleNext}
                onRate={handleRate}
                onFactChange={(status, page) => setFactStatus(currentCard.id, status, page)}
                onNoteChange={(note) => setNote(currentCard.id, note)}
              />
            </>
          ) : (
            <div className="cute-panel" style={{ textAlign: 'center', padding: '48px 24px' }}>
              <div style={{ fontSize: '2.6rem', marginBottom: 10 }}>🐣</div>
              <h3 style={{ margin: '0 0 6px', fontFamily: 'var(--font-display)', fontWeight: 900 }}>
                Không có thẻ nào khớp bộ lọc hiện tại!
              </h3>
              <p style={{ margin: '0 0 16px', color: 'var(--ink-muted)', fontSize: '0.9rem' }}>
                Thử xóa từ khóa tìm kiếm hoặc chuyển về chế độ <strong>Tất cả</strong> nhé.
              </p>
              <button
                type="button"
                className="btn btn-pink"
                onClick={() => {
                  setSelectedChapter('all');
                  setFilterMode('all');
                  setSearchQuery('');
                }}
              >
                Hiện lại toàn bộ {deck.meta.totalCards} thẻ
              </button>
            </div>
          )}
        </div>

        {isPdfPanelOpen && (
          <PdfCheckerPanel
            currentCard={currentCard}
            requestedQuery={requestedPdfQuery}
            requestedQuerySeq={requestedPdfQuerySeq}
            pdfDocState={pdfDocState}
            activePage={activePdfPage}
            onPdfLoaded={setPdfDocState}
            onActivePageChange={setActivePdfPage}
            onClose={() => setIsPdfPanelOpen(false)}
          />
        )}
      </main>

      <footer className="app-footer">
        💛 {deck.meta.attribution} • Chúc bạn ôn tập Lịch sử Đảng đạt điểm A+ nhé! ✨
      </footer>

      {isCardListOpen && (
        <CardListModal
          cards={filteredCards}
          currentCardId={currentCard?.id ?? null}
          progressMap={progressMap}
          onSelectCard={(idx) => {
            setCurrentIndex(idx);
            setIsFlipped(false);
          }}
          onClose={() => setIsCardListOpen(false)}
        />
      )}
    </div>
  );
}
