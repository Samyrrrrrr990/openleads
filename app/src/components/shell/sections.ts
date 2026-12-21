import {
  CircleCheckIcon,
  GlobeIcon,
  HouseIcon,
  KanbanSquareIcon,
  type LucideIcon,
  SendIcon,
  SettingsIcon,
  SparklesIcon,
  UsersIcon,
  WorkflowIcon,
} from "lucide-react";

export interface Page {
  key: string;
  label: string;
  /** Opens in the classic dashboard until the app has its own screen. */
  classic?: string;
}

export interface Section {
  key: string;
  label: string;
  icon: LucideIcon;
  /** Keyboard: "g" then this letter. */
  jump: string;
  pages: Page[];
  /** Under "More" in the sidebar: worth having, not where a day starts. */
  more?: boolean;
}

// The sections (5.6 added Sites: demo websites built in Studio). Everything the old sidebar had lives under one of them.
export const SECTIONS: Section[] = [
  { key: "today", label: "Today", icon: HouseIcon, jump: "t", pages: [] },
  { key: "ask", label: "Ask", icon: SparklesIcon, jump: "a", pages: [] },
  {
    key: "people",
    label: "People",
    icon: UsersIcon,
    jump: "p",
    pages: [
      { key: "people", label: "People" },
      { key: "companies", label: "Companies" },
      { key: "lists", label: "Lists" },
      { key: "known", label: "Who you know" },
      { key: "signals", label: "Signals" },
      { key: "find", label: "Find people", classic: "prospect" },
      { key: "import", label: "Import & enrich", classic: "import" },
      { key: "health", label: "Data health", classic: "health" },
    ],
  },
  {
    key: "outreach",
    label: "Outreach",
    icon: SendIcon,
    jump: "o",
    pages: [
      { key: "approvals", label: "Approvals" },
      { key: "sequences", label: "Sequences" },
      { key: "templates", label: "Templates" },
      { key: "warmup", label: "Warm-up" },
      { key: "compose", label: "Compose & send", classic: "compose" },
    ],
  },
  { key: "sites", label: "Sites", icon: GlobeIcon, jump: "b", pages: [], more: true },
  { key: "workflows", label: "Workflows", icon: WorkflowIcon, jump: "w", pages: [], more: true },
  {
    key: "pipeline",
    label: "Pipeline",
    icon: KanbanSquareIcon,
    jump: "d",
    more: true,
    pages: [
      { key: "deals", label: "Deals" },
      { key: "tasks", label: "Tasks" },
      { key: "activity", label: "Activity" },
      { key: "analytics", label: "Analytics" },
    ],
  },
  {
    key: "settings",
    label: "Settings",
    icon: SettingsIcon,
    jump: "s",
    pages: [
      { key: "connections", label: "Connections" },
      { key: "doctor", label: "Health" },
      { key: "autopilot", label: "Autopilot" },
      { key: "all", label: "All settings", classic: "settings" },
    ],
  },
];

export const DONE_ICON = CircleCheckIcon;

export function sectionOf(key: string): Section {
  return SECTIONS.find((s) => s.key === key) ?? SECTIONS[0];
}
