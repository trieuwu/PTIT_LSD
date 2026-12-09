import type { LmsData, StudyData } from '../types/flashcard';

export async function fetchStudyData(): Promise<StudyData> {
  const url = `${import.meta.env.BASE_URL}data/study_data.json?t=${Date.now()}`;
  const response = await fetch(url, { cache: 'no-store' });
  if (!response.ok) {
    throw new Error(`Không thể tải dữ liệu học tập (HTTP ${response.status})`);
  }
  const data = (await response.json()) as StudyData;
  if (!data || !Array.isArray(data.cards)) {
    throw new Error('Định dạng study_data.json không hợp lệ');
  }
  return data;
}

export async function fetchLmsData(): Promise<LmsData> {
  const url = `${import.meta.env.BASE_URL}data/lms_data.json?t=${Date.now()}`;
  const response = await fetch(url, { cache: 'no-store' });
  if (!response.ok) {
    throw new Error(`Không thể tải dữ liệu LMS (HTTP ${response.status})`);
  }
  const data = (await response.json()) as LmsData;
  if (!data || !Array.isArray(data.questions)) {
    throw new Error('Định dạng lms_data.json không hợp lệ');
  }
  return data;
}
