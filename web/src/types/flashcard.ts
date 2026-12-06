export type HighlightKind = 'yellow' | 'red';

export interface HighlightSpan {
  start: number;
  end: number;
  text: string;
  kind: HighlightKind;
}

export type CardType = 'cloze' | 'qa' | 'concept';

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
  searchKeywords: string[];
  tags: string[];
  sourceParagraphs: number[];
}

export interface ChapterInfo {
  id: 'ch1' | 'ch2' | 'ch3';
  code: string;
  title: string;
  color: string;
  emoji: string;
  cardCount: number;
  yellowCardCount: number;
}

export interface DeckMeta {
  title: string;
  sourceFile: string;
  attribution: string;
  generatedAt: string;
  totalCards: number;
  totalSourceParagraphs: number;
  yellowHighlightCards: number;
  cardTypes: {
    cloze: number;
    qa: number;
    concept: number;
  };
}

export interface FlashcardDeck {
  meta: DeckMeta;
  chapters: ChapterInfo[];
  cards: Flashcard[];
}

export type MasteryStatus = 'new' | 'again' | 'hard' | 'mastered';
export type FactCheckStatus = 'unchecked' | 'verified' | 'flagged';

export interface CardProgress {
  mastery: MasteryStatus;
  factStatus: FactCheckStatus;
  note: string;
  pdfPageRef?: number;
  reviewCount: number;
  updatedAt: string;
}

export type ProgressMap = Record<string, CardProgress>;

export type FilterMode =
  | 'all'
  | 'yellow'
  | 'unmastered'
  | 'mastered'
  | 'flagged'
  | 'unchecked'
  | 'noted';

export interface PdfPageText {
  pageNumber: number;
  rawText: string;
  normalizedText: string;
}

export interface PdfSearchMatch {
  pageNumber: number;
  score: number;
  snippet: string;
  matchedTerms: string[];
}
