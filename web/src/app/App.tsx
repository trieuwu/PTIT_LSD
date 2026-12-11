import { HelpCircle } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { OnboardingGuide } from '../components/OnboardingGuide';
import { SplashIntro } from '../components/SplashIntro';
import { LmsMode } from '../features/lms/LmsMode';
import { MatchGameMode } from '../features/match/MatchGameMode';
import { QuizMode } from '../features/quiz/QuizMode';
import { TimelineMode } from '../features/timeline/TimelineMode';
import { useLocalStorage } from '../hooks/useLocalStorage';
import { fetchCongressMatchData, fetchLmsData, fetchStudyData } from '../services/deckService';
import type { ChapterFilter, CongressMatchData, LmsData, StudyData, StudyTab } from '../types/flashcard';

const TABS: { id: StudyTab; emoji: string; label: string }[] = [
  { id: 'lms', emoji: '🎓', label: 'Ôn theo LMS' },
  { id: 'quiz', emoji: '⚡', label: 'Trắc nghiệm' },
  { id: 'match', emoji: '🧩', label: 'Ghép cặp' },
  { id: 'timeline', emoji: '🗺️', label: 'Dòng thời gian' },
];

export function App() {
  const [data, setData] = useState<StudyData | null>(null);
  const [lmsData, setLmsData] = useState<LmsData | null>(null);
  const [congressData, setCongressData] = useState<CongressMatchData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<StudyTab>('lms');
  const [chapterFilter, setChapterFilter] = useState<ChapterFilter>('all');

  const [showSplash, setShowSplash] = useState(true);
  const [hasSeenGuide, setHasSeenGuide] = useLocalStorage<boolean>('ptit_lsd_seen_guide_v1', false);
  const [guideOpen, setGuideOpen] = useState(false);

  useEffect(() => {
    Promise.all([fetchStudyData(), fetchLmsData(), fetchCongressMatchData()])
      .then(([study, lms, congress]) => {
        setData(study);
        setLmsData(lms);
        setCongressData(congress);
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Lỗi tải dữ liệu'));
  }, []);

  const handleSplashFinish = useCallback(() => {
    setShowSplash(false);
    if (!hasSeenGuide) {
      setGuideOpen(true);
    }
  }, [hasSeenGuide]);

  const handleCloseGuide = useCallback(() => {
    setGuideOpen(false);
    setHasSeenGuide(true);
  }, [setHasSeenGuide]);

  if (showSplash) {
    return <SplashIntro onFinish={handleSplashFinish} />;
  }

  if (error) {
    return (
      <div className="app-container" style={{ justifyContent: 'center', alignItems: 'center' }}>
        <div className="stage-card" style={{ textAlign: 'center', maxWidth: 420 }}>
          <div style={{ fontSize: '2.4rem', marginBottom: 8 }}>😿</div>
          <p style={{ fontWeight: 800, color: 'var(--coral-danger)' }}>{error}</p>
        </div>
      </div>
    );
  }

  if (!data || !lmsData || !congressData) {
    return (
      <div className="app-container" style={{ justifyContent: 'center', alignItems: 'center' }}>
        <div className="stage-card" style={{ textAlign: 'center' }}>
          <div style={{ fontSize: '2.4rem', marginBottom: 6 }}>🌱✨</div>
          <strong>Đang mở bộ ôn tập LSĐ PTIT…</strong>
        </div>
      </div>
    );
  }

  return (
    <div className="app-container">
      {/* Compact Cute Top Bar */}
      <header className="top-nav">
        <div className="brand">
          <div className="brand-icon" aria-hidden="true">
            ✨
          </div>
          <div>
            <h1 className="brand-name">LSĐ PTIT</h1>
            <span className="brand-tag">by Hà Tiến Triệu (@trieuwu)</span>
          </div>
        </div>

        <nav className="mode-tabs" aria-label="Chế độ ôn tập">
          {TABS.map((t) => (
            <button
              key={t.id}
              type="button"
              className={`mode-tab ${activeTab === t.id ? 'active' : ''}`}
              onClick={() => setActiveTab(t.id)}
            >
              <span>{t.emoji}</span>
              <span>{t.label}</span>
            </button>
          ))}
          <button
            type="button"
            className="btn btn-soft btn-sm"
            onClick={() => setGuideOpen(true)}
            title="Xem hướng dẫn sử dụng & lộ trình ôn tập"
            aria-label="Hướng dẫn sử dụng"
          >
            <HelpCircle size={15} />
            Hướng dẫn
          </button>
        </nav>
      </header>

      {/* Slim Chapter Bar (hidden on Timeline since Timeline already shows all 4 eras) */}
      {activeTab !== 'timeline' && (
        <div className="chapter-bar">
          <button
            type="button"
            className={`chapter-pill ${chapterFilter === 'all' ? 'active' : ''}`}
            onClick={() => setChapterFilter('all')}
          >
            🌈 Tất cả 3 chương
          </button>
          {data.chapters.map((ch) => (
            <button
              key={ch.id}
              type="button"
              className={`chapter-pill ${chapterFilter === ch.id ? 'active' : ''}`}
              onClick={() => setChapterFilter(ch.id)}
            >
              <span>{ch.emoji}</span>
              <span>
                {ch.code} ({ch.shortTitle})
              </span>
            </button>
          ))}
        </div>
      )}

      {/* Main Active Mode */}
      <main>
        {activeTab === 'lms' && lmsData && (
          <LmsMode lmsData={lmsData} chapterFilter={chapterFilter} />
        )}
        {activeTab === 'quiz' && <QuizMode quizzes={data.quizzes} chapterFilter={chapterFilter} />}
        {activeTab === 'match' && (
          <MatchGameMode
            pairs={data.matchPairs}
            congressData={congressData}
            chapterFilter={chapterFilter}
          />
        )}
        {activeTab === 'timeline' && (
          <TimelineMode timeline={data.timeline} comparisons={data.comparisons} />
        )}
      </main>

      <footer className="app-footer">
        ✨ Web & chuẩn hóa dữ liệu bởi <strong>Hà Tiến Triệu</strong> (
        <a
          href="https://github.com/trieuwu"
          target="_blank"
          rel="noreferrer"
          style={{ color: 'var(--pink-primary)', fontWeight: 800, textDecoration: 'none' }}
        >
          @trieuwu
        </a>
        )
      </footer>

      {guideOpen && <OnboardingGuide onClose={handleCloseGuide} />}
    </div>
  );
}
