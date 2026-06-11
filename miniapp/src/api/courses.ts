import client from './client'

export interface Section {
  slug: string
  title: string
  emoji: string
  total_courses: number
  completed_courses: number
  started_courses: number
  pct: number
}

export interface CourseInSection {
  id: number
  title: string
  description: string
  level: string
  total_lessons: number
  current_idx: number
  done_lessons: number
  completed: boolean
  unlocked: boolean
  avg_score: number
  final_quiz_score: number | null
  medal: string
}

export interface LessonMeta {
  idx: number
  topic: string
  status: 'done' | 'current' | 'locked'
  score: number | null
}

export interface CourseDetail {
  id: number
  title: string
  description: string
  level: string
  section_slug: string
  lessons: LessonMeta[]
  current_idx: number
  completed: boolean
  final_quiz_score: number | null
  medal: string
  all_lessons_done: boolean
}

export interface Exercise {
  type: 'choice' | 'fill' | 'translate'
  prompt: string
  // choice
  options?: string[]
  correct?: number
  // fill / translate
  answer?: string
  hint: string
}

export interface Lesson {
  topic: string
  lesson_idx: number
  total_lessons: number
  theory: string
  formula: string
  examples: { en: string; ru: string }[]
  exercises: Exercise[]
}

export interface ContinueInfo {
  course_id: number
  course_title: string
  section_slug: string
  level: string
  current_lesson: number
  total_lessons: number
  pct: number
}

export async function getSections(): Promise<Section[]> {
  const { data } = await client.get('/courses')
  return data
}

export async function getContinue(): Promise<ContinueInfo | null> {
  const { data } = await client.get('/courses/continue')
  return data
}

export async function getSectionCourses(slug: string): Promise<CourseInSection[]> {
  const { data } = await client.get(`/courses/section/${slug}`)
  return data
}

export async function getCourseDetail(courseId: number): Promise<CourseDetail> {
  const { data } = await client.get(`/courses/${courseId}`)
  return data
}

export async function getLesson(courseId: number, lessonIdx: number): Promise<Lesson> {
  const { data } = await client.get(`/courses/${courseId}/lesson/${lessonIdx}`)
  return data
}

export async function finishLesson(
  courseId: number,
  lessonIdx: number,
  correct: number,
  total: number,
): Promise<{ pct: number; xp: number; passed: boolean }> {
  const { data } = await client.post(`/courses/${courseId}/lesson/${lessonIdx}/finish`, { correct, total })
  return data
}

export async function getFinalQuiz(courseId: number): Promise<{ exercises: Exercise[] }> {
  const { data } = await client.get(`/courses/${courseId}/final-quiz`)
  return data
}

export async function finishFinalQuiz(
  courseId: number,
  correct: number,
  total: number,
): Promise<{ pct: number; xp: number; medal: string; passed: boolean }> {
  const { data } = await client.post(`/courses/${courseId}/final-quiz/finish`, { correct, total })
  return data
}
