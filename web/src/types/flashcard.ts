export type HighlightKind = 'yellow' | 'red';

export interface HighlightSpan {
  start: number;
  end: number;
  text: string;
  kind: HighlightKind;
}

export type CardType = 'cloze' | 'qa' | 'concept';
export type ChapterFilter = 'all' | 'ch1' | 'ch2' | 'ch3';
export type StudyTab = 'quiz' | 'match' | 'flashcard' | 'timeline';

export interface TextbookCitation {
  page: number;
  label?: string;
  quote: string;
}

export interface Flashcard {
  id: string;
  order: number;
  chapterId: 'ch1' | 'ch2' | 'ch3';
  chapterCode: string;
  section: string;
  type: CardType;
  front: string;
  back: string;
  sourceText: string;
  bullets: string[];
  highlights: HighlightSpan[];
  hasYellowHighlight: boolean;
  sourceParagraphs: number[];
  citation?: TextbookCitation;
}

export interface QuizQuestion {
  id: string;
  chapterId: 'ch1' | 'ch2' | 'ch3';
  category: string;
  question: string;
  options: string[];
  correctIndex: number;
  explanation: string;
  citations?: TextbookCitation[];
  sourceNote?: string;
}

export interface MatchPair {
  id: string;
  chapterId: 'ch1' | 'ch2' | 'ch3';
  isTricky: boolean;
  left: string;
  right: string;
}

export interface TimelineEvent {
  year: string;
  title: string;
  detail: string;
}

export interface TimelineEra {
  eraId: string;
  eraTitle: string;
  color: string;
  emoji: string;
  events: TimelineEvent[];
}

export interface ComparisonTable {
  id: string;
  title: string;
  emoji: string;
  headers: string[];
  rows: string[][];
}

export interface ChapterInfo {
  id: 'ch1' | 'ch2' | 'ch3';
  code: string;
  shortTitle: string;
  title: string;
  color: string;
  emoji: string;
  cardCount: number;
  yellowCardCount: number;
  quizCount: number;
  matchCount: number;
}

export interface StudyData {
  meta: {
    title: string;
    sourceFile: string;
    attribution: string;
    generatedAt: string;
    totalCards: number;
    yellowHighlightCards: number;
    totalQuizzes: number;
    totalMatchPairs: number;
  };
  chapters: ChapterInfo[];
  cards: Flashcard[];
  quizzes: QuizQuestion[];
  matchPairs: MatchPair[];
  timeline: TimelineEra[];
  comparisons: ComparisonTable[];
}
