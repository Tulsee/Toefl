import { BookOpen, Headphones, Mic, PenLine, type LucideIcon } from "lucide-react";
import type { SectionId, TaskId } from "./types";

interface SectionStyle {
  name: string;
  icon: LucideIcon;
  /** soft chip: background + text + ring */
  chip: string;
  /** solid fill */
  solid: string;
  text: string;
  soft: string;
  bar: string;
  border: string;
  ring: string;
}

export const SECTION: Record<SectionId, SectionStyle> = {
  reading: {
    name: "Reading",
    icon: BookOpen,
    chip: "bg-reading-50 text-reading-700 ring-reading-200",
    solid: "bg-reading-600",
    text: "text-reading-600",
    soft: "bg-reading-50",
    bar: "bg-reading-500",
    border: "border-reading-200",
    ring: "ring-reading-200",
  },
  listening: {
    name: "Listening",
    icon: Headphones,
    chip: "bg-listening-50 text-listening-700 ring-listening-200",
    solid: "bg-listening-600",
    text: "text-listening-600",
    soft: "bg-listening-50",
    bar: "bg-listening-500",
    border: "border-listening-200",
    ring: "ring-listening-200",
  },
  writing: {
    name: "Writing",
    icon: PenLine,
    chip: "bg-writing-50 text-writing-700 ring-writing-200",
    solid: "bg-writing-600",
    text: "text-writing-600",
    soft: "bg-writing-50",
    bar: "bg-writing-500",
    border: "border-writing-200",
    ring: "ring-writing-200",
  },
  speaking: {
    name: "Speaking",
    icon: Mic,
    chip: "bg-speaking-50 text-speaking-700 ring-speaking-200",
    solid: "bg-speaking-600",
    text: "text-speaking-600",
    soft: "bg-speaking-50",
    bar: "bg-speaking-500",
    border: "border-speaking-200",
    ring: "ring-speaking-200",
  },
};

export const SECTION_ORDER: SectionId[] = ["reading", "listening", "writing", "speaking"];

export const TASK_NAMES: Record<TaskId, string> = {
  complete_words: "Complete the Words",
  daily_life: "Read in Daily Life",
  academic_passage: "Read an Academic Passage",
  choose_response: "Listen and Choose a Response",
  conversation: "Listen to a Conversation",
  announcement: "Listen to an Announcement",
  academic_talk: "Listen to an Academic Talk",
  build_sentence: "Build a Sentence",
  email: "Write an Email",
  academic_discussion: "Write for an Academic Discussion",
  listen_repeat: "Listen and Repeat",
  interview: "Take an Interview",
};

export const OPEN_TASKS = new Set<TaskId>(["email", "academic_discussion", "listen_repeat", "interview"]);
