import type { FlashcardDeck } from '../types/flashcard';

export async function fetchFlashcardDeck(): Promise<FlashcardDeck> {
  const response = await fetch('/data/flashcards.json', {
    cache: 'no-cache',
  });
  if (!response.ok) {
    throw new Error(`Không thể tải dữ liệu flashcard (HTTP ${response.status})`);
  }
  const data = (await response.json()) as FlashcardDeck;
  if (!data || !Array.isArray(data.cards)) {
    throw new Error('Định dạng dữ liệu flashcards.json không hợp lệ');
  }
  return data;
}
