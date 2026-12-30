import { createRoot } from "react-dom/client";
import {
  type Dispatch,
  type FormEvent,
  type KeyboardEvent as ReactKeyboardEvent,
  type ReactNode,
  type SetStateAction,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from "react";
import {
  ArrowLeft,
  Bot,
  CalendarDays,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  CheckCircle2,
  Clock3,
  Compass,
  ExternalLink,
  ImageOff,
  LogIn,
  LogOut,
  LoaderCircle,
  Link2,
  MapPin,
  MessageCircle,
  Network,
  Plus,
  RotateCcw,
  Save,
  Send,
  ShieldCheck,
  Sparkles,
  Sun,
  Moon,
  Trash2,
  TriangleAlert,
  UserPlus,
  UserRound,
  UsersRound,
  X,
} from "lucide-react";
import "./index.css";
import { RevisionLandscape } from "./revision-landscape";
import { GuideLandscape } from "./guide-landscape";
import { DayWeather, useWeather } from "./weather";
import { text, type Language, type TextMessageKey } from "./i18n";
import {
  allocatedDays, cleanLocation, evenRoute, invalidRouteNames, quickRoute, RouteAllocation,
  routeDaysWarning, routeDestination, routeText, type RouteStop,
} from "./route-allocation";

type Source = { title: string; url: string };
type Visual = {
  image_url: string;
  image_page_url: string;
  image_alt: string;
  image_credit: string;
  image_license: string;
  image_data_base64?: string;
  image_media_type?: string;
};
type Entry = {
  id: string;
  day_index: number;
  start_time: string;
  end_time: string;
  notes?: string;
  city?: string | null;
  place: {
    name: string;
    description: string;
    visit_minutes_estimate: number;
    travel_minutes_estimate: number;
    opening_hours?: string;
    opening_hours_verified: boolean;
    source_references: Source[];
  };
};
type Plan = {
  plan_id?: string;
  destination: string;
  start_date: string;
  day_count: number;
  revision: number;
  summary: string;
  entries: Entry[];
  route_stops?: RouteStop[] | null;
};
type TurnResponse = {
  status: string;
  message: string;
  validation_issues: { code: string; message: string; entry_id?: string | null }[];
};
type ChatMessage = {
  id: string;
  role: "user" | "agent";
  content: string;
  issues?: string[];
  status?: string;
  source_references?: Source[];
};
type ApiState = {
  thread_id?: string;
  language: Language;
  csrf_token?: string;
  plan: Plan | null;
  pending: boolean;
  progress?: { percent: number; stage: string } | null;
  response: TurnResponse | null;
  visuals_by_entry?: Record<string, Visual>;
  conversation: {
    role: "user" | "assistant";
    content: string;
    source_references?: Source[];
  }[];
};
type SavedTourSummary = {
  id: string;
  title: string;
  destination: string;
  start_date: string;
  day_count: number;
  revision: number;
  saved_at: string;
};
type SavedTour = SavedTourSummary & {
  plan: Plan;
  visuals_by_entry?: Record<string, Visual>;
};
type SavedTourPage = {
  items: SavedTourSummary[];
  has_more: boolean;
  next_cursor: string | null;
};
type AuthState = {
  authenticated: boolean;
  user_id?: string;
  email?: string;
  csrf_token?: string;
  is_admin?: boolean;
  access_status?: "active" | "blocked" | "pending";
  login_methods?: ("google" | "password" | "email_otp")[];
};
type AdminUser = {
  id: string;
  email: string | null;
  created_at: string;
  access_status: "active" | "blocked" | "pending" | "deleting";
  is_admin: boolean;
  input_tokens: number | null;
  output_tokens: number | null;
  estimated_cost_usd: number | string | null;
};
type AdminUsersPage = {
  items: AdminUser[];
  usage_available: boolean;
  has_more: boolean;
  next_cursor: string | null;
};
type AdminUsageModel = {
  provider: string;
  model: string;
  role: string;
  input_tokens: number;
  output_tokens: number;
  estimated_cost_usd: number | string | null;
  unpriced_calls: number;
};
type AdminUsage = {
  input_tokens: number;
  output_tokens: number;
  estimated_cost_usd: number | string | null;
  unpriced_calls: number;
  by_model: AdminUsageModel[];
};
type AgentModelSettings = {
  provider: "openai" | "ollama";
  model: string;
  system_prompt: string;
  temperature: number;
  top_p: number;
  max_output_tokens: number;
};
type RuntimeAgentSettings = {
  coordinator: AgentModelSettings;
  planner: AgentModelSettings;
  chat: AgentModelSettings;
};
type RuntimeAgentSettingsResponse = {
  revision: number;
  settings: RuntimeAgentSettings;
};
type ClaimResult = {
  claimed_count: number;
  already_claimed_count: number;
  conflicts: unknown[];
};
type View = "itinerary" | "graph" | "saved" | "admin" | "admin-model-settings" | "admin-usage" | "profile";
type LocalizedMessage = TextMessageKey | "";
type FormErrorField = "destination" | "startDate" | "days" | "chat";
type FormErrors = Partial<Record<FormErrorField, TextMessageKey>>;
type GuideStep = 1 | 2 | 3 | 4 | 5;
type Theme = "light" | "dark";

function initialTheme(): Theme {
  try {
    const saved = window.localStorage.getItem("gtp-theme");
    if (saved === "light" || saved === "dark") return saved;
  } catch {
    // Storage can be unavailable in private or restricted browser contexts.
  }
  return window.matchMedia?.("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

function GuideScene({ step }: { step: GuideStep }) {
  return (
    <svg viewBox="0 0 200 112" className="guide-step-scene mt-4 w-full rounded-xl" aria-hidden="true" focusable="false">
      <rect x="12" y="12" width="176" height="88" rx="14" fill="#eff6ff" stroke="#bfdbfe" />
      <g className="guide-step-terrain" fill="none" stroke="#abc7eb" strokeWidth="1" strokeLinecap="round">
        <path d="M14 82c39-3 30-20 52-23 27-4 37 33 66 18 20-10 29-20 54-16M14 90c40-4 32-20 53-23 27-4 38 33 66 18 20-10 30-20 53-17M14 96c40-4 34-19 54-22 26-4 38 33 66 18 21-11 34-20 52-17" />
        <path d="M35 31v10m-5-5h10m127-8v13m-6.5-6.5h13" />
        <circle cx="38" cy="51" r="2" fill="#abc7eb" />
        <circle cx="165" cy="50" r="2" fill="#abc7eb" />
      </g>
      {step === 1 && <g fill="none" stroke="#2563eb" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round">
        <circle cx="77" cy="45" r="12" fill="#dbeafe" />
        <path d="M52 79c2-16 11-23 25-23s23 7 25 23" />
        <g className="guide-art-mark"><rect x="112" y="36" width="34" height="31" rx="6" fill="white" /><path d="M120 36v-5a9 9 0 0 1 18 0v5M122 52l6 6 10-12" /></g>
      </g>}
      {step === 2 && <g fill="none" stroke="#2563eb" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round">
        <path d="M42 40h68v43H42zM42 51h68M56 32v16M96 32v16" fill="white" />
        <circle cx="63" cy="65" r="4" fill="#60a5fa" stroke="none" /><circle cx="78" cy="65" r="4" fill="#60a5fa" stroke="none" />
        <g className="guide-art-mark"><path d="M145 36c-11 0-18 8-18 18 0 13 18 30 18 30s18-17 18-30c0-10-7-18-18-18Z" fill="white" /><circle cx="145" cy="54" r="6" /></g>
      </g>}
      {step === 3 && <g fill="none" stroke="#2563eb" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round">
        <rect x="44" y="28" width="112" height="57" rx="7" fill="white" /><path d="M59 44h47M59 55h67M59 66h52" />
        <g className="guide-art-mark"><circle cx="143" cy="75" r="13" fill="#dbeafe" /><path d="m137 75 4 4 8-9" /></g>
      </g>}
      {step === 4 && <g fill="none" stroke="#2563eb" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round">
        <path d="M37 35h91v37H70L55 83V72H37z" fill="white" /><path d="M60 49h43M60 59h29" />
        <g className="guide-art-mark"><path d="M112 57h51v29h-12l-10 9v-9h-29z" fill="#dbeafe" /><path d="M124 71h26" /></g>
      </g>}
      {step === 5 && <g fill="none" stroke="#2563eb" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round">
        <path d="M57 26h64l17 17v44H57z" fill="white" /><path d="M121 26v17h17M72 58h49M72 69h36" />
        <g className="guide-art-mark"><circle cx="140" cy="76" r="16" fill="#dbeafe" /><path d="m132 76 6 6 11-13" /></g>
      </g>}
    </svg>
  );
}
const savedToursPageSize = 50;
const adminUsersPageSize = 50;
const refreshableViews: Exclude<View, "graph" | "itinerary">[] = [
  "saved",
  "admin",
  "admin-model-settings",
  "admin-usage",
  "profile",
];
const dateLocale = (language: Language) =>
  language === "vi" ? "vi-VN" : "en-US";

function initialView(): View {
  if (window.location.pathname === "/admin/model-settings") return "admin-model-settings";
  if (window.location.pathname === "/admin/usage") return "admin-usage";
  if (window.location.pathname === "/admin") return "admin";
  const requested = new URLSearchParams(window.location.search).get("view");
  return requested && (refreshableViews as string[]).includes(requested)
    ? requested as View
    : "itinerary";
}

function formatDateOnly(value: string, language: Language): string {
  const date = new Date(`${value}T12:00:00Z`);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat(dateLocale(language), {
    dateStyle: "long",
    timeZone: "UTC",
  }).format(date);
}

const today = (() => {
  const date = new Date();
  const local = new Date(date.getTime() - date.getTimezoneOffset() * 60_000);
  return local.toISOString().slice(0, 10);
})();
const currentMonthStart = `${today.slice(0, 7)}-01`;

type DatePickerLabels = {
  startDate: string;
  calendarMonth: string;
  calendarYear: string;
  previousMonth: string;
  nextMonth: string;
  closeCalendar: string;
};

function isoDateToUtc(value: string): Date {
  const [year, month, day] = value.split("-").map(Number);
  return new Date(Date.UTC(year, month - 1, day, 12));
}

function utcDateToIso(value: Date): string {
  const year = value.getUTCFullYear().toString().padStart(4, "0");
  const month = (value.getUTCMonth() + 1).toString().padStart(2, "0");
  const day = value.getUTCDate().toString().padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function shiftIsoMonth(value: string, months: number): string {
  const current = isoDateToUtc(value);
  const targetMonth = new Date(
    Date.UTC(current.getUTCFullYear(), current.getUTCMonth() + months, 1, 12),
  );
  const lastDay = new Date(
    Date.UTC(targetMonth.getUTCFullYear(), targetMonth.getUTCMonth() + 1, 0, 12),
  ).getUTCDate();
  targetMonth.setUTCDate(Math.min(current.getUTCDate(), lastDay));
  return utcDateToIso(targetMonth);
}

function StartDatePicker({
  value,
  language,
  labels,
  disabled,
  invalid,
  describedBy,
  onChange,
}: {
  value: string;
  language: Language;
  labels: DatePickerLabels;
  disabled: boolean;
  invalid: boolean;
  describedBy?: string;
  onChange: (value: string) => void;
}) {
  const [open, setOpen] = useState(false);
  const [viewMonth, setViewMonth] = useState(value.slice(0, 7));
  const [focusedDate, setFocusedDate] = useState(value);
  const rootRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const dayButtonRefs = useRef(new Map<string, HTMLButtonElement>());
  const focusDayAfterChange = useRef(false);
  const locale = dateLocale(language);
  const weekStartsOn = language === "vi" ? 1 : 0;
  const monthDate = isoDateToUtc(`${viewMonth}-01`);
  const monthLabel = new Intl.DateTimeFormat(locale, {
    month: "long",
    year: "numeric",
    timeZone: "UTC",
  }).format(monthDate);
  const monthNameFormat = new Intl.DateTimeFormat(locale, {
    month: "long",
    timeZone: "UTC",
  });
  const monthOptions = Array.from({ length: 12 }, (_, index) => ({
    value: String(index + 1).padStart(2, "0"),
    label: monthNameFormat.format(new Date(Date.UTC(2021, index, 1, 12))),
  }));
  const viewedYear = Number(viewMonth.slice(0, 4));
  const yearOptions = Array.from(
    { length: Math.min(9999, viewedYear + 30) - Math.max(1000, viewedYear - 10) + 1 },
    (_, index) => Math.max(1000, viewedYear - 10) + index,
  );
  const weekdayFormat = new Intl.DateTimeFormat(locale, {
    weekday: "short",
    timeZone: "UTC",
  });
  const weekdayLongFormat = new Intl.DateTimeFormat(locale, {
    weekday: "long",
    timeZone: "UTC",
  });
  const fullDateFormat = new Intl.DateTimeFormat(locale, {
    dateStyle: "full",
    timeZone: "UTC",
  });
  const weekdayHeaders = Array.from({ length: 7 }, (_, index) => {
    const date = new Date(Date.UTC(2021, 7, 1 + weekStartsOn + index, 12));
    return {
      short: weekdayFormat.format(date),
      long: weekdayLongFormat.format(date),
    };
  });
  const firstWeekday = monthDate.getUTCDay();
  const leadingDays = (firstWeekday - weekStartsOn + 7) % 7;
  const daysInMonth = new Date(
    Date.UTC(monthDate.getUTCFullYear(), monthDate.getUTCMonth() + 1, 0, 12),
  ).getUTCDate();
  const cellCount = Math.ceil((leadingDays + daysInMonth) / 7) * 7;
  const gridStart = new Date(
    Date.UTC(
      monthDate.getUTCFullYear(),
      monthDate.getUTCMonth(),
      1 - leadingDays,
      12,
    ),
  );
  const calendarDates = Array.from({ length: cellCount }, (_, index) => {
    const date = new Date(gridStart);
    date.setUTCDate(gridStart.getUTCDate() + index);
    return date;
  });

  useEffect(() => {
    if (open && focusDayAfterChange.current) {
      dayButtonRefs.current.get(focusedDate)?.focus();
      focusDayAfterChange.current = false;
    }
  }, [focusedDate, open]);

  useEffect(() => {
    if (!open) return;
    const closeOnOutsidePointer = (event: PointerEvent) => {
      if (event.target instanceof Node && !rootRef.current?.contains(event.target)) {
        setOpen(false);
      }
    };
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        event.preventDefault();
        setOpen(false);
        triggerRef.current?.focus();
      }
    };
    document.addEventListener("pointerdown", closeOnOutsidePointer);
    document.addEventListener("keydown", closeOnEscape);
    return () => {
      document.removeEventListener("pointerdown", closeOnOutsidePointer);
      document.removeEventListener("keydown", closeOnEscape);
    };
  }, [open]);

  const focusDate = (date: Date) => {
    const next = utcDateToIso(date);
    focusDayAfterChange.current = true;
    setFocusedDate(next);
    setViewMonth(next.slice(0, 7));
  };

  const openCalendar = () => {
    focusDayAfterChange.current = true;
    setFocusedDate(value);
    setViewMonth(value.slice(0, 7));
    setOpen(true);
  };

  const closeCalendar = () => {
    setOpen(false);
    window.requestAnimationFrame(() => triggerRef.current?.focus());
  };

  const changeMonth = (amount: number) => {
    const next = shiftIsoMonth(`${viewMonth}-01`, amount);
    focusDayAfterChange.current = true;
    setViewMonth(next.slice(0, 7));
    setFocusedDate(next);
  };

  const jumpToMonth = (year: string, month: string) => {
    const nextMonth = `${year}-${month}`;
    focusDayAfterChange.current = false;
    setViewMonth(nextMonth);
    setFocusedDate(`${nextMonth}-01`);
  };

  const handleDayKeyDown = (
    event: ReactKeyboardEvent<HTMLButtonElement>,
    date: Date,
  ) => {
    const dayOffsets: Record<string, number> = {
      ArrowLeft: -1,
      ArrowRight: 1,
      ArrowUp: -7,
      ArrowDown: 7,
    };
    if (event.key in dayOffsets) {
      event.preventDefault();
      const next = new Date(date);
      next.setUTCDate(next.getUTCDate() + dayOffsets[event.key]);
      focusDate(next);
      return;
    }
    if (event.key === "Home" || event.key === "End") {
      event.preventDefault();
      const weekdayIndex = (date.getUTCDay() - weekStartsOn + 7) % 7;
      const next = new Date(date);
      next.setUTCDate(
        next.getUTCDate() + (event.key === "Home" ? -weekdayIndex : 6 - weekdayIndex),
      );
      focusDate(next);
      return;
    }
    if (event.key === "PageUp" || event.key === "PageDown") {
      event.preventDefault();
      const months = (event.key === "PageUp" ? -1 : 1) * (event.shiftKey ? 12 : 1);
      const next = isoDateToUtc(shiftIsoMonth(utcDateToIso(date), months));
      focusDate(next);
    }
  };

  return (
    <div className="relative mt-2" ref={rootRef}>
      <button
        type="button"
        id="start-date"
        ref={triggerRef}
        aria-labelledby="start-date-label start-date-value"
        aria-haspopup="dialog"
        aria-expanded={open}
        aria-controls={open ? "start-date-calendar" : undefined}
        aria-invalid={invalid}
        aria-describedby={describedBy}
        disabled={disabled}
        onClick={() => (open ? closeCalendar() : openCalendar())}
        className="flex min-h-12 w-full items-center justify-between rounded-xl border border-slate-300 bg-white px-3 text-left font-normal focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-600 disabled:cursor-not-allowed disabled:opacity-60"
      >
        <span id="start-date-value">{formatDateOnly(value, language)}</span>
        <CalendarDays size={18} aria-hidden="true" />
      </button>
      {open && (
        <div
          id="start-date-calendar"
          role="dialog"
          aria-label={labels.startDate}
          className="absolute left-0 top-full z-50 mt-2 w-[min(21rem,calc(100vw-2rem))] rounded-2xl border border-blue-100 bg-white p-3 shadow-xl"
        >
          <div className="mb-2 flex items-center justify-between gap-2">
            <button
              type="button"
              aria-label={labels.previousMonth}
              onClick={() => changeMonth(-1)}
              className="inline-flex size-11 items-center justify-center rounded-lg text-slate-700 hover:bg-blue-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-blue-600"
            >
              <ChevronLeft size={18} aria-hidden="true" />
            </button>
            <h3
              id="start-date-calendar-title"
              className="text-center font-semibold text-slate-900"
            >
              {monthLabel}
            </h3>
            <button
              type="button"
              aria-label={labels.nextMonth}
              onClick={() => changeMonth(1)}
              className="inline-flex size-11 items-center justify-center rounded-lg text-slate-700 hover:bg-blue-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-blue-600"
            >
              <ChevronRight size={18} aria-hidden="true" />
            </button>
            <button
              type="button"
              aria-label={labels.closeCalendar}
              onClick={closeCalendar}
              className="inline-flex size-11 items-center justify-center rounded-lg text-slate-600 hover:bg-blue-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-blue-600"
            >
              <X size={18} aria-hidden="true" />
            </button>
          </div>
          <div className="mb-2 grid grid-cols-[minmax(0,1fr)_5.5rem] gap-2">
            <label className="min-w-0 text-xs font-semibold text-slate-700">
              {labels.calendarMonth}
              <select
                aria-label={labels.calendarMonth}
                value={viewMonth.slice(5, 7)}
                onChange={(event) => jumpToMonth(viewMonth.slice(0, 4), event.target.value)}
                className="mt-1 min-h-11 w-full rounded-lg border border-slate-300 bg-white px-2 text-sm text-slate-900 focus-visible:outline focus-visible:outline-2 focus-visible:outline-blue-600"
              >
                {monthOptions.map((month) => (
                  <option key={month.value} value={month.value}>{month.label}</option>
                ))}
              </select>
            </label>
            <label className="text-xs font-semibold text-slate-700">
              {labels.calendarYear}
              <select
                aria-label={labels.calendarYear}
                value={viewMonth.slice(0, 4)}
                onChange={(event) => jumpToMonth(event.target.value, viewMonth.slice(5, 7))}
                className="mt-1 min-h-11 w-full rounded-lg border border-slate-300 bg-white px-2 text-center text-sm text-slate-900 focus-visible:outline focus-visible:outline-2 focus-visible:outline-blue-600"
              >
                {yearOptions.map((year) => <option key={year} value={year}>{year}</option>)}
              </select>
            </label>
          </div>
          <table
            aria-labelledby="start-date-calendar-title"
            className="w-full table-fixed text-center text-sm"
          >
            <thead>
              <tr>
                {weekdayHeaders.map((weekday, index) => (
                  <th className="h-9 font-medium text-slate-500" key={index} scope="col">
                    <abbr className="no-underline" title={weekday.long}>
                      {weekday.short}
                    </abbr>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {Array.from({ length: cellCount / 7 }, (_, row) => (
                <tr key={row}>
                  {calendarDates.slice(row * 7, row * 7 + 7).map((date) => {
                    const isoDate = utcDateToIso(date);
                    const isCurrentMonth = date.getUTCMonth() === monthDate.getUTCMonth();
                    const isSelected = isoDate === value;
                    const isToday = isoDate === today;
                    return (
                      <td className="p-0.5" key={isoDate}>
                        <button
                          type="button"
                          ref={(element) => {
                            if (element) dayButtonRefs.current.set(isoDate, element);
                            else dayButtonRefs.current.delete(isoDate);
                          }}
                          tabIndex={isoDate === focusedDate ? 0 : -1}
                          aria-label={fullDateFormat.format(date)}
                          aria-pressed={isSelected}
                          aria-current={isToday ? "date" : undefined}
                          onClick={() => {
                            onChange(isoDate);
                            closeCalendar();
                          }}
                          onKeyDown={(event) => handleDayKeyDown(event, date)}
                          className={`min-h-11 w-full rounded-lg font-medium focus-visible:outline focus-visible:outline-2 focus-visible:outline-blue-600 ${isSelected ? "bg-primary text-white" : isToday ? "border border-primary text-primary" : "text-slate-800 hover:bg-blue-50"} ${isCurrentMonth ? "" : "text-slate-400"}`}
                        >
                          {date.getUTCDate()}
                        </button>
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    credentials: "same-origin",
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as {
      detail?: string;
    } | null;
    throw new ApiError(body?.detail || response.statusText, response.status);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

class ApiError extends Error {
  constructor(message: string, readonly status: number) {
    super(message);
    this.name = "ApiError";
  }
}

function apiErrorMessageKey(
  error: unknown,
  fallback: TextMessageKey,
): TextMessageKey {
  if (!(error instanceof ApiError)) return fallback;
  if (error.status === 401) return "sessionExpired";
  if (error.status === 409) return "turnPending";
  if (error.status === 429) return "turnRateLimited";
  if (error.status === 503) return "serviceUnavailable";
  return fallback;
}
function FieldError({ message }: { message?: string }) {
  return message ? (
    <p className="mt-1 text-sm font-medium text-red-700">{message}</p>
  ) : null;
}
function Photo({ visual, placeName, language }: { visual?: Visual; placeName: string; language: Language }) {
  const labels = text(language);
  if (!visual)
    return (
      <div className="flex items-start gap-2 rounded-xl border border-dashed border-blue-200 bg-blue-50/70 px-3 py-3 text-sm leading-5 text-slate-600">
        <ImageOff className="mt-0.5 size-4 shrink-0 text-slate-500" aria-hidden="true" />
        <span>{labels.photoUnavailable} {placeName}.</span>
      </div>
    );
  return (
    <figure>
      <a
        href={visual.image_page_url}
        target="_blank"
        rel="noreferrer"
        className="block overflow-hidden rounded-2xl focus-visible:outline focus-visible:outline-4 focus-visible:outline-blue-300"
      >
        <img
          src={
            visual.image_data_base64 && visual.image_media_type
              ? `data:${visual.image_media_type};base64,${visual.image_data_base64}`
              : visual.image_url
          }
          alt={visual.image_alt}
          className="aspect-[16/9] w-full object-cover"
          loading="lazy"
        />
      </a>
      <figcaption className="mt-2 text-xs leading-5 text-slate-500">
        {labels.photoCredit}: {visual.image_credit} · {visual.image_license} ·{" "}
        <a
          href={visual.image_page_url}
          target="_blank"
          rel="noreferrer"
          className="font-semibold text-blue-700 underline underline-offset-2 hover:text-blue-900"
        >
          {labels.photoSource}
        </a>
      </figcaption>
    </figure>
  );
}
function TurnStatus({
  response,
  language,
  simple = false,
  className = "mt-6",
}: {
  response: TurnResponse | null;
  language: Language;
  simple?: boolean;
  className?: string;
}) {
  if (!response) return null;
  const labels = text(language);
  const committed = response.status === "committed";
  const statusLabel = response.status === "committed"
    ? labels.statusCommitted
    : response.status === "rejected"
      ? labels.statusRejected
      : response.status === "unchanged"
        ? labels.statusUnchanged
        : response.status === "provider_error"
          ? labels.statusProviderError
          : response.status === "needs_input"
            ? labels.statusNeedsInput
            : response.status;
  const tone = committed
    ? "committed"
    : response.status === "unchanged"
      ? "unchanged"
      : response.status === "provider_error"
        ? "error"
        : "attention";
  const message = simple
    ? statusLabel
    : response.message;
  return (
    <section
      className={`planner-turn-status ${tone} rise rounded-2xl border p-4 ${className}`}
      role="status"
      aria-live="polite"
    >
      <div className="flex gap-3">
        <CheckCircle2 className="shrink-0" aria-hidden="true" />
        <div>
          <p className="font-semibold">{message}</p>
          {!simple && <p className="mt-1 text-xs font-semibold">{statusLabel}</p>}
          {!simple && response.validation_issues.filter((issue) => issue.message !== response.message).map((issue, index) => (
            <p className="mt-1 text-sm" key={`${issue.code}:${issue.entry_id ?? ""}:${index}`}>
              {issue.message}
            </p>
          ))}
        </div>
      </div>
    </section>
  );
}
function ExplorationArt() {
  return (
    <div className="exploration-art" aria-hidden="true">
      <svg viewBox="0 0 640 200" fill="none" focusable="false">
        <circle cx="480" cy="72" r="38" fill="currentColor" opacity=".14" />
        <circle cx="480" cy="72" r="55" stroke="currentColor" opacity=".25" />
        <path d="M0 165 100 72 177 132 286 36 409 151 492 107 640 183V200H0Z" fill="currentColor" opacity=".1" />
        <path d="m0 165 100-93 77 60L286 36l123 115 83-44 148 76M244 73l42 15 23-30" stroke="currentColor" strokeWidth="2" opacity=".55" />
        <path d="M0 185c115-32 162 23 276-2s183-18 364 3" stroke="currentColor" opacity=".35" />
      </svg>
      <Compass className="exploration-compass" strokeWidth={1} />
    </div>
  );
}

const journeyCopy = {
  vi: { time: "Đổi giờ", replace: "Thay điểm", remove: "Bỏ điểm",
    copy: "Tạo bản có thể chỉnh sửa", confirm: "Thay lịch trình và cuộc trò chuyện đang làm? Tour đã lưu sẽ giữ nguyên.",
    error: "Không thể tạo bản chỉnh sửa. Hãy tải lại và thử lại.", changes: "Thay đổi đã áp dụng",
    unchanged: "Lịch trình không thay đổi.", before: "Trước", after: "Sau", none: "Không có" },
  en: { time: "Change time", replace: "Replace stop", remove: "Remove stop",
    copy: "Create editable copy", confirm: "Replace the working itinerary and conversation? The saved tour stays unchanged.",
    error: "Could not create an editable copy. Reload and try again.", changes: "Applied changes",
    unchanged: "The itinerary was not changed.", before: "Before", after: "After", none: "None" },
};
type StopAction = "time" | "replace" | "remove";

function RevisionChanges({ before, after, language }: { before: Plan; after: Plan; language: Language }) {
  const copy = journeyCopy[language];
  const labels = text(language);
  const slot = (entry?: Entry) => entry
    ? [labels.day + " " + entry.day_index, entry.start_time.slice(0, 5) + "–" + entry.end_time.slice(0, 5), entry.place.name].join(" · ")
    : copy.none;
  const previous = new Map(before.entries.map((entry) => [entry.id, entry]));
  const next = new Map(after.entries.map((entry) => [entry.id, entry]));
  const changed = [...new Set([...previous.keys(), ...next.keys()])].filter((id) => slot(previous.get(id)) !== slot(next.get(id)));
  const trip = (plan: Plan) => [plan.destination, formatDateOnly(plan.start_date, language), String(plan.day_count)].join(" · ");
  return <section className="journey-sources my-4 p-3" role="status">
    <h3 className="font-semibold">{copy.changes} · v{before.revision} → v{after.revision}</h3>
    {trip(before) !== trip(after) && <p className="text-sm">{copy.before}: {trip(before)} → {copy.after}: {trip(after)}</p>}
    {!changed.length && before.summary !== after.summary && <p className="text-sm">{copy.before}: {before.summary} → {copy.after}: {after.summary}</p>}
    <ul className="mt-2 list-disc space-y-1 pl-5 text-sm">
      {changed.slice(0, 6).map((id) => <li key={id}>{copy.before}: {slot(previous.get(id))} → {copy.after}: {slot(next.get(id))}</li>)}
      {changed.length > 6 && <li>+{changed.length - 6}</li>}
    </ul>
  </section>;
}

function PlanView({
  plan,
  visuals,
  loading,
  language,
  statusLabel,
  titleId = "itinerary-title",
  headerAction,
  showWeather = false,
  onStopAction,
}: {
  plan: Plan;
  visuals: Record<string, Visual>;
  loading: boolean;
  language: Language;
  statusLabel?: string;
  titleId?: string;
  headerAction?: ReactNode;
  showWeather?: boolean;
  onStopAction?: (action: StopAction, entry: Entry) => void;
}) {
  const weather = useWeather(showWeather ? plan.plan_id : undefined, plan.revision);
  const labels = text(language);
  const days = Array.from({ length: plan.day_count }, (_, index) => index + 1);
  const [activeDay, setActiveDay] = useState(1);
  const dayDate = (day: number) => {
    const date = isoDateToUtc(plan.start_date);
    date.setUTCDate(date.getUTCDate() + day - 1);
    return Number.isNaN(date.getTime()) ? "" : utcDateToIso(date);
  };
  const routeCities = plan.route_stops?.flatMap(({ location, days }) => Array<string>(days).fill(location)) ?? [];
  // The committed day allocation is authoritative. Old plans may instead carry
  // an explicit city per stop; trust only a complete, unanimous day. A free-text
  // trip destination alone does not identify a specific day's city.
  const dayCities = days.map((day) => {
    const allocated = routeCities[day - 1];
    if (allocated) return allocated;
    const cities = plan.entries.filter((entry) => entry.day_index === day)
      .map((entry) => entry.city?.trim());
    const firstCity = cities[0];
    return firstCity && cities.every((city) => city === firstCity) ? firstCity : undefined;
  });
  useEffect(() => {
    const syncAnchor = () => {
      const match = /^#itinerary-day-(\d+)$/.exec(window.location.hash);
      const day = Number(match?.[1]);
      setActiveDay(day > 0 && day <= plan.day_count ? day : 1);
    };
    syncAnchor();
    window.addEventListener("hashchange", syncAnchor);
    return () => window.removeEventListener("hashchange", syncAnchor);
  }, [plan.plan_id, plan.day_count]);
  const sourceCount = plan.entries.reduce(
    (total, entry) => total + entry.place.source_references.length,
    0,
  );

  return (
    <section aria-labelledby={titleId} className="journey-journal rise mt-8">
      <div className="journey-cover mb-5 grid items-start gap-5">
        <div className="journey-identity min-w-0">
          <div className="flex flex-wrap gap-2">
            <p className="journey-status text-sm font-semibold">
              <ShieldCheck size={17} aria-hidden="true" />
              {statusLabel ?? labels.scheduleChecked}
            </p>
            <p className={`journey-evidence-status text-sm font-semibold ${sourceCount ? "has-sources" : "no-sources"}`}>
              <Link2 size={16} aria-hidden="true" />
              {sourceCount ? labels.sourceLinksAvailable : labels.noSourceLinks}
            </p>
          </div>
          <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1">
            <h2 id={titleId} tabIndex={-1} className="journey-destination min-w-0 font-heading text-3xl font-bold tracking-tight sm:text-5xl">
              {plan.destination}
            </h2>
            <span className="journey-revision shrink-0">v{plan.revision}</span>
          </div>
          <p className="mt-3 text-sm text-slate-600">
            <time dateTime={plan.start_date}>{formatDateOnly(plan.start_date, language)}</time>
            {" · "}{plan.day_count} {plan.day_count === 1 ? labels.dayUnitSingular : labels.dayUnitPlural}
          </p>
        </div>
        {headerAction && <div className="min-w-0">{headerAction}</div>}
      </div>
      {plan.summary && (
        <p className="mb-5 max-w-3xl text-slate-700">{plan.summary}</p>
      )}
      {loading && (
        <p
          className="mb-4 inline-flex items-center gap-2 text-sm text-slate-600"
          role="status"
        >
          <LoaderCircle className="size-4 animate-spin" />
          {labels.findingPhotos}
        </p>
      )}
      {days.length > 1 && (
        <nav className="journey-tabs mb-6" aria-label={labels.dayNavigation}>
          <div className="journey-tabs-scroll">
            {days.map((day) => (
              <a
                key={day}
                href={`#itinerary-day-${day}`}
                aria-current={activeDay === day ? "location" : undefined}
                onClick={(event) => {
                  if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
                  setActiveDay(day);
                  document.getElementById("itinerary-day-" + day)?.focus({ preventScroll: true });
                }}
                className={"inline-flex min-h-11 shrink-0 flex-col items-start justify-center rounded-xl border px-4 py-2 text-sm font-semibold transition focus-visible:outline focus-visible:outline-2 " + (activeDay === day ? "border-primary bg-primary text-white" : "border-blue-100 bg-white text-blue-800 hover:bg-blue-50")}
              >
                <span>{labels.day} {day}</span>
                <span className="text-xs">
                  {dayDate(day) && <time dateTime={dayDate(day)}>{formatDateOnly(dayDate(day), language)}</time>}
                  {dayDate(day) && dayCities[day - 1] && " · "}
                  {dayCities[day - 1]}
                </span>
              </a>
            ))}
          </div>
        </nav>
      )}
      <div className="grid gap-5">
        {days.map((day) => {
          let elapsed = 0;
          const transfer = plan.route_stops?.findIndex((stop) => {
            const begins = elapsed + 1 === day;
            elapsed += stop.days;
            return begins;
          }) ?? -1;
          const routeStops = plan.route_stops;
          const entries = plan.entries
            .filter((entry) => entry.day_index === day)
            .sort((a, b) =>
              a.start_time.localeCompare(b.start_time) ||
              a.end_time.localeCompare(b.end_time) ||
              a.id.localeCompare(b.id),
            );
          const date = isoDateToUtc(plan.start_date);
          date.setUTCDate(date.getUTCDate() + day - 1);
          const isoDay = Number.isNaN(date.getTime()) ? "" : utcDateToIso(date);
          return (
            <article
              id={`itinerary-day-${day}`}
              tabIndex={-1}
              className="journey-day scroll-mt-24 rounded-3xl border border-blue-100 bg-white p-5 sm:scroll-mt-28 sm:p-8"
              key={day}
            >
              <header className="journey-day-header">
                <h3 className="flex items-center gap-3 font-heading text-lg font-bold text-slate-900">
                  <span className="journey-day-number grid size-10 shrink-0 place-items-center rounded-2xl bg-primary text-white" aria-hidden="true">{String(day).padStart(2, "0")}</span>
                  {labels.day} {day}
                </h3>
                <div className="journey-day-meta">
                  {isoDay && <time dateTime={isoDay}>{formatDateOnly(isoDay, language)}</time>}
                  <span>{entries.length} {entries.length === 1 ? labels.stopCountSingular : labels.stopCountPlural}</span>
                </div>
              </header>
              {routeStops && transfer > 0 && (
                <p className="mt-3 rounded-lg border border-slate-300 px-3 py-2 text-sm">
                  <strong>{routeStops[transfer - 1].location} → {routeStops[transfer].location}</strong>
                  <span className="block">{routeText[language].transfer}</span>
                </p>
              )}
              {weather && <DayWeather report={weather} date={isoDay} language={language} />}
              <div className="mt-5 space-y-6 border-t border-blue-100 pt-5">
                {entries.length ? (
                  entries.map((entry, index) => (
                    <article
                      className={`journey-stop grid gap-4 border-l-2 border-blue-200 pl-5 ${visuals[entry.id] ? "lg:grid-cols-[minmax(0,1fr)_minmax(18rem,0.7fr)] lg:gap-8" : ""}`}
                      key={entry.id}
                    >
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-2 text-sm font-semibold text-blue-700">
                          <Clock3 size={16} aria-hidden="true" />
                          {entry.start_time.slice(0, 5)}–
                          {entry.end_time.slice(0, 5)}{" "}
                          <span className="text-slate-500">·</span> {labels.stop}{" "}
                          {index + 1}
                        </div>
                        <h4 className="mt-3 font-heading text-xl font-semibold text-slate-900 sm:text-2xl">
                          {entry.place.name}
                        </h4>
                        <p className="mt-1 text-slate-600">
                          {entry.place.description}
                        </p>
                        <div className="mt-3 flex flex-wrap gap-2 text-sm font-semibold">
                          <span className="rounded-full bg-blue-100 px-3 py-1 text-blue-800">
                            {labels.visit} ~
                            {entry.place.visit_minutes_estimate} {labels.minutes}
                          </span>
                          <span className="rounded-full bg-blue-50 px-3 py-1 text-blue-700">
                            {labels.travel} ~
                            {entry.place.travel_minutes_estimate} {labels.minutes}
                          </span>
                          <span className={`rounded-full px-3 py-1 ${entry.place.opening_hours_verified ? "bg-blue-50 text-slate-700" : "bg-amber-50 text-amber-900"}`}>
                            {labels.hours}:{" "}
                            {entry.place.opening_hours_verified
                              ? entry.place.opening_hours
                              : labels.unverified}
                          </span>
                        </div>
                        {entry.notes && (
                          <p className="mt-3 text-sm text-slate-600">
                            {entry.notes}
                          </p>
                        )}
                        {entry.place.source_references.length > 0 && (
                          <details className="journey-sources group mt-4">
                            <summary className="journey-source-label cursor-pointer rounded-md py-1 focus-visible:outline focus-visible:outline-2">
                              <span aria-hidden="true" className="inline-block transition-transform group-open:rotate-90">›</span>
                              {labels.stopSources} ({entry.place.source_references.length})
                            </summary>
                            <ul className="mt-2 flex flex-wrap gap-2">
                              {entry.place.source_references.map((source) => (
                                <li className="min-w-0 max-w-full" key={source.url}>
                                  <a
                                    className="journey-source-link"
                                    href={source.url}
                                    target="_blank"
                                    rel="noreferrer"
                                  >
                                    <span>{source.title}</span>
                                    <ExternalLink size={14} className="shrink-0" aria-hidden="true" />
                                  </a>
                                </li>
                              ))}
                            </ul>
                          </details>
                        )}
                        {entry.place.source_references.length === 0 && (
                          <p className="journey-no-sources mt-4 text-sm font-semibold">
                            <Link2 size={15} aria-hidden="true" />
                            {labels.noStopSources}
                          </p>
                        )}
                        {onStopAction && (
                          <div role="group" aria-label={entry.place.name} className="mt-3 flex flex-wrap gap-2">
                            {(["time", "replace", "remove"] as const).map((action) => (
                              <button key={action} type="button" className="min-h-11 rounded-md border border-blue-100 px-3 text-sm font-semibold text-blue-800 hover:bg-blue-50 focus-visible:outline focus-visible:outline-2"
                                onClick={() => onStopAction(action, entry)}>
                                {journeyCopy[language][action]}
                              </button>
                            ))}
                          </div>
                        )}
                      </div>
                      <div className="min-w-0">
                        <Photo
                          visual={visuals[entry.id]}
                          placeName={entry.place.name}
                          language={language}
                        />
                      </div>
                    </article>
                  ))
                ) : (
                  <p className="text-slate-500">
                    {labels.noStops}
                  </p>
                )}
              </div>
            </article>
          );
        })}
      </div>
    </section>
  );
}
function GraphView({
  svg,
  imageLoading,
  imageUnavailable,
  fallbackLoading,
  error,
  onImageLoad,
  onImageError,
  onBack,
  language,
}: {
  svg: string;
  imageLoading: boolean;
  imageUnavailable: boolean;
  fallbackLoading: boolean;
  error: LocalizedMessage;
  onImageLoad: () => void;
  onImageError: () => void;
  onBack: () => void;
  language: Language;
}) {
  const labels = text(language);
  return (
    <section aria-labelledby="graph-title" className="rise mt-8">
      <button
        type="button"
        onClick={onBack}
        className="inline-flex min-h-11 items-center gap-2 rounded-xl px-3 font-semibold text-slate-700 hover:bg-blue-100"
      >
        <ArrowLeft size={18} />
        {labels.back}
      </button>
      <div className="mt-4 rounded-3xl border border-blue-100 bg-white p-5 shadow-sm sm:p-7">
        <p className="inline-flex items-center gap-2 rounded-full bg-blue-50 px-3 py-1 text-sm font-semibold text-blue-700">
          <Network size={16} />
          {labels.readOnly}
        </p>
        <h1 id="graph-title" className="mt-4 font-heading text-2xl font-bold">
          {labels.graphTitle}
        </h1>
        <p className="mt-2 max-w-3xl text-slate-600">
          {labels.graphDescription}
        </p>
        {!imageUnavailable && (
          <figure
            className="mt-6 min-h-72 overflow-hidden rounded-2xl border border-slate-300 bg-blue-50 p-3 sm:p-6"
            aria-busy={imageLoading}
          >
            {imageLoading && (
              <p className="flex items-center gap-2 text-slate-600" role="status">
                <LoaderCircle className="animate-spin" />
                {labels.graphLoading}
              </p>
            )}
            <img
              src="/api/graph/image"
              alt={labels.graphAlt}
              className="graph-image mx-auto max-h-[70dvh] max-w-full object-contain"
              decoding="async"
              onLoad={onImageLoad}
              onError={onImageError}
            />
            <figcaption className="mt-3 text-sm text-slate-600">
              {labels.graphCaption}
            </figcaption>
          </figure>
        )}
        {imageUnavailable && (
          <>
            <p
              className="mt-6 rounded-xl bg-amber-50 p-4 text-amber-900"
              role="status"
            >
              {labels.graphFallback}
            </p>
            {fallbackLoading && (
              <p className="mt-6 flex items-center gap-2 text-slate-600" role="status">
                <LoaderCircle className="animate-spin" />
                {labels.graphFallbackLoading}
              </p>
            )}
            {error && (
              <p
                className="mt-6 rounded-xl bg-red-50 p-4 text-red-800"
                role="alert"
              >
                {labels[error]}
              </p>
            )}
            {svg && (
              <div
                className="graph-svg mt-6 overflow-hidden rounded-2xl border border-slate-300 bg-blue-50 p-3 sm:p-6"
                role="img"
                aria-label={labels.graphAlt}
                dangerouslySetInnerHTML={{ __html: svg }}
              />
            )}
          </>
        )}
      </div>
    </section>
  );
}

function ChatBubble({
  role,
  content,
  issues = [],
  status,
  source_references = [],
  language,
}: Pick<ChatMessage, "role" | "content" | "issues" | "status" | "source_references"> & { language: Language }) {
  const labels = text(language);
  const agent = role === "agent";
  const statusLabel =
    status === "committed"
      ? labels.statusCommitted
      : status === "rejected"
        ? labels.statusRejected
        : status === "unchanged"
          ? labels.statusUnchanged
          : status === "provider_error"
            ? labels.statusProviderError
            : status === "needs_input"
              ? labels.statusNeedsInput
              : status;
  const statusTone = status === "committed"
    ? "committed"
    : status === "unchanged"
      ? "unchanged"
      : status === "provider_error"
        ? "error"
        : "attention";
  return (
    <div className={`flex ${agent ? "justify-start" : "justify-end"}`}>
      <div className={`max-w-[88%] ${agent ? "items-start" : "items-end"}`}>
        <div
          className={`mb-1 flex items-center gap-1.5 text-xs font-bold ${agent ? "text-slate-500" : "justify-end text-blue-700"}`}
        >
          {agent ? (
            <Bot size={13} aria-hidden="true" />
          ) : (
            <UserRound size={13} aria-hidden="true" />
          )}
          {agent ? labels.assistant : labels.you}
        </div>
        <div
          className={`rounded-2xl px-4 py-3 text-sm leading-6 shadow-sm ${agent ? "rounded-tl-md bg-blue-50 text-slate-900" : "rounded-tr-md bg-primary text-white"}`}
        >
          <p className="whitespace-pre-wrap break-words">{content}</p>
          {status && (
            <p
              className={`mt-2 border-t pt-2 ${agent ? "border-slate-300" : "border-white/25"}`}
            >
              <span className={`chat-turn-status ${statusTone}`} role="status">
                {statusLabel}
              </span>
            </p>
          )}
          {issues.length > 0 && (
            <ul
              className={`mt-2 list-disc space-y-1 border-t pt-2 pl-4 text-xs ${agent ? "border-slate-300 text-slate-600" : "border-white/25 text-blue-900"}`}
            >
              {issues.map((issue) => (
                <li key={issue}>{issue}</li>
              ))}
            </ul>
          )}
          {source_references.length > 0 && (
            <div className="mt-2 flex flex-wrap gap-x-3 gap-y-1 border-t border-slate-300 pt-2 text-xs">
              {source_references.map((source) => (
                <a
                  key={source.url}
                  href={source.url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 font-semibold text-accent hover:underline"
                >
                  {source.title}
                  <ExternalLink size={12} />
                </a>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

function ChatWidget({
  open,
  onOpenChange,
  state,
  message,
  setMessage,
  errors,
  setErrors,
  submitting,
  requestError,
  onSend,
  language,
  saveButtonRef,
  tripSubmitButtonRef,
  desktopTriggerRef,
  lastTurnSource,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  state: ApiState;
  message: string;
  setMessage: Dispatch<SetStateAction<string>>;
  errors: FormErrors;
  setErrors: Dispatch<SetStateAction<FormErrors>>;
  submitting: boolean;
  requestError: LocalizedMessage;
  onSend: (message: string) => Promise<boolean>;
  language: Language;
  saveButtonRef: { current: HTMLButtonElement | null };
  tripSubmitButtonRef: { current: HTMLButtonElement | null };
  desktopTriggerRef: { current: HTMLButtonElement | null };
  lastTurnSource: "itinerary" | "chat" | null;
}) {
  const labels = text(language);
  const inputRef = useRef<HTMLInputElement>(null);
  const launcherRef = useRef<HTMLButtonElement>(null);
  const wasOpen = useRef(false);
  const messages: ChatMessage[] = state.conversation.map((turn, index) => ({
    id: `session-${index}-${turn.role}`,
    role: turn.role === "assistant" ? "agent" : "user",
    content: turn.content,
    source_references: turn.source_references,
  }));
  let lastAgentMessage = -1;
  messages.forEach((turn, index) => {
    if (turn.role === "agent") lastAgentMessage = index;
  });

  useEffect(() => {
    if (!open) {
      if (wasOpen.current) {
        const launcher = launcherRef.current;
        if (launcher?.getClientRects().length) launcher.focus();
        else desktopTriggerRef.current?.focus();
      }
      wasOpen.current = false;
      return;
    }
    wasOpen.current = true;
    const frame = window.requestAnimationFrame(() => inputRef.current?.focus());
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") onOpenChange(false);
    };
    window.addEventListener("keydown", closeOnEscape);
    return () => {
      window.cancelAnimationFrame(frame);
      window.removeEventListener("keydown", closeOnEscape);
    };
  }, [desktopTriggerRef, onOpenChange, open]);

  useEffect(() => {
    const launcher = launcherRef.current;
    // The dialog has its own close control. A moving launcher must never cover its composer.
    if (!launcher || open) return;
    let frame = 0;
    const updatePosition = () => {
      frame = 0;
      launcher.style.bottom = "";
      if (window.innerWidth >= 768) return;
      const launcherLeft = window.innerWidth - 16 - launcher.offsetWidth;
      let bottom = 16;
      const mobileRevisionProgress = document.querySelector("main [data-mobile-revision-progress]");
      const controls = "main h1, main h2, main h3, main h4, main input, main select, main textarea, main button, main a[href], main [role='heading']";
      const obstacles = document.querySelectorAll<HTMLElement>(
        window.innerWidth < 640 && mobileRevisionProgress
          ? controls + ", main .revision-form-note, main [data-mobile-revision-progress]"
          : controls,
      );
      const boundsByControl = Array.from(obstacles)
        .filter((control) => control.getClientRects().length > 0)
        .map((control) => control.getBoundingClientRect())
        .sort((a, b) => b.top - a.top);
      for (const bounds of boundsByControl) {
        const launcherTop = window.innerHeight - bottom - launcher.offsetHeight;
        const launcherBottom = window.innerHeight - bottom;
        if (
          bounds.right > launcherLeft &&
          bounds.left < window.innerWidth - 16 &&
          bounds.top < launcherBottom &&
          bounds.bottom > launcherTop
        ) {
          bottom = window.innerHeight - bounds.top + 12;
        }
      }
      const maxBottom = Math.max(16, window.innerHeight - launcher.offsetHeight - 16);
      launcher.style.bottom = `${Math.min(bottom, maxBottom)}px`;
    };
    const schedulePosition = () => {
      if (frame) return;
      frame = window.requestAnimationFrame(updatePosition);
    };
    schedulePosition();
    const layoutObserver = new ResizeObserver(schedulePosition);
    layoutObserver.observe(document.body);
    const form = tripSubmitButtonRef.current?.form;
    if (form) {
      layoutObserver.observe(form);
      if (form.parentElement) layoutObserver.observe(form.parentElement);
    }
    if (saveButtonRef.current) layoutObserver.observe(saveButtonRef.current);
    let active = true;
    void document.fonts.ready.then(() => {
      if (active) schedulePosition();
    });
    window.addEventListener("scroll", schedulePosition, { passive: true });
    window.addEventListener("resize", schedulePosition);
    return () => {
      active = false;
      layoutObserver.disconnect();
      window.removeEventListener("scroll", schedulePosition);
      window.removeEventListener("resize", schedulePosition);
      window.cancelAnimationFrame(frame);
      launcher.style.bottom = "";
    };
  }, [open, saveButtonRef, tripSubmitButtonRef, state.plan]);

  const submitChat = (event: FormEvent) => {
    event.preventDefault();
    if (!message.trim()) {
      setErrors((current) => ({
        ...current,
        chat: "chatRequired",
      }));
      return;
    }
    setErrors((current) => ({ ...current, chat: undefined }));
    const sent = message.trim();
    void onSend(sent).then((accepted) => {
      if (accepted) setMessage((current) => (current === sent ? "" : current));
    });
  };

  return (
    <>
      {open && (
        <section
          id="chat-panel"
          className="chat-panel fixed bottom-24 right-4 z-40 flex h-[min(620px,calc(100dvh-7rem))] w-[calc(100vw-2rem)] max-w-md flex-col overflow-hidden rounded-3xl border border-blue-200 bg-white shadow-2xl shadow-blue-950/15 sm:right-6"
          role="dialog"
          aria-labelledby="chat-panel-title"
        >
          <header className="flex items-center justify-between gap-3 border-b border-slate-700 bg-ink px-4 py-4 text-white sm:px-5">
            <div className="flex min-w-0 items-center gap-3">
              <span className="grid size-10 shrink-0 place-items-center rounded-2xl bg-blue-600">
                <Bot aria-hidden="true" />
              </span>
              <div className="min-w-0">
                <h2 id="chat-panel-title" className="font-heading font-bold">
                  {labels.chatTitle}
                </h2>
                <p className="truncate text-sm text-slate-300">
                  {labels.chatSubtitle}
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => onOpenChange(false)}
              className="inline-flex min-h-11 min-w-11 shrink-0 items-center justify-center rounded-xl text-slate-200 transition hover:bg-white/10 hover:text-white"
              aria-label={labels.closeChat}
              title={labels.closeChat}
            >
              <X size={20} aria-hidden="true" />
            </button>
          </header>

          <div className="min-h-0 flex-1 overflow-y-auto bg-white p-4 sm:p-5">
            <div className="space-y-4">
              {messages.length === 0 && (
                <>
                  <ChatBubble
                    role="agent"
                    content={state.plan ? labels.chatEmpty : labels.chatBeforePlan}
                    language={language}
                  />
                  {state.plan && <div className="ml-auto grid max-w-[88%] gap-2">
                    {labels.chatExamples.map((example) => (
                      <button
                        type="button"
                        key={example}
                        onClick={() => setMessage(example)}
                        className="min-h-11 rounded-xl border border-blue-200 bg-blue-50 px-3 text-left text-sm font-semibold text-slate-700 transition hover:border-primary hover:bg-blue-100"
                      >
                        {example}
                      </button>
                    ))}
                  </div>}
                </>
              )}
              {messages.map((chatMessage, index) => (
                <ChatBubble
                  key={chatMessage.id}
                  {...chatMessage}
                  status={
                    lastTurnSource === "chat" && !state.pending && !requestError && index === lastAgentMessage
                      ? state.response?.status
                      : undefined
                  }
                  issues={
                    lastTurnSource === "chat" && !state.pending && !requestError && index === lastAgentMessage
                      ? state.response?.validation_issues.map((issue) => issue.message)
                      : undefined
                  }
                  language={language}
                />
              ))}
              {state.pending && (
                <div role="status" aria-live="polite">
                  <ChatBubble role="agent" content={labels.chatPending} language={language} />
                </div>
              )}
            </div>
            {requestError && (
              <p
                className="mt-4 rounded-xl bg-red-50 p-3 text-sm text-red-800"
                role="alert"
              >
                {requestError}
              </p>
            )}
          </div>

          <form
            className="border-t border-blue-100 bg-blue-50/70 p-3 sm:p-4"
            onSubmit={submitChat}
          >
            <label className="sr-only" htmlFor="chat-widget-input">
              {labels.chatRequest}
            </label>
            <div className="flex items-end gap-2">
              <div className="min-w-0 flex-1">
                <input
                  ref={inputRef}
                  id="chat-widget-input"
                  value={message}
                  onChange={(event) => setMessage(event.target.value)}
                  disabled={state.pending || submitting}
                  aria-invalid={Boolean(errors.chat)}
                  aria-describedby={errors.chat ? "chat-widget-error" : undefined}
                  className="min-h-12 w-full rounded-xl border border-slate-300 bg-white px-4 text-base text-slate-900 placeholder:text-slate-500"
                  placeholder={labels.chatPlaceholder}
                />
                <span id="chat-widget-error">
                  <FieldError
                    message={errors.chat ? labels[errors.chat] : undefined}
                  />
                </span>
              </div>
              <button
                type="submit"
                disabled={state.pending || submitting || !message.trim()}
                className="inline-flex min-h-12 min-w-12 items-center justify-center rounded-xl bg-primary px-4 font-bold text-white transition hover:bg-blue-500 disabled:cursor-not-allowed disabled:opacity-50"
                aria-label={labels.send}
                title={labels.send}
              >
                {submitting || state.pending ? (
                  <LoaderCircle className="animate-spin" aria-hidden="true" />
                ) : (
                  <Send size={19} aria-hidden="true" />
                )}
                <span className="sr-only">{labels.send}</span>
              </button>
            </div>
          </form>
        </section>
      )}

      <button
        ref={launcherRef}
        type="button"
        onClick={() => onOpenChange(!open)}
        className={`fixed bottom-4 right-4 z-40 min-h-14 min-w-14 items-center justify-center rounded-full bg-primary text-white shadow-xl shadow-blue-900/20 transition hover:bg-blue-500 focus-visible:ring-4 focus-visible:ring-blue-400 ${open ? "hidden" : "inline-flex md:hidden"}`}
        aria-expanded={open}
        aria-controls="chat-panel"
        aria-label={open ? labels.closeChat : labels.openChat}
        title={open ? labels.closeChat : labels.openChat}
      >
        {open ? <X aria-hidden="true" /> : <MessageCircle aria-hidden="true" />}
        <span className="sr-only">{open ? labels.closeChat : labels.openChat}</span>
      </button>
    </>
  );
}

function SavedToursView({
  tours,
  selectedTour,
  copyAction,
  loading,
  hasMore,
  error,
  loadingId,
  deletingId,
  onBack,
  onSelect,
  onDelete,
  onLoadMore,
  onClaim,
  claiming,
  claimStatus,
  language,
}: {
  tours: SavedTourSummary[];
  selectedTour: SavedTour | null;
  copyAction?: ReactNode;
  loading: boolean;
  hasMore: boolean;
  error: LocalizedMessage;
  loadingId: string | null;
  deletingId: string | null;
  onBack: () => void;
  onSelect: (id: string) => void;
  onDelete: (tour: SavedTourSummary) => void;
  onLoadMore: () => void;
  onClaim: () => void;
  claiming: boolean;
  claimStatus: LocalizedMessage;
  language: Language;
}) {
  const labels = text(language);
  const savedAt = (value: string) =>
    new Intl.DateTimeFormat(dateLocale(language), {
      dateStyle: "medium",
      timeStyle: "short",
    }).format(new Date(value));
  return (
    <section aria-labelledby="saved-tours-title" className="saved-journal rise mt-4">
      <button
        type="button"
        onClick={onBack}
        className="inline-flex min-h-11 items-center gap-2 rounded-xl px-3 font-semibold text-slate-700 hover:bg-blue-100"
      >
        <ArrowLeft size={18} aria-hidden="true" />
        {labels.back}
      </button>
      <div className="mt-4 grid gap-6 lg:grid-cols-[minmax(17rem,.7fr)_minmax(0,1.3fr)]">
        <aside className="saved-index self-start rounded-3xl border border-blue-100 bg-white p-5 sm:p-6">
          <p className="journal-eyebrow mb-3"><Compass size={16} aria-hidden="true" />{labels.travelJournal}</p>
          <h1 id="saved-tours-title" className="font-heading text-2xl font-bold tracking-tight sm:text-3xl">
            {labels.savedTours}
          </h1>
          <p className="mt-2 text-sm leading-6 text-slate-600">{labels.savedToursDescription}</p>
          <button
            type="button"
            onClick={onClaim}
            disabled={claiming}
            className="mt-4 inline-flex min-h-11 items-center rounded-xl border border-blue-200 px-4 text-sm font-semibold text-primary hover:bg-blue-50 disabled:opacity-50"
          >
            {claiming ? labels.claimingOldTours : labels.claimOldTours}
          </button>
          {claimStatus && <p className="mt-2 text-sm text-slate-700" role="status">{labels[claimStatus]}</p>}
          {loading && (
            <p className="mt-5 inline-flex items-center gap-2 text-sm text-slate-600" role="status">
              <LoaderCircle className="size-4 animate-spin" aria-hidden="true" />
              {labels.savedToursLoading}
            </p>
          )}
          {error && (
            <p className="mt-5 rounded-xl bg-red-50 p-3 text-sm text-red-800" role="alert">
              {labels[error]}
            </p>
          )}
          {!loading && !error && tours.length === 0 && (
            <p className="mt-5 rounded-xl bg-blue-50 p-4 text-sm leading-6 text-slate-700">
              {labels.savedToursEmpty}
            </p>
          )}
          <ul className="mt-5 space-y-3" aria-label={labels.savedTours}>
            {tours.map((tour) => {
              const selected = selectedTour?.id === tour.id;
              return (
                <li className="flex gap-2" key={tour.id}>
                  <button
                    type="button"
                    onClick={() => onSelect(tour.id)}
                    aria-current={selected ? "page" : undefined}
                    aria-busy={loadingId === tour.id}
                    className={`saved-entry min-h-11 min-w-0 flex-1 rounded-xl border p-4 text-left transition ${selected ? "border-primary bg-blue-50 ring-1 ring-blue-200" : "border-blue-100 bg-white hover:border-blue-300 hover:bg-blue-50/50"}`}
                  >
                    <span className="flex items-center gap-2 font-semibold text-slate-900">
                      {tour.title}
                      {loadingId === tour.id && (
                        <LoaderCircle className="size-4 animate-spin" aria-hidden="true" />
                      )}
                    </span>
                    <span className="mt-1 block text-sm text-slate-600">
                      <time dateTime={tour.start_date}>
                        {formatDateOnly(tour.start_date, language)}
                      </time>
                      {" · "}
                      {tour.day_count} {tour.day_count === 1 ? labels.dayUnitSingular : labels.dayUnitPlural} · v{tour.revision}
                    </span>
                    <span className="mt-1 block text-xs text-slate-500">
                      {labels.savedOn} {savedAt(tour.saved_at)}
                    </span>
                  </button>
                  <button
                    type="button"
                    onClick={() => onDelete(tour)}
                    disabled={deletingId === tour.id}
                    className="inline-flex min-h-11 min-w-11 shrink-0 items-center justify-center rounded-xl text-slate-600 hover:bg-red-50 hover:text-red-800 disabled:cursor-not-allowed disabled:opacity-50"
                    aria-label={`${labels.deleteSavedTour}: ${tour.title}`}
                    title={labels.deleteSavedTour}
                  >
                    {deletingId === tour.id ? (
                      <LoaderCircle className="size-4 animate-spin" aria-hidden="true" />
                    ) : (
                      <Trash2 className="size-4" aria-hidden="true" />
                    )}
                  </button>
                </li>
              );
            })}
          </ul>
          {hasMore && (
            <button
              type="button"
              onClick={onLoadMore}
              disabled={loading}
              className="mt-4 inline-flex min-h-11 w-full items-center justify-center gap-2 rounded-xl border border-blue-200 px-4 font-semibold text-primary transition hover:bg-blue-50 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {loading && <LoaderCircle className="size-4 animate-spin" aria-hidden="true" />}
              {loading ? labels.savedToursLoadingMore : labels.savedToursLoadMore}
            </button>
          )}
        </aside>
        <div className="min-w-0">
          {selectedTour ? (
            <>
              <p className="rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm leading-6 text-amber-950" role="note">
                {labels.savedTourStale}
              </p>
              <PlanView
                plan={selectedTour.plan}
                visuals={selectedTour.visuals_by_entry || {}}
                loading={false}
                language={language}
                statusLabel={labels.savedTourSnapshot}
                titleId="saved-tour-title"
                headerAction={copyAction}
              />
            </>
          ) : (
            <div className="grid min-h-60 place-content-center rounded-3xl border border-dashed border-blue-200 bg-white p-8 text-center text-slate-600 shadow-sm">
              <Save className="mx-auto mb-3 text-primary" aria-hidden="true" />
              <p>{labels.savedToursSelect}</p>
            </div>
          )}
        </div>
      </div>
    </section>
  );
}

type AdminUsageSettings = { enabled: boolean; max_sessions_per_network: number; max_turns_per_network: number; max_turns_per_session: number; daily_token_limit: number; monthly_token_limit: number; daily_tavily_limit: number; monthly_tavily_limit: number; daily_brave_limit: number; monthly_brave_limit: number };
type AdminUsageResponse = { controls: AdminUsageSettings; reservations: Record<string, number> };
function AdminUsageView({ csrfToken, language, onBack }: { csrfToken: string; language: Language; onBack: () => void }) {
  const labels = text(language);
  const [settings, setSettings] = useState<AdminUsageSettings | null>(null);
  const [reservations, setReservations] = useState<Record<string, number>>({});
  const [error, setError] = useState(false);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  useEffect(() => { let active = true; void api<AdminUsageResponse>("/api/admin/usage").then((r) => { if (active) { setSettings(r.controls); setReservations(r.reservations); } }).catch(() => { if (active) setError(true); }); return () => { active = false; }; }, []);
  const fields: Array<[keyof AdminUsageSettings, string]> = [["max_sessions_per_network", labels.adminGuestSessions], ["max_turns_per_network", labels.adminGuestNetworkTurns], ["max_turns_per_session", labels.adminGuestSessionTurns], ["daily_token_limit", labels.adminDailyTokens], ["monthly_token_limit", labels.adminMonthlyTokens], ["daily_tavily_limit", labels.adminDailyTavily], ["monthly_tavily_limit", labels.adminMonthlyTavily], ["daily_brave_limit", labels.adminDailyBrave], ["monthly_brave_limit", labels.adminMonthlyBrave]];
  const submit = async (event: FormEvent) => { event.preventDefault(); if (!settings) return; setSaving(true); setError(false); setSaved(false); try { await api("/api/admin/usage", { method: "PUT", headers: { "X-CSRF-Token": csrfToken }, body: JSON.stringify(settings) }); setSaved(true); } catch { setError(true); } finally { setSaving(false); } };
  const number = new Intl.NumberFormat(dateLocale(language));
  return <section className="rise mx-auto mt-8 max-w-4xl rounded-3xl border border-blue-100 bg-white p-5 shadow-lg sm:p-8" aria-labelledby="admin-usage-title">
    <button type="button" onClick={onBack} className="inline-flex min-h-11 items-center gap-2 rounded-xl px-3 font-semibold text-slate-700 hover:bg-blue-100"><ArrowLeft size={18} aria-hidden="true" />{labels.back}</button>
    <h1 id="admin-usage-title" className="mt-5 font-heading text-2xl font-bold">{labels.adminUsageLimits}</h1><p className="mt-2 text-sm leading-6 text-slate-600">{labels.adminUsageLimitsHelp}</p>
    {error && <p role="alert" className="mt-4 rounded-xl bg-red-50 p-4 text-red-800">{labels.adminUsageLimitError}</p>}{saved && <p role="status" className="mt-4 rounded-xl bg-green-50 p-4 text-green-800">{labels.adminUsageLimitSaved}</p>}
    <h2 className="mt-6 text-lg font-bold">{labels.adminReservations}</h2><p className="mt-1 text-sm text-slate-600">{labels.adminUsageShared}</p>
    {(["guest", "authenticated"] as const).map((scope) => <div key={scope} className="mt-3"><h3 className="font-semibold text-slate-800">{scope === "guest" ? labels.adminGuestUsage : labels.adminAccountUsage}</h3><dl className="mt-2 grid gap-3 sm:grid-cols-2">{(["model_day", "model_month", "tavily_day", "tavily_month", "brave_day", "brave_month"] as const).map((p) => <div key={p} className="rounded-xl border border-blue-100 bg-blue-50/40 p-4"><dt className="text-sm font-semibold text-slate-700">{p === "model_day" ? labels.adminModelDay : p === "model_month" ? labels.adminModelMonth : p === "tavily_day" ? labels.adminTavilyDay : p === "tavily_month" ? labels.adminTavilyMonth : p === "brave_day" ? labels.adminBraveDay : labels.adminBraveMonth}</dt><dd className="mt-1 text-sm text-slate-600">{number.format(reservations[scope + "_" + p + "_used"] || 0)} {labels.adminUsageUsed} · {number.format(reservations[p + "_remaining"] || 0)} {labels.adminUsageRemaining} · {labels.adminDenied}: {number.format(reservations[p.replace("_day", "_day_denied").replace("_month", "_month_denied")] || 0)}</dd></div>)}</dl></div>)}
    <form onSubmit={(event) => void submit(event)} className="mt-6 grid gap-4 sm:grid-cols-2"><label className="flex min-h-12 items-center gap-3 rounded-xl border border-blue-100 p-3 font-semibold"><input type="checkbox" checked={settings?.enabled ?? false} disabled={!settings} onChange={(e) => settings && setSettings({ ...settings, enabled: e.target.checked })} />{labels.adminGuestEnabled}</label>
    {fields.map(([key, title]) => <label key={key} className="grid gap-2 text-sm font-semibold text-slate-700">{title}<input type="number" min={1} max={key.includes("token") ? 100000000000 : 10000000} value={String(settings?.[key] ?? "")} disabled={!settings} onChange={(e) => settings && setSettings({ ...settings, [key]: Number(e.target.value) })} className="min-h-11 rounded-xl border border-blue-200 px-3" /></label>)}
    <button type="submit" disabled={!settings || saving} className="min-h-12 rounded-xl bg-primary px-5 font-bold text-white hover:bg-blue-500 disabled:opacity-50">{saving ? labels.adminModelSaving : labels.adminUsageLimitSave}</button></form></section>;
}

function AdminModelSettingsView({
  csrfToken,
  language,
  onBack,
}: {
  csrfToken: string;
  language: Language;
  onBack: () => void;
}) {
  const labels = text(language);
  const [settings, setSettings] = useState<RuntimeAgentSettings | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [loadError, setLoadError] = useState<"generic" | "migration" | "">("");
  const [loadAttempt, setLoadAttempt] = useState(0);
  const [saveStatus, setSaveStatus] = useState<"saved" | "error" | "">("");

  useEffect(() => {
    let active = true;
    void api<RuntimeAgentSettingsResponse>("/api/admin/model-settings")
      .then((response) => {
        if (active) setSettings(response.settings);
      })
      .catch((error: unknown) => {
        if (active) {
          setLoadError(
            error instanceof ApiError && error.message.includes("migrate_runtime_model_settings.py")
              ? "migration"
              : "generic",
          );
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [loadAttempt]);

  const update = (
    role: keyof RuntimeAgentSettings,
    field: keyof AgentModelSettings,
    value: string | number,
  ) => {
    setSettings((current) => current ? {
      ...current,
      [role]: { ...current[role], [field]: value },
    } : current);
    setSaveStatus("");
  };

  const save = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!settings || saving) return;
    setSaving(true);
    setSaveStatus("");
    try {
      const response = await api<RuntimeAgentSettingsResponse>("/api/admin/model-settings", {
        method: "PUT",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": csrfToken },
        body: JSON.stringify(settings),
      });
      setSettings(response.settings);
      setSaveStatus("saved");
    } catch {
      setSaveStatus("error");
    } finally {
      setSaving(false);
    }
  };

  const roleLabels: Record<keyof RuntimeAgentSettings, string> = {
    coordinator: labels.adminModelCoordinator,
    planner: labels.adminModelPlanner,
    chat: labels.adminModelChat,
  };
  const inputClass = "mt-1 block min-h-11 w-full min-w-0 rounded-xl border border-slate-300 bg-white px-3 text-slate-900 focus-visible:outline focus-visible:outline-4 focus-visible:outline-blue-300";
  const roles: (keyof RuntimeAgentSettings)[] = ["coordinator", "planner", "chat"];

  return (
    <section className="rise" aria-labelledby="admin-model-settings-title">
      <button type="button" onClick={onBack} className="inline-flex min-h-11 items-center gap-2 rounded-xl px-3 font-semibold text-slate-700 hover:bg-blue-100 focus-visible:outline focus-visible:outline-4 focus-visible:outline-blue-300">
        <ArrowLeft size={18} aria-hidden="true" />{labels.back}
      </button>
      <div className="mt-5 rounded-3xl border border-blue-100 bg-white p-5 shadow-lg shadow-blue-900/5 sm:p-8">
      <h1 id="admin-model-settings-title" className="font-heading text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">{labels.adminModelSettings}</h1>
      <p className="mt-2 text-sm leading-6 text-slate-600">{labels.adminModelSettingsHelp}</p>
      <p className="mt-3 rounded-xl bg-amber-50 p-3 text-sm leading-6 text-amber-900" role="note">{labels.adminModelSecrets}</p>
      {loading && <p className="mt-4 text-sm text-slate-600" role="status">{labels.adminModelLoading}</p>}
      {loadError && <div className="mt-4 rounded-xl bg-red-50 p-3 text-sm text-red-800" role="alert">
        <p>{loadError === "migration" ? labels.adminModelMigrationRequired : labels.adminModelLoadError}</p>
        <button type="button" onClick={() => {
          setLoadError("");
          setLoading(true);
          setLoadAttempt((attempt) => attempt + 1);
        }} disabled={loading} className="mt-3 inline-flex min-h-11 items-center rounded-lg border border-red-200 bg-white px-4 font-semibold hover:bg-red-100 focus-visible:outline focus-visible:outline-4 focus-visible:outline-red-300 disabled:cursor-not-allowed disabled:opacity-50">
          {labels.adminModelRetry}
        </button>
      </div>}
      {saveStatus === "saved" && <p className="mt-4 rounded-xl bg-green-50 p-3 text-sm text-green-800" role="status">{labels.adminModelSaved}</p>}
      {saveStatus === "error" && <p className="mt-4 rounded-xl bg-red-50 p-3 text-sm text-red-800" role="alert">{labels.adminModelSaveError}</p>}
      {settings && !loadError && <form className="mt-5 grid gap-5" onSubmit={(event) => void save(event)} aria-busy={saving}>
        {roles.map((role) => {
          const item = settings[role];
          const prefix = `admin-model-${role}`;
          return <fieldset key={role} className="grid min-w-0 gap-4 rounded-2xl border border-blue-100 bg-blue-50/40 p-4 sm:p-5">
            <legend className="px-1 font-semibold text-slate-900">{roleLabels[role]}</legend>
            <div className="grid min-w-0 gap-4 sm:grid-cols-2">
              <label htmlFor={`${prefix}-provider`} className="text-sm font-semibold text-slate-700">{labels.adminProvider}
                <select id={`${prefix}-provider`} value={item.provider} onChange={(event) => update(role, "provider", event.target.value as AgentModelSettings["provider"])} className={inputClass} disabled={saving}>
                  <option value="openai">OpenAI</option>
                  <option value="ollama">Ollama</option>
                </select>
              </label>
              <label htmlFor={`${prefix}-model`} className="text-sm font-semibold text-slate-700">{labels.adminModel}
                <input id={`${prefix}-model`} value={item.model} required maxLength={128} pattern="[A-Za-z0-9][A-Za-z0-9._:/-]*" onChange={(event) => update(role, "model", event.target.value)} className={inputClass} disabled={saving} />
              </label>
              <label htmlFor={`${prefix}-temperature`} className="text-sm font-semibold text-slate-700">{labels.adminTemperature}
                <input id={`${prefix}-temperature`} type="number" value={item.temperature} min={0} max={2} step="any" onChange={(event) => update(role, "temperature", Number(event.target.value))} className={inputClass} disabled={saving} />
              </label>
              <label htmlFor={`${prefix}-top-p`} className="text-sm font-semibold text-slate-700">{labels.adminTopP}
                <input id={`${prefix}-top-p`} type="number" value={item.top_p} min={0.001} max={1} step="any" onChange={(event) => update(role, "top_p", Number(event.target.value))} className={inputClass} disabled={saving} />
              </label>
              <label htmlFor={`${prefix}-max-output-tokens`} className="text-sm font-semibold text-slate-700">{labels.adminMaxOutputTokens}
                <input id={`${prefix}-max-output-tokens`} type="number" value={item.max_output_tokens} min={256} max={16384} step={256} onChange={(event) => update(role, "max_output_tokens", Number(event.target.value))} className={inputClass} disabled={saving} />
              </label>
            </div>
            <label htmlFor={`${prefix}-system-prompt`} className="text-sm font-semibold text-slate-700">{labels.adminSystemPrompt}
              <textarea id={`${prefix}-system-prompt`} value={item.system_prompt} maxLength={8000} rows={4} onChange={(event) => update(role, "system_prompt", event.target.value)} className={`${inputClass} resize-y py-3`} disabled={saving} />
              <span className="mt-1 block font-normal leading-5 text-slate-500">{labels.adminModelPromptHelp} · {item.system_prompt.length}/8,000</span>
            </label>
          </fieldset>;
        })}
        <p className="text-sm text-slate-600">{labels.adminModelIdHelp}</p>
        <button type="submit" disabled={saving || loading || !csrfToken} className="inline-flex min-h-11 w-full items-center justify-center rounded-xl bg-primary px-5 font-bold text-white hover:bg-blue-500 focus-visible:outline focus-visible:outline-4 focus-visible:outline-blue-300 disabled:cursor-not-allowed disabled:opacity-50 sm:w-auto sm:justify-self-start">{saving ? labels.adminModelSaving : labels.adminModelSave}</button>
      </form>}
      </div>
    </section>
  );
}

function AdminUsersView({
  users,
  loading,
  hasMore,
  error,
  usageAvailable,
  status,
  updatingId,
  selectedUserId,
  usage,
  usageLoading,
  usageError,
  usageStart,
  usageEnd,
  language,
  onBack,
  onLoadMore,
  onChangeAccess,
  onDeleteUser,
  currentUserId,
  onSelectUser,
  onUsageStartChange,
  onUsageEndChange,
}: {
  users: AdminUser[];
  loading: boolean;
  hasMore: boolean;
  error: LocalizedMessage;
  usageAvailable: boolean;
  status: LocalizedMessage;
  updatingId: string | null;
  selectedUserId: string | null;
  usage: AdminUsage | null;
  usageLoading: boolean;
  usageError: LocalizedMessage;
  usageStart: string;
  usageEnd: string;
  language: Language;
  onBack: () => void;
  onLoadMore: () => void;
  onChangeAccess: (user: AdminUser) => void;
  onDeleteUser: (user: AdminUser) => void;
  currentUserId?: string;
  onSelectUser: (id: string) => void;
  onUsageStartChange: (date: string) => void;
  onUsageEndChange: (date: string) => void;
}) {
  const labels = text(language);
  const numbers = new Intl.NumberFormat(dateLocale(language));
  const dollars = new Intl.NumberFormat(dateLocale(language), {
    style: "currency",
    currency: "USD",
    minimumFractionDigits: 4,
    maximumFractionDigits: 6,
  });
  const cost = (value: number | string | null) => {
    if (value === null) return labels.adminCostUnknown;
    const parsed = Number(value);
    return Number.isFinite(parsed) && parsed >= 0
      ? dollars.format(parsed)
      : labels.adminCostUnknown;
  };
  return (
    <section className="rise" aria-labelledby="admin-title">
      <button type="button" onClick={onBack} className="inline-flex min-h-11 items-center gap-2 rounded-xl px-3 font-semibold text-slate-700 hover:bg-blue-100 focus-visible:outline focus-visible:outline-4 focus-visible:outline-blue-300">
        <ArrowLeft size={18} aria-hidden="true" />{labels.back}
      </button>
      <div className="mt-5 rounded-3xl border border-blue-100 bg-white p-5 shadow-lg shadow-blue-900/5 sm:p-8">
        <h1 id="admin-title" className="font-heading text-2xl font-bold tracking-tight sm:text-3xl">{labels.adminUsers}</h1>
        <p className="mt-2 text-sm leading-6 text-slate-600">{labels.adminUsageNote}</p>
        {error && <p className="mt-4 rounded-xl bg-red-50 p-4 text-red-800" role="alert">{labels[error]}</p>}
        {!usageAvailable && <p className="mt-4 rounded-xl bg-amber-50 p-4 text-amber-900" role="status">{labels.adminUsageUnavailable}</p>}
        {status && <p className={`mt-4 rounded-xl p-4 ${status === "adminDeleteError" ? "bg-red-50 text-red-800" : "bg-green-50 text-green-800"}`} role={status === "adminDeleteError" ? "alert" : "status"}>{labels[status]}</p>}
        {loading && users.length === 0 && <p className="mt-5 text-slate-600" role="status">{labels.adminLoading}</p>}
        {!loading && users.length === 0 && !error && <p className="mt-5 text-slate-600">{labels.adminEmpty}</p>}
        <ul className="mt-5 grid gap-4" aria-busy={loading}>
          {users.map((user) => (
            <li key={user.id} className="min-w-0 rounded-2xl border border-blue-100 bg-blue-50/40 p-4 sm:p-5">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0">
                  <h2 className="break-all font-semibold text-slate-900">{user.email || user.id}</h2>
                  {user.email && <p className="mt-1 break-all text-xs text-slate-500">{user.id}</p>}
                  <p className="mt-1 text-sm text-slate-600">{labels.adminCreated}: {new Date(user.created_at).toLocaleDateString(dateLocale(language))}</p>
                </div>
                <span className={`rounded-full px-3 py-1 text-sm font-semibold ${user.access_status === "active" ? "bg-green-100 text-green-800" : user.access_status === "pending" || user.access_status === "deleting" ? "bg-amber-100 text-amber-900" : "bg-red-100 text-red-800"}`}>
                  {user.access_status === "active" ? labels.adminActive : user.access_status === "pending" ? labels.adminPending : user.access_status === "deleting" ? labels.adminDeletingStatus : labels.adminBlocked}
                </span>
              </div>
              <dl className="mt-4 grid gap-3 text-sm sm:grid-cols-3">
                <div><dt className="text-slate-600">{labels.adminInputTokens}</dt><dd className="mt-1 font-semibold">{user.input_tokens === null ? "—" : numbers.format(user.input_tokens)}</dd></div>
                <div><dt className="text-slate-600">{labels.adminOutputTokens}</dt><dd className="mt-1 font-semibold">{user.output_tokens === null ? "—" : numbers.format(user.output_tokens)}</dd></div>
                <div><dt className="text-slate-600">{labels.adminEstimatedCost}</dt><dd className="mt-1 font-semibold">{cost(user.estimated_cost_usd)}</dd></div>
              </dl>
              <div className="mt-4 flex flex-wrap items-center gap-3">
                {user.is_admin && <span className="text-sm font-semibold text-blue-700">{labels.adminRole}</span>}
                <button
                  type="button"
                  onClick={() => onChangeAccess(user)}
                  disabled={updatingId !== null || user.is_admin || user.access_status === "deleting"}
                  className={`inline-flex min-h-11 items-center rounded-xl px-4 text-sm font-bold focus-visible:outline focus-visible:outline-4 focus-visible:outline-blue-300 disabled:cursor-not-allowed disabled:opacity-50 ${user.access_status === "active" ? "border border-red-200 bg-white text-red-800 hover:bg-red-50" : "bg-primary text-white hover:bg-blue-500"}`}
                >
                  {updatingId === user.id ? labels.adminUpdating : user.access_status === "active" ? labels.adminBlock : labels.adminGrant}
                </button>
                <button
                  type="button"
                  onClick={() => onDeleteUser(user)}
                  disabled={updatingId !== null || user.id === currentUserId}
                  className="inline-flex min-h-11 items-center rounded-xl border border-red-200 bg-white px-4 text-sm font-bold text-red-800 hover:bg-red-50 focus-visible:outline focus-visible:outline-4 focus-visible:outline-red-300 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  {updatingId === user.id ? labels.adminDeleting : user.access_status === "deleting" ? labels.adminRetryDelete : labels.adminDelete}
                </button>
                {user.id === currentUserId && <span className="text-sm text-slate-600">{labels.adminDeleteSelf}</span>}
                <button type="button" onClick={() => onSelectUser(user.id)} aria-expanded={selectedUserId === user.id} className="inline-flex min-h-11 items-center rounded-xl px-4 text-sm font-semibold text-blue-800 hover:bg-blue-100 focus-visible:outline focus-visible:outline-4 focus-visible:outline-blue-300">
                  {labels.adminUsageDetail}
                </button>
              </div>
              {selectedUserId === user.id && <section className="mt-5 rounded-2xl border border-blue-100 bg-white p-4" aria-label={labels.adminUsageDetail}>
                <div className="grid gap-3 sm:grid-cols-2">
                  <label className="text-sm font-semibold text-slate-700">{labels.adminFromDate}
                    <input type="date" value={usageStart} max={usageEnd} onChange={(event) => onUsageStartChange(event.target.value)} className="mt-1 block min-h-11 w-full rounded-xl border border-slate-300 bg-white px-3" />
                  </label>
                  <label className="text-sm font-semibold text-slate-700">{labels.adminToDate}
                    <input type="date" value={usageEnd} min={usageStart} max={today} onChange={(event) => onUsageEndChange(event.target.value)} className="mt-1 block min-h-11 w-full rounded-xl border border-slate-300 bg-white px-3" />
                  </label>
                </div>
                {usageError && <p className="mt-3 text-sm text-red-800" role="alert">{labels[usageError]}</p>}
                {usageLoading && <p className="mt-3 text-sm text-slate-600" role="status">{labels.adminLoadingUsage}</p>}
                {usage && !usageLoading && <>
                  <dl className="mt-4 grid gap-3 border-b border-slate-200 pb-4 text-sm sm:grid-cols-4">
                    <div><dt className="text-slate-600">{labels.adminInputTokens}</dt><dd className="font-semibold">{numbers.format(usage.input_tokens)}</dd></div>
                    <div><dt className="text-slate-600">{labels.adminOutputTokens}</dt><dd className="font-semibold">{numbers.format(usage.output_tokens)}</dd></div>
                    <div><dt className="text-slate-600">{labels.adminEstimatedCost}</dt><dd className="font-semibold">{cost(usage.estimated_cost_usd)}</dd></div>
                    <div><dt className="text-slate-600">{labels.adminUnpricedCalls}</dt><dd className="font-semibold">{numbers.format(usage.unpriced_calls)}</dd></div>
                  </dl>
                  {usage.by_model.length === 0 ? <p className="mt-4 text-sm text-slate-600">{labels.adminNoUsage}</p> : <ul className="mt-4 grid gap-3">
                    {usage.by_model.map((model) => <li key={`${model.provider}:${model.model}:${model.role}`} className="min-w-0 rounded-xl bg-slate-50 p-3 text-sm">
                      <p className="break-all font-semibold">{model.provider} · {model.model} · {model.role}</p>
                      <p className="mt-1 text-slate-700">{labels.adminInputTokens}: {numbers.format(model.input_tokens)} · {labels.adminOutputTokens}: {numbers.format(model.output_tokens)}</p>
                      <p className="mt-1 text-slate-700">{labels.adminEstimatedCost}: {cost(model.estimated_cost_usd)} · {labels.adminUnpricedCalls}: {numbers.format(model.unpriced_calls)}</p>
                    </li>)}
                  </ul>}
                </>}
              </section>}
            </li>
          ))}
        </ul>
        {hasMore && <button type="button" onClick={onLoadMore} disabled={loading} className="mt-6 inline-flex min-h-11 items-center rounded-xl border border-blue-200 px-4 font-semibold text-blue-800 hover:bg-blue-50 disabled:opacity-50">{loading ? labels.adminLoading : labels.adminLoadMore}</button>}
      </div>
    </section>
  );
}

function App() {
  const [theme, setTheme] = useState<Theme>(initialTheme);
  const [landingLanguage, setLandingLanguage] = useState<Language>(() =>
    new URLSearchParams(window.location.search).get("lang") === "en" ? "en" : "vi",
  );
  const [state, setState] = useState<ApiState>({
    language: "vi",
    plan: null,
    pending: false,
    response: null,
    conversation: [],
  });
  const [destination, setDestination] = useState("");
  const [mobileTripEditOpen, setMobileTripEditOpen] = useState(false);
  const [routeDraft, setRouteDraft] = useState<RouteStop[] | null>(null);
  const [startDate, setStartDate] = useState(today);
  const [days, setDays] = useState(2);
  const hydratedPlanRevision = useRef<string | null>(null);
  const saveButtonRef = useRef<HTMLButtonElement>(null);
  const tripSubmitButtonRef = useRef<HTMLButtonElement>(null);
  const desktopChatTriggerRef = useRef<HTMLButtonElement>(null);
  const [message, setMessage] = useState("");
  const [errors, setErrors] = useState<FormErrors>({});
  const [requestError, setRequestError] = useState<LocalizedMessage>("");
  const [submitting, setSubmitting] = useState(false);
  const [lastTurnSource, setLastTurnSource] = useState<"itinerary" | "chat" | null>(null);
  const [visuals, setVisuals] = useState<Record<string, Visual>>({});
  const [visualsLoading, setVisualsLoading] = useState(false);
  const [view, setView] = useState<View>(initialView);
  const [auth, setAuth] = useState<AuthState | null>(null);
  const [guestPreview, setGuestPreview] = useState(false);
  const [startingGuest, setStartingGuest] = useState(false);
  const [rememberLogin, setRememberLogin] = useState(false);
  const [authError, setAuthError] = useState<LocalizedMessage>("");
  const [authNotice, setAuthNotice] = useState<LocalizedMessage>("");
  const [signingOut, setSigningOut] = useState(false);
  const [linkingGoogle, setLinkingGoogle] = useState(false);
  const [linkingPassword, setLinkingPassword] = useState(false);
  const [linkingEmailCode, setLinkingEmailCode] = useState(false);
  const [resettingPassword, setResettingPassword] = useState(false);
  const [accountOpen, setAccountOpen] = useState(false);
  const [chatOpen, setChatOpen] = useState(false);
  const [graphSvg, setGraphSvg] = useState("");
  const [graphImageLoading, setGraphImageLoading] = useState(true);
  const [graphImageUnavailable, setGraphImageUnavailable] = useState(false);
  const [graphFallbackLoading, setGraphFallbackLoading] = useState(false);
  const [graphError, setGraphError] = useState<LocalizedMessage>("");
  const [savedTours, setSavedTours] = useState<SavedTourSummary[]>([]);
  const [adminUsers, setAdminUsers] = useState<AdminUser[]>([]);
  const [adminUsersLoading, setAdminUsersLoading] = useState(false);
  const [adminUsersHasMore, setAdminUsersHasMore] = useState(false);
  const [adminUsersCursor, setAdminUsersCursor] = useState<string | null>(null);
  const [adminUsersError, setAdminUsersError] = useState<LocalizedMessage>("");
  const [adminUsageAvailable, setAdminUsageAvailable] = useState(true);
  const [adminUsersStatus, setAdminUsersStatus] = useState<LocalizedMessage>("");
  const [adminUserUpdatingId, setAdminUserUpdatingId] = useState<string | null>(null);
  const adminUsersRequest = useRef(0);
  const adminUserDeleteRequest = useRef(0);
  const [selectedAdminUserId, setSelectedAdminUserId] = useState<string | null>(null);
  const [adminUsage, setAdminUsage] = useState<AdminUsage | null>(null);
  const [adminUsageLoading, setAdminUsageLoading] = useState(false);
  const [adminUsageError, setAdminUsageError] = useState<LocalizedMessage>("");
  const [adminUsageStart, setAdminUsageStart] = useState(currentMonthStart);
  const [adminUsageEnd, setAdminUsageEnd] = useState(today);
  const adminUsageRequest = useRef(0);
  const [savedToursLoading, setSavedToursLoading] = useState(false);
  const [savedToursHasMore, setSavedToursHasMore] = useState(false);
  const [savedToursCursor, setSavedToursCursor] = useState<string | null>(null);
  const savedToursRequest = useRef(0);
  const [savedToursError, setSavedToursError] = useState<LocalizedMessage>("");
  const [selectedSavedTour, setSelectedSavedTour] = useState<SavedTour | null>(null);
  const [savedTourLoadingId, setSavedTourLoadingId] = useState<string | null>(null);
  const [savedTourDeletingId, setSavedTourDeletingId] = useState<string | null>(null);
  const [saveStatus, setSaveStatus] = useState<LocalizedMessage>("");
  const [savingTour, setSavingTour] = useState(false);
  const [claimingTours, setClaimingTours] = useState(false);
  const [claimStatus, setClaimStatus] = useState<LocalizedMessage>("");
  const accountMenuRef = useRef<HTMLDivElement>(null);
  const accountTriggerRef = useRef<HTMLButtonElement>(null);
  const profileHeadingRef = useRef<HTMLHeadingElement>(null);
  const authRecheckInFlight = useRef(false);
  const currentSessionLanguage = useRef<Language>("vi");
  const activeLanguage = auth?.authenticated && auth.access_status === "active"
    ? state.language : guestPreview ? state.language : landingLanguage;
  const labels = text(activeLanguage);
  const themeToggleLabel = theme === "dark" ? labels.useLightTheme : labels.useDarkTheme;
  useLayoutEffect(() => {
    document.documentElement.dataset.theme = theme;
    try {
      window.localStorage.setItem("gtp-theme", theme);
    } catch {
      // Keep the selected theme for this page even when persistence is unavailable.
    }
  }, [theme]);
  const progressStages: Record<string, string> = {
    queued: labels.progressQueued,
    coordinator_route: labels.progressCoordinator,
    planner_prepare: labels.progressPrepare,
    tavily_tool: labels.progressSearch,
    planner_delegate: labels.progressPlanner,
    validate_candidate: labels.progressValidate,
    chat_respond: labels.progressRespond,
  };
  const showTurnStatus = Boolean(
    state.response &&
      !state.pending &&
      (lastTurnSource === "itinerary" || (lastTurnSource === "chat" && !chatOpen)),
  );
  const accountName = auth?.authenticated
    ? auth.email?.split("@")[0]?.trim() || labels.account
    : labels.account;
  useEffect(() => {
    document.documentElement.lang = dateLocale(activeLanguage);
    document.title = labels.pageTitle;
    document
      .querySelector('meta[name="description"]')
      ?.setAttribute("content", labels.metaDescription);
  }, [activeLanguage]);
  useEffect(() => {
    if (auth?.authenticated || typeof IntersectionObserver === "undefined") return;
    const cards = document.querySelectorAll<HTMLElement>("#how-to-use .guide-step");
    const observer = new IntersectionObserver((entries) => {
      for (const entry of entries) {
        if (!entry.isIntersecting) continue;
        entry.target.classList.add("guide-step-visible");
        observer.unobserve(entry.target);
      }
    }, { threshold: 0.15 });
    cards.forEach((card) => observer.observe(card));
    return () => observer.disconnect();
  }, [auth?.authenticated]);
  useEffect(() => {
    const parameters = new URLSearchParams(window.location.search);
    if (view === "admin" || view === "admin-model-settings" || view === "admin-usage") {
      parameters.delete("view");
      const query = parameters.toString();
      const nextUrl = `${view === "admin" ? "/admin" : view === "admin-usage" ? "/admin/usage" : "/admin/model-settings"}${query ? `?${query}` : ""}`;
      if (`${window.location.pathname}${window.location.search}` !== nextUrl) window.history.replaceState(null, "", nextUrl);
      return;
    }
    if (view === "itinerary" || view === "graph") parameters.delete("view");
    else parameters.set("view", view);
    const query = parameters.toString();
    const nextUrl = query ? `/?${query}` : "/";
    if (`${window.location.pathname}${window.location.search}` !== nextUrl) {
      window.history.replaceState(null, "", nextUrl);
    }
  }, [view]);
  useEffect(() => {
    currentSessionLanguage.current = state.language;
  }, [state.language]);
  useEffect(() => {
    const plan = state.plan;
    if (!plan) {
      hydratedPlanRevision.current = null;
      return;
    }
    const revision = `${plan.plan_id ?? plan.destination}:${plan.revision}`;
    if (hydratedPlanRevision.current === revision) return;
    hydratedPlanRevision.current = revision;
    setDestination(plan.destination);
    setRouteDraft(null);
    setStartDate(plan.start_date);
    setDays(plan.day_count);
    setErrors({});
  }, [state.plan]);
  useEffect(() => {
    if (
      view === "profile" &&
      auth?.authenticated &&
      auth.access_status !== "pending"
    ) {
      profileHeadingRef.current?.focus();
    }
  }, [view, auth?.authenticated, auth?.access_status]);
  // Read only. The server refuses a missing, expired, or account-owned cookie.
  const readGuestSession = async (): Promise<ApiState | null> => {
    try {
      const guest = await api<ApiState>("/api/session");
      return guest.csrf_token ? guest : null;
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) return null;
      throw error;
    }
  };
  const guestDraftKey = "gtp-guest-draft";
  const restoreGuestDraft = (guest: ApiState) => {
    if (!guest.thread_id || guest.plan || guest.pending) return;
    try {
      const draft = JSON.parse(window.sessionStorage.getItem(guestDraftKey) ?? "null");
      if (!draft || draft.thread !== guest.thread_id) return;
      if (typeof draft.destination === "string") setDestination(draft.destination.slice(0, 1000));
      if (typeof draft.startDate === "string" && /^\d{4}-\d{2}-\d{2}$/.test(draft.startDate)) setStartDate(draft.startDate);
      if (Number.isInteger(draft.days) && draft.days >= 1 && draft.days <= 3) setDays(draft.days);
      if (Array.isArray(draft.routeDraft) && draft.routeDraft.length <= 14 && draft.routeDraft.every(
        (stop: RouteStop) => stop && typeof stop.location === "string" && stop.location.length <= 1000 &&
          Number.isInteger(stop.days) && stop.days >= 1 && stop.days <= 14,
      )) setRouteDraft(draft.routeDraft);
    } catch {
      // The preview still works when the browser rejects tab-local storage.
    }
  };
  useEffect(() => {
    if (!guestPreview || auth?.authenticated || !state.thread_id) return;
    try {
      if (state.plan || state.pending) window.sessionStorage.removeItem(guestDraftKey);
      else window.sessionStorage.setItem(guestDraftKey, JSON.stringify({
        thread: state.thread_id, destination, startDate, days, routeDraft,
      }));
    } catch {
      // The preview still works without draft persistence.
    }
  }, [guestPreview, auth?.authenticated, state.thread_id, state.plan, state.pending, destination, startDate, days, routeDraft]);
  const load = async (csrfToken = auth?.csrf_token || "") => {
    try {
      setState(await api<ApiState>("/api/session"));
    } catch (error) {
      if (!(error instanceof ApiError) || error.status !== 401) throw error;
      clearPrivateWorkspace();
      if (guestPreview) {
        setGuestPreview(false);
        setRequestError("errorStart");
        return;
      }
      await api<ApiState>("/api/session", {
        method: "POST",
        headers: { "X-CSRF-Token": csrfToken || "" },
      });
      setState(await api<ApiState>("/api/session"));
    }
  };
  const clearPrivateWorkspace = () => {
    setState({
      language: currentSessionLanguage.current,
      plan: null,
      pending: false,
      response: null,
      conversation: [],
    });
    setDestination("");
    setRouteDraft(null);
    setStartDate(today);
    setDays(2);
    setMessage("");
    setErrors({});
    setRequestError("");
    setLastTurnSource(null);
    setVisuals({});
    setVisualsLoading(false);
    setView("itinerary");
    setChatOpen(false);
    setSavedTours([]);
    setSelectedSavedTour(null);
    setSavedToursCursor(null);
    setSavedToursHasMore(false);
    savedToursRequest.current += 1;
    setAdminUsers([]);
    setAdminUsersCursor(null);
    setAdminUsersHasMore(false);
    setAdminUsersLoading(false);
    setAdminUsersError("");
    setAdminUsageAvailable(true);
    setAdminUsersStatus("");
    setAdminUserUpdatingId(null);
    adminUsersRequest.current += 1;
    adminUserDeleteRequest.current += 1;
    setSelectedAdminUserId(null);
    setAdminUsage(null);
    setAdminUsageLoading(false);
    setAdminUsageError("");
    adminUsageRequest.current += 1;
  };
  const recheckAuth = async (readDeepLink: boolean) => {
    if (authRecheckInFlight.current) return;
    authRecheckInFlight.current = true;
    if (!readDeepLink) setLandingLanguage(currentSessionLanguage.current);
    setAuth(null);
    try {
      const current = await api<AuthState>("/api/auth/me");
      if (!current.authenticated) {
        setGuestPreview(false);
        clearPrivateWorkspace();
        const guest = await readGuestSession();
        if (guest) {
          restoreGuestDraft(guest);
          setState(guest);
          setGuestPreview(true);
          if (guest.pending) setLastTurnSource("itinerary");
        }
        setAuth(current);
        return;
      }
      setGuestPreview(false);
      if (current.access_status === "pending") {
        clearPrivateWorkspace();
        setAuth(current);
        return;
      }
      if (!current.is_admin && (window.location.pathname.startsWith("/admin") || view === "admin" || view === "admin-model-settings" || view === "admin-usage")) setView("itinerary");
      await load(current.csrf_token);
      const parameters = new URLSearchParams(window.location.search);
      const requestedLanguage = parameters.get("lang");
      if (readDeepLink && (requestedLanguage === "en" || requestedLanguage === "vi")) {
        const updated = await api<ApiState>("/api/session/language", {
          method: "PUT",
          headers: {
            "Content-Type": "application/json",
            "X-CSRF-Token": current.csrf_token || "",
          },
          body: JSON.stringify({ language: requestedLanguage }),
        });
        setState(updated);
        setLandingLanguage(requestedLanguage);
      }
      if (readDeepLink && parameters.get("view") === "saved") {
        setView("saved");
      }
      if (readDeepLink && (window.location.pathname === "/admin" || parameters.get("view") === "admin") && current.is_admin) {
        setView("admin");
      }
      if (readDeepLink && (window.location.pathname === "/admin/model-settings" || parameters.get("view") === "admin-model-settings") && current.is_admin) {
        setView("admin-model-settings");
      }
      if (readDeepLink && parameters.get("view") === "profile") {
        setView("profile");
      }
      if (readDeepLink && parameters.has("lang")) {
        parameters.delete("lang");
        const query = parameters.toString();
        window.history.replaceState(null, "", query ? `${window.location.pathname}?${query}` : window.location.pathname);
      }
      setAuth(current);
    } catch (error) {
      clearPrivateWorkspace();
      setAuth({ authenticated: false });
      setAuthError("authError");
      setRequestError(apiErrorMessageKey(error, "errorStart"));
    } finally {
      authRecheckInFlight.current = false;
    }
  };
  useEffect(() => {
    const parameters = new URLSearchParams(window.location.search);
    if (parameters.has("auth_error")) {
      const error = parameters.get("auth_error");
      setAuthError(error === "email_unverified" ? "authVerifyEmail" : error === "link_required" ? "authLinkRequired" : error === "link_failed" ? "linkMethodFailed" : error === "login_start_failed" ? "authStartFailed" : "authError");
      parameters.delete("auth_error");
    }
    if (parameters.get("auth_link") === "linked") setAuthNotice("linkGoogleDone");
    if (parameters.get("auth_link") === "password") setAuthNotice("linkPasswordDone");
    if (parameters.get("auth_link") === "email_otp") setAuthNotice("linkEmailCodeDone");
    parameters.delete("auth_link");
    const query = parameters.toString();
    window.history.replaceState(null, "", query ? `${window.location.pathname}?${query}` : window.location.pathname);
    void recheckAuth(true);
  }, []);
  useEffect(() => {
    const recheckOnFocus = () => {
      if (!guestPreview) void recheckAuth(false);
    };
    const recheckOnVisibility = () => {
      if (document.visibilityState === "visible") recheckOnFocus();
    };
    window.addEventListener("focus", recheckOnFocus);
    document.addEventListener("visibilitychange", recheckOnVisibility);
    return () => {
      window.removeEventListener("focus", recheckOnFocus);
      document.removeEventListener("visibilitychange", recheckOnVisibility);
    };
  }, [guestPreview]);
  useEffect(() => {
    if (!auth?.authenticated) return;
    const timer = window.setInterval(() => {
      if (document.visibilityState === "visible") {
        void api<AuthState>("/api/auth/me").catch(() => undefined);
      }
    }, 24 * 60 * 60 * 1000);
    return () => window.clearInterval(timer);
  }, [auth?.authenticated]);
  useEffect(() => {
    if (!state.pending) return;
    const timer = window.setInterval(() => void load(), 1200);
    return () => window.clearInterval(timer);
  }, [state.pending]);
  useEffect(() => {
    if (!accountOpen) return;
    const closeOnOutsideClick = (event: PointerEvent) => {
      if (!accountMenuRef.current?.contains(event.target as Node)) {
        setAccountOpen(false);
      }
    };
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      event.preventDefault();
      event.stopPropagation();
      setAccountOpen(false);
      accountTriggerRef.current?.focus();
    };
    document.addEventListener("pointerdown", closeOnOutsideClick);
    document.addEventListener("keydown", closeOnEscape);
    return () => {
      document.removeEventListener("pointerdown", closeOnOutsideClick);
      document.removeEventListener("keydown", closeOnEscape);
    };
  }, [accountOpen]);
  useEffect(() => {
    const plan = state.plan;
    if (!plan) {
      setVisuals({});
      return;
    }
    if (state.visuals_by_entry) {
      setVisuals(state.visuals_by_entry);
      return;
    }
    let active = true;
    setVisualsLoading(true);
    void api<{ visuals_by_entry: Record<string, Visual> }>(
      `/api/visuals?revision=${plan.revision}`,
    )
      .then((result) => {
        if (active) setVisuals(result.visuals_by_entry);
      })
      .catch(() => {
        if (active) setVisuals({});
      })
      .finally(() => {
        if (active) setVisualsLoading(false);
      });
    return () => {
      active = false;
    };
  }, [state.plan?.plan_id, state.plan?.revision, state.visuals_by_entry]);
  useEffect(() => {
    if (!graphImageUnavailable || graphSvg || graphFallbackLoading) return;
    setGraphFallbackLoading(true);
    setGraphError("");
    void api<{ svg: string }>("/api/graph")
      .then((result) => setGraphSvg(result.svg))
      .catch(() => setGraphError("errorGraph"))
      .finally(() => setGraphFallbackLoading(false));
  }, [graphFallbackLoading, graphImageUnavailable, graphSvg]);
  const submit = async (
    body: object,
    source: "itinerary" | "chat",
  ) => {
    // A saved-tour success describes the last snapshot, not a plan that may
    // change after this new request.
    setSaveStatus("");
    setLastTurnSource(source);
    setRequestError("");
    setSubmitting(true);
    try {
      await api<{ accepted: boolean }>("/api/turns", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRF-Token": auth?.csrf_token || state.csrf_token || "",
        },
        body: JSON.stringify(body),
      });
      await load();
      return true;
    } catch (error) {
      if (guestPreview && error instanceof ApiError && error.status === 401) {
        clearPrivateWorkspace();
        setGuestPreview(false);
      }
      setRequestError(apiErrorMessageKey(error, "errorSend"));
      return false;
    } finally {
      setSubmitting(false);
    }
  };
  const startGuestPreview = async () => {
    if (startingGuest) return;
    setStartingGuest(true);
    setRequestError("");
    try {
      let guestState = await readGuestSession();
      if (!guestState) guestState = await api<ApiState>("/api/session", { method: "POST" });
      if (guestState.language !== landingLanguage) {
        guestState = await api<ApiState>("/api/session/language", {
          method: "PUT",
          headers: {
            "Content-Type": "application/json",
            "X-CSRF-Token": guestState.csrf_token || "",
          },
          body: JSON.stringify({ language: landingLanguage }),
        });
      }
      restoreGuestDraft(guestState);
      setState(guestState);
      setGuestPreview(true);
      if (guestState.pending) setLastTurnSource("itinerary");
      setView("itinerary");
    } catch (error) {
      setRequestError(apiErrorMessageKey(error, "errorStart"));
    } finally {
      setStartingGuest(false);
    }
  };
  const loadSavedTours = async (append = false) => {
    if (!auth?.authenticated) return;
    if (append && (!savedToursCursor || savedToursLoading)) return;
    const request = ++savedToursRequest.current;
    const cursor = append ? `&cursor=${encodeURIComponent(savedToursCursor!)}` : "";
    if (!append) {
      setSavedToursCursor(null);
      setSavedToursHasMore(false);
    }
    setSavedToursLoading(true);
    setSavedToursError("");
    try {
      const result = await api<SavedTourPage>(
        `/api/saved-tours?limit=${savedToursPageSize}${cursor}`,
      );
      if (request !== savedToursRequest.current) return;
      setSavedTours((current) => append
        ? [...current, ...result.items.filter((tour) => !current.some((item) => item.id === tour.id))]
        : result.items);
      if (!append) {
        setSelectedSavedTour((selected) =>
          selected && result.items.some((tour) => tour.id === selected.id) ? selected : null,
        );
      }
      setSavedToursCursor(result.next_cursor);
      setSavedToursHasMore(result.has_more && result.next_cursor !== null);
    } catch {
      const current = await api<AuthState>("/api/auth/me").catch(() => null);
      if (current) setAuth(current);
      if (request === savedToursRequest.current) setSavedToursError("errorSavedTours");
    } finally {
      if (request === savedToursRequest.current) setSavedToursLoading(false);
    }
  };
  const [copyingTour, setCopyingTour] = useState(false);
  const [copyFailed, setCopyFailed] = useState(false);
  const previousCommittedPlan = useRef<Plan | null>(null);
  const [recentRevision, setRecentRevision] = useState<{ before: Plan; after: Plan } | null>(null);
  useEffect(() => {
    const previous = previousCommittedPlan.current;
    const next = state.plan;
    if (state.response?.status === "committed" && previous && next && previous.plan_id === next.plan_id && next.revision > previous.revision) {
      setRecentRevision({ before: previous, after: next });
    } else if (!next || previous?.plan_id !== next.plan_id || state.response?.status === "rejected") {
      setRecentRevision(null);
    }
    previousCommittedPlan.current = next;
  }, [state.plan, state.response]);
  const createEditableCopy = async (tour: SavedTour) => {
    if (!auth?.authenticated || state.pending || submitting || copyingTour) return;
    if ((state.plan || state.conversation.length) && !window.confirm(journeyCopy[state.language].confirm)) return;
    setCopyingTour(true);
    setCopyFailed(false);
    try {
      const copy = await api<ApiState>("/api/saved-tours/" + encodeURIComponent(tour.id) + "/editable-copy", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": auth.csrf_token || "" },
        body: JSON.stringify({
          current_plan_id: state.plan?.plan_id ?? null,
          current_revision: state.plan?.revision ?? null,
        }),
      });
      setState(copy);
      setMessage("");
      setErrors({});
      setRequestError("");
      setSaveStatus("");
      setLastTurnSource(null);
      setChatOpen(false);
      setView("itinerary");
      window.history.replaceState(null, "", "/");
      window.requestAnimationFrame(() => document.getElementById("itinerary-title")?.focus());
    } catch {
      setCopyFailed(true);
    } finally {
      setCopyingTour(false);
    }
  };
  const prefillStopAction = (action: StopAction, entry: Entry) => {
    const en = state.language === "en";
    const context = [entry.place.name, labels.day + " " + entry.day_index, entry.start_time.slice(0, 5) + "–" + entry.end_time.slice(0, 5)].join(", ");
    const prompt = en
      ? { time: "Change the time for " + context + " to: ", replace: "Replace " + context + " with: ", remove: "Remove " + context + " from the itinerary." }[action]
      : { time: "Đổi giờ điểm " + context + " sang: ", replace: "Thay " + context + " bằng: ", remove: "Bỏ " + context + " khỏi lịch trình." }[action];
    setMessage((draft) => draft.trim() ? draft.trimEnd() + " · " + prompt : prompt);
    setErrors((current) => ({ ...current, chat: undefined }));
    setChatOpen(true);
    window.requestAnimationFrame(() => {
      const input = document.getElementById("chat-widget-input");
      if (input instanceof HTMLInputElement) {
        input.focus();
        input.setSelectionRange(input.value.length, input.value.length);
      }
    });
  };
  const openSavedTours = () => {
    setAccountOpen(false);
    setView("saved");
  };
  useEffect(() => {
    if (view === "saved" && auth?.authenticated) void loadSavedTours(false);
  }, [view, auth?.authenticated]);
  const loadAdminUsers = async (append = false) => {
    if (!auth?.is_admin || auth.access_status !== "active") return;
    if (append && (!adminUsersCursor || adminUsersLoading)) return;
    const request = ++adminUsersRequest.current;
    const cursor = append ? `&cursor=${encodeURIComponent(adminUsersCursor!)}` : "";
    if (!append) {
      setAdminUsersCursor(null);
      setAdminUsersHasMore(false);
      setAdminUsageAvailable(true);
    }
    setAdminUsersLoading(true);
    setAdminUsersError("");
    try {
      const result = await api<AdminUsersPage>(
        `/api/admin/users?limit=${adminUsersPageSize}${cursor}`,
        { cache: "no-store" },
      );
      if (request !== adminUsersRequest.current) return;
      setAdminUsers((current) => append
        ? [...current, ...result.items.filter((user) => !current.some((item) => item.id === user.id))]
        : result.items);
      setAdminUsersCursor(result.next_cursor);
      setAdminUsageAvailable((current) => append ? current && result.usage_available : result.usage_available);
      setAdminUsersHasMore(result.has_more && result.next_cursor !== null);
    } catch {
      if (request === adminUsersRequest.current) setAdminUsersError("adminLoadError");
    } finally {
      if (request === adminUsersRequest.current) setAdminUsersLoading(false);
    }
  };
  useEffect(() => {
    if (view === "admin" && auth?.is_admin) void loadAdminUsers(false);
  }, [view, auth?.is_admin]);
  useEffect(() => {
    if (view !== "admin" || !auth?.is_admin || !selectedAdminUserId) return;
    const request = ++adminUsageRequest.current;
    setAdminUsage(null);
    if (!adminUsageStart || !adminUsageEnd || adminUsageStart > adminUsageEnd) {
      setAdminUsageLoading(false);
      setAdminUsageError("adminDateError");
      return;
    }
    setAdminUsageLoading(true);
    setAdminUsageError("");
    void api<AdminUsage>(`/api/admin/users/${encodeURIComponent(selectedAdminUserId)}/usage?start=${encodeURIComponent(adminUsageStart)}&end=${encodeURIComponent(adminUsageEnd)}`)
      .then((result) => { if (request === adminUsageRequest.current) setAdminUsage(result); })
      .catch(() => { if (request === adminUsageRequest.current) setAdminUsageError("adminUsageError"); })
      .finally(() => { if (request === adminUsageRequest.current) setAdminUsageLoading(false); });
  }, [view, auth?.is_admin, selectedAdminUserId, adminUsageStart, adminUsageEnd]);
  const changeAdminAccess = async (user: AdminUser) => {
    if (!auth?.csrf_token || adminUserUpdatingId) return;
    const access_status = user.access_status === "active" ? "blocked" : "active";
    const confirmation = access_status === "blocked" ? labels.adminConfirmBlock : labels.adminConfirmGrant;
    if (!window.confirm(confirmation)) return;
    const request = adminUsersRequest.current;
    setAdminUserUpdatingId(user.id);
    setAdminUsersError("");
    setAdminUsersStatus("");
    try {
      await api<unknown>(`/api/admin/users/${encodeURIComponent(user.id)}/access`, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": auth.csrf_token },
        body: JSON.stringify({ access_status }),
      });
      if (request !== adminUsersRequest.current) return;
      setAdminUsers((current) => current.map((item) => item.id === user.id ? { ...item, access_status } : item));
      setAdminUsersStatus("adminAccessUpdated");
    } catch {
      if (request === adminUsersRequest.current) setAdminUsersError("adminUpdateError");
    } finally {
      if (request === adminUsersRequest.current) setAdminUserUpdatingId(null);
    }
  };
  const deleteAdminUser = async (user: AdminUser) => {
    if (!auth?.csrf_token || adminUserUpdatingId) return;
    if (!window.confirm(`${labels.adminConfirmDelete}\n\n${user.email || user.id}`)) return;
    const request = ++adminUserDeleteRequest.current;
    setAdminUserUpdatingId(user.id);
    setAdminUsersError("");
    setAdminUsersStatus("");
    try {
      await api<void>(`/api/admin/users/${encodeURIComponent(user.id)}/delete`, {
        method: "POST",
        headers: { "X-CSRF-Token": auth.csrf_token },
      });
      if (request !== adminUserDeleteRequest.current) return;
      setAdminUsers((current) => current.filter((item) => item.id !== user.id));
      setAdminUsersStatus("adminDeleteSuccess");
      if (selectedAdminUserId === user.id) {
        setSelectedAdminUserId(null);
        setAdminUsage(null);
        setAdminUsageLoading(false);
        setAdminUsageError("");
        adminUsageRequest.current += 1;
      }
    } catch {
      if (request !== adminUserDeleteRequest.current) return;
      setAdminUsersStatus("adminDeleteError");
    } finally {
      if (request === adminUserDeleteRequest.current) {
        setAdminUserUpdatingId(null);
        await loadAdminUsers(false);
      }
    }
  };
  const signIn = (returnTo = "/", intent: "login" | "google" | "email" | "signup" | "otp" | "existing" = "login") => {
    setAccountOpen(false);
    const separator = returnTo.includes("?") ? "&" : "?";
    const localizedReturnTo = `${returnTo}${separator}lang=${landingLanguage}`;
    const query = new URLSearchParams({ return_to: localizedReturnTo });
    if (rememberLogin) query.set("remember_login", "true");
    if (intent !== "login") query.set("intent", intent);
    window.location.assign(`/api/auth/login?${query.toString()}`);
  };
  const linkGoogle = async () => {
    if (!auth?.csrf_token || linkingGoogle) return;
    setAccountOpen(false);
    setAuthError("");
    setLinkingGoogle(true);
    try {
      const result = await api<{ authorization_url: string }>("/api/auth/link/google", {
        method: "POST",
        headers: { "X-CSRF-Token": auth.csrf_token },
      });
      window.location.assign(result.authorization_url);
    } catch (error) {
      setAuthError(error instanceof ApiError && error.status === 409 ? "linkGoogleRecent" : "linkGoogleFailed");
      setLinkingGoogle(false);
    }
  };
  const linkEmailCode = async () => {
    if (!auth?.csrf_token || linkingEmailCode) return;
    setAuthError("");
    setAuthNotice("");
    setLinkingEmailCode(true);
    try {
      const result = await api<{ authorization_url: string }>("/api/auth/link/email-otp", {
        method: "POST",
        headers: { "X-CSRF-Token": auth.csrf_token },
      });
      window.location.assign(result.authorization_url);
    } catch (error) {
      setAuthError(error instanceof ApiError && error.status === 409 ? "linkEmailCodeRecent" : "linkEmailCodeFailed");
      setLinkingEmailCode(false);
    }
  };
  const startPasswordLink = async (mode: "signup" | "link") => {
    if (!auth?.csrf_token || linkingPassword) return;
    setAuthError("");
    setAuthNotice("");
    setLinkingPassword(true);
    try {
      const result = await api<{ authorization_url: string }>(`/api/auth/link/password?mode=${mode}`, {
        method: "POST",
        headers: { "X-CSRF-Token": auth.csrf_token },
      });
      window.location.assign(result.authorization_url);
    } catch (error) {
      setAuthError(error instanceof ApiError && error.status === 409 ? "passwordActionRecent" : "linkPasswordFailed");
      setLinkingPassword(false);
    }
  };
  const resetPassword = async () => {
    if (!auth?.csrf_token || resettingPassword) return;
    setAuthError("");
    setAuthNotice("");
    setResettingPassword(true);
    try {
      await api<unknown>("/api/auth/password/reset", {
        method: "POST",
        headers: { "X-CSRF-Token": auth.csrf_token },
      });
      setAuthNotice("passwordResetSent");
    } catch (error) {
      setAuthError(error instanceof ApiError && error.status === 429 ? "passwordRateLimited" : "passwordResetFailed");
    } finally {
      setResettingPassword(false);
    }
  };
  const signOut = async () => {
    if (!auth?.csrf_token || signingOut) return;
    setSigningOut(true);
    setAuthError("");
    try {
      const result = await api<{ logout_url: string }>("/api/auth/logout", {
        method: "POST",
        headers: { "X-CSRF-Token": auth.csrf_token },
      });
      setAuth({ authenticated: false });
      setSavedTours([]);
      setSelectedSavedTour(null);
      setSavedToursCursor(null);
      setSavedToursHasMore(false);
      savedToursRequest.current += 1;
      setAdminUsers([]);
      setAdminUsersCursor(null);
      setAdminUsersHasMore(false);
      adminUsersRequest.current += 1;
      window.location.assign(result.logout_url);
    } catch {
      setAuthError("signOutError");
    } finally {
      setSigningOut(false);
    }
  };
  const selectSavedTour = async (id: string) => {
    setSavedTourLoadingId(id);
    setSavedToursError("");
    try {
      setSelectedSavedTour(await api<SavedTour>(`/api/saved-tours/${id}`));
    } catch {
      setSavedToursError("errorSavedTours");
    } finally {
      setSavedTourLoadingId(null);
    }
  };
  const saveTour = async () => {
    if (!state.plan || state.pending || savingTour) return;
    if (!auth?.authenticated) {
      signIn("/");
      return;
    }
    setSavingTour(true);
    setSaveStatus("");
    try {
      const saved = await api<SavedTour>("/api/saved-tours", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": auth.csrf_token || "" },
        body: JSON.stringify({}),
      });
      setSavedTours((tours) => [saved, ...tours.filter((tour) => tour.id !== saved.id)]);
      setSaveStatus("saveTourSuccess");
    } catch {
      const current = await api<AuthState>("/api/auth/me").catch(() => null);
      if (current) setAuth(current);
      setSaveStatus("errorSaveTour");
    } finally {
      setSavingTour(false);
    }
  };
  const deleteSavedTour = async (tour: SavedTourSummary) => {
    if (!window.confirm(labels.confirmDeleteSavedTour)) return;
    setSavedTourDeletingId(tour.id);
    setSavedToursError("");
    try {
      await api<void>(`/api/saved-tours/${tour.id}`, {
        method: "DELETE",
        headers: { "X-CSRF-Token": auth?.csrf_token || "" },
      });
      setSavedTours((tours) => tours.filter((item) => item.id !== tour.id));
      if (selectedSavedTour?.id === tour.id) setSelectedSavedTour(null);
    } catch {
      setSavedToursError("errorDeleteSavedTour");
    } finally {
      setSavedTourDeletingId(null);
    }
  };
  const claimOldTours = async () => {
    if (!auth?.csrf_token || claimingTours) return;
    setClaimingTours(true);
    setClaimStatus("");
    try {
      const result = await api<ClaimResult>("/api/saved-tours/claim", {
        method: "POST",
        headers: { "X-CSRF-Token": auth.csrf_token },
      });
      setClaimStatus(result.conflicts.length > 0
        ? "claimOldToursConflict"
        : result.claimed_count > 0
          ? "claimOldToursDone"
          : "claimOldToursNone");
      if (result.claimed_count > 0) await loadSavedTours(false);
    } catch {
      setClaimStatus("claimOldToursError");
    } finally {
      setClaimingTours(false);
    }
  };
  const selectedDestination = routeDraft ? routeDestination(routeDraft) : cleanLocation(destination);
  const routeLabels = routeText[state.language];
  const dayCap = guestPreview ? 3 : 14;
  const allocationWarning = routeDraft ? routeDaysWarning(routeDraft, days, dayCap, state.language) : "";
  const routeBlocked = Boolean(routeDraft && (allocationWarning || invalidRouteNames(routeDraft)));
  const updateRouteDraft = (stops: RouteStop[]) => {
    setRouteDraft(stops);
    // Renaming or reordering must not undo a user's explicit total-day choice.
    const total = allocatedDays(stops);
    if (!routeDraft || total !== allocatedDays(routeDraft)) {
      setDays(Math.min(total, dayCap));
      setErrors((previous) => ({ ...previous, days: undefined }));
    }
  };
  const sameDestination = Boolean(
    state.plan && !routeDraft &&
    selectedDestination.toLocaleLowerCase() === state.plan.destination.trim().replace(/\s+/g, " ").toLocaleLowerCase(),
  );
  const unchangedTrip = Boolean(
    sameDestination && state.plan &&
    startDate === state.plan.start_date && days === state.plan.day_count,
  );
  const makePlan = async (event: FormEvent) => {
    event.preventDefault();
    const next: FormErrors = {};
    if (!routeDraft && !destination.trim())
      next.destination = "requiredDestination";
    if (!startDate) next.startDate = "requiredStartDate";
    if (!Number.isInteger(days) || days < 1 || days > dayCap)
      next.days = "requiredDays";
    setErrors(next);
    if (Object.keys(next).length) return;
    if (unchangedTrip || routeBlocked) return;
    if (!sameDestination && !routeDraft) {
      const locations = quickRoute(destination);
      if (locations.length > 1 && locations.length <= 14) {
        updateRouteDraft(evenRoute(locations, days));
        return;
      }
      if (locations.length > 14) {
        setErrors({ destination: "tooManyRouteStops" });
        return;
      }
    }
    const now = new Date();
    const localToday = new Date(now.getTime() - now.getTimezoneOffset() * 60_000)
      .toISOString().slice(0, 10);
    if (startDate < localToday && !window.confirm(labels.confirmPastDate)) return;
    if (state.plan && !sameDestination) {
      if (!window.confirm(routeDraft ? routeLabels.replace : labels.confirmReset)) return;
    }
    await submit({
      ...(state.plan && !sameDestination ? { replace_plan: true } : {}),
      message: sameDestination
        ? state.language === "en"
          ? `Revise the current ${selectedDestination} itinerary to start on ${startDate} and last ${days} days, preserving existing stops where possible.`
          : `Điều chỉnh lịch trình hiện tại tại ${selectedDestination} bắt đầu ngày ${startDate}, kéo dài ${days} ngày; giữ các điểm dừng hiện có khi còn phù hợp.`
        : state.language === "en"
          ? `Create a ${days}-day sightseeing itinerary in ${selectedDestination}, starting on ${startDate}.`
          : `Hãy tạo lịch trình tham quan ${days} ngày tại ${selectedDestination}, bắt đầu ngày ${startDate}.`,
      request: {
        destination: selectedDestination,
        start_date: startDate,
        day_count: days,
        ...(routeDraft ? { route_stops: routeDraft.map(({ location, days }) => ({ location: cleanLocation(location), days })) } : {}),
      },
    }, "itinerary");
  };
  const graphImageFailed = () => {
    setGraphImageLoading(false);
    setGraphImageUnavailable(true);
  };
  const reset = async () => {
    if (state.pending || submitting) return;
    if (state.plan && !window.confirm(labels.confirmReset)) return;
    setLastTurnSource(null);
    setRequestError("");
    try {
      const replacement = await api<ApiState>("/api/session/reset", {
        method: "POST",
        headers: { "X-CSRF-Token": auth?.csrf_token || state.csrf_token || "" },
      });
      setState(replacement);
      setLastTurnSource(null);
      setDestination("");
      setRouteDraft(null);
      setStartDate(today);
      setDays(2);
      setMessage("");
      setErrors({});
      setVisuals({});
      setVisualsLoading(false);
      setChatOpen(false);
      setSaveStatus("");
      setSelectedSavedTour(null);
      setView("itinerary");
      window.history.replaceState(null, "", "/");
    } catch (error) {
      setRequestError(apiErrorMessageKey(error, "errorReset"));
    }
  };
  const changeLanguage = async (language: Language) => {
    if ((!auth?.authenticated && !guestPreview) || auth?.access_status === "pending") {
      setLandingLanguage(language);
      return;
    }
    if (language === state.language) return;
    try {
      const updated = await api<ApiState>("/api/session/language", {
        method: "PUT",
        headers: {
          "Content-Type": "application/json",
          "X-CSRF-Token": auth?.csrf_token || state.csrf_token || "",
        },
        body: JSON.stringify({ language }),
      });
      setState(updated);
      setRequestError("");
    } catch (error) {
      setLastTurnSource(null);
      setRequestError(apiErrorMessageKey(error, "errorConnection"));
    }
  };
  const itineraryProgress = state.pending && (lastTurnSource === "itinerary" || state.progress) && (
    <section
      className="rounded-2xl border border-blue-200 bg-blue-50 p-4 text-blue-900"
      role="status"
      aria-live="polite"
    >
      <div className="flex items-center gap-3">
        <LoaderCircle className="size-5 shrink-0 animate-spin" aria-hidden="true" />
        <span className="font-semibold">{labels.pending}</span>
        {state.progress && <span className="ml-auto font-bold tabular-nums">{state.progress.percent}%</span>}
      </div>
      {state.progress && <>
        <div
          role="progressbar"
          aria-label={labels.progressLabel}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={state.progress.percent}
          aria-valuetext={`${state.progress.percent}% · ${progressStages[state.progress.stage] || labels.progressQueued}`}
          className="mt-3 h-2 overflow-hidden rounded-full bg-blue-200"
        >
          <div className="h-full rounded-full bg-primary transition-[width] duration-300 motion-reduce:transition-none" style={{ width: `${state.progress.percent}%` }} />
        </div>
        <p className="mt-2 text-sm">{progressStages[state.progress.stage] || labels.progressQueued}</p>
        <p className="mt-1 text-xs text-blue-800">{labels.progressNote}</p>
      </>}
    </section>
  );
  const formNeedsAttention = lastTurnSource === "itinerary" && (state.pending || submitting)
    || Boolean(requestError && lastTurnSource !== "chat")
    || Boolean(errors.destination || errors.startDate || errors.days);
  const tripEditExpanded = mobileTripEditOpen || formNeedsAttention;
  const departureForm = (
    <form
      id="trip-details-form"
      noValidate
      onSubmit={makePlan}
      className="departure-form rounded-3xl border border-blue-100 bg-white p-5 sm:p-8"
    >
      <p className="journal-eyebrow mb-3"><MapPin size={16} aria-hidden="true" />{sameDestination ? labels.reviseJourney : labels.yourNextJourney}</p>
      <h2 className="font-heading text-xl font-bold tracking-tight">
        {sameDestination ? labels.adjustJourney : labels.startJourney}
      </h2>
      <div className="mt-6 grid gap-5">
        {routeDraft ? (
          <RouteAllocation stops={routeDraft} days={days} cap={dayCap} startDate={startDate}
            language={state.language} busy={state.pending || submitting}
            onChange={updateRouteDraft} onBack={() => setRouteDraft(null)} />
        ) : <label className="font-semibold" htmlFor="destination">
          {labels.destination}
          <input
            id="destination"
            value={destination}
            onChange={(event) => setDestination(event.target.value)}
            aria-invalid={Boolean(errors.destination)}
            aria-describedby={errors.destination ? "destination-error" : undefined}
            placeholder={labels.destinationPlaceholder}
            disabled={state.pending || submitting}
            className="mt-2 block min-h-12 w-full rounded-xl border border-slate-300 bg-white px-4 text-base"
          />
          <span id="destination-error"><FieldError message={errors.destination ? labels[errors.destination] : undefined} /></span>
        </label>}
        {!routeDraft && (!sameDestination || state.plan?.route_stops) && (
          <button type="button" disabled={state.pending || submitting}
            className="min-h-11 justify-self-start rounded-lg border border-slate-300 px-3 text-sm font-semibold text-slate-800 hover:bg-blue-50"
            onClick={() => {
              if (sameDestination && state.plan?.route_stops) {
                updateRouteDraft(state.plan.route_stops);
                return;
              }
              const parsed = quickRoute(destination);
              updateRouteDraft(evenRoute(parsed.length && parsed.length <= 14 ? parsed : [cleanLocation(destination), ""], days));
            }}>{sameDestination && state.plan?.route_stops ? routeLabels.newAllocation : routeLabels.edit}</button>
        )}
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="font-semibold">
            <span id="start-date-label">{labels.startDate}</span>
            <StartDatePicker
              value={startDate}
              language={state.language}
              labels={{
                startDate: labels.startDate,
                calendarMonth: labels.calendarMonth,
                calendarYear: labels.calendarYear,
                previousMonth: labels.previousMonth,
                nextMonth: labels.nextMonth,
                closeCalendar: labels.closeCalendar,
              }}
              disabled={state.pending || submitting}
              invalid={Boolean(errors.startDate)}
              describedBy={
                errors.startDate ? "start-date-error" : undefined
              }
              onChange={setStartDate}
            />
            <span id="start-date-error">
              <FieldError
                message={
                  errors.startDate ? labels[errors.startDate] : undefined
                }
              />
            </span>
          </div>
          <label className="font-semibold" htmlFor="day-count">
            {routeDraft ? routeLabels.tripDays : labels.days}
            <select
              id="day-count"
              value={days}
              onChange={(event) =>
                setDays(Number(event.target.value))
              }
              aria-invalid={Boolean(errors.days || allocationWarning)}
              aria-describedby={[guestPreview && "guest-trip-day-limit", errors.days && "day-count-error", allocationWarning && "route-days-warning"].filter(Boolean).join(" ") || undefined}
              disabled={state.pending || submitting || Boolean(sameDestination && state.plan?.route_stops)}
              className="mt-2 block min-h-12 w-full rounded-xl border border-slate-300 bg-white px-3"
            >
              {Array.from({ length: dayCap }, (_, index) => index + 1).map((number) => (
                <option key={number} value={number}>
                  {number} {labels.dayUnit}
                </option>
              ))}
            </select>
            {guestPreview && <span id="guest-trip-day-limit" className="mt-2 block text-sm font-normal text-slate-600">{labels.guestMaxDays}</span>}
            <span id="day-count-error"><FieldError message={errors.days ? labels[errors.days] : undefined} /></span>
          </label>
        </div>
        <div className="grid gap-5">
          {routeDraft && (
            <div id="route-days-warning" aria-live="polite" className={allocationWarning
              ? "flex min-w-0 items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 px-3 py-2.5 text-sm leading-snug text-amber-950"
              : "sr-only"}>
              {allocationWarning && <>
                <TriangleAlert size={17} className="mt-0.5 shrink-0" aria-hidden="true" />
                <p>{allocationWarning}</p>
              </>}
            </div>
          )}
          {state.plan && (
            <p className="revision-form-note flex items-start gap-2 text-sm leading-5 text-slate-600">
              <MapPin size={16} className="mt-0.5 shrink-0 text-blue-700" aria-hidden="true" />
              <span>{sameDestination && state.plan?.route_stops ? routeLabels.fixed : sameDestination ? labels.revisionGuideDates : labels.revisionGuideDestination}</span>
            </p>
          )}
          <button
            ref={tripSubmitButtonRef}
            disabled={state.pending || submitting || unchangedTrip || routeBlocked}
            className="inline-flex min-h-12 w-full items-center justify-center gap-2 rounded-xl bg-primary px-5 font-bold text-white shadow-lg shadow-blue-500/25 hover:bg-blue-500 disabled:opacity-60 lg:min-h-14 lg:px-8 lg:text-lg"
          >
            {state.pending && lastTurnSource === "itinerary" ? (
              <LoaderCircle className="animate-spin" />
            ) : (
              <Sparkles size={18} />
            )}
            {!routeDraft && !sameDestination && quickRoute(destination).length > 1
              ? routeLabels.review
              : state.plan
              ? sameDestination
                ? labels.createVersion
                : labels.createNewTrip
              : labels.create}
          </button>
          {requestError && lastTurnSource !== "chat" && (
            <p className="rounded-xl bg-red-50 p-4 text-red-800" role="alert">{labels[requestError]}</p>
          )}
        </div>
      </div>
    </form>
  );
  if (auth === null) {
    return (
      <main className="grid min-h-dvh place-items-center bg-gradient-to-b from-blue-50 via-white to-white px-4 text-slate-700">
        <p className="inline-flex items-center gap-3" role="status" aria-live="polite">
          <LoaderCircle className="animate-spin text-primary" aria-hidden="true" />
          {labels.authChecking}
        </p>
      </main>
    );
  }
  if (!auth.authenticated && !guestPreview) {
    return (
      <div className="explore-landing min-h-dvh text-slate-900">
        <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 rounded bg-white p-3">
          {labels.skip}
        </a>
        <header className="travel-masthead border-b border-blue-100 bg-white/95 backdrop-blur">
          <div className="mx-auto flex max-w-7xl items-center justify-between gap-3 px-4 py-4 sm:px-6">
            <div className="flex items-center gap-3 font-heading font-bold">
              <span className="grid size-10 place-items-center rounded-2xl bg-primary text-white"><Compass aria-hidden="true" /></span>
              <span>{labels.brand}</span>
            </div>
            <div className="flex items-center gap-2">
            <button type="button" onClick={() => setTheme((current) => current === "dark" ? "light" : "dark")} aria-label={themeToggleLabel} title={themeToggleLabel} className="inline-flex min-h-11 min-w-11 items-center justify-center rounded-xl border border-blue-100 bg-white text-slate-700 transition hover:bg-blue-50" >
              {theme === "dark" ? <Sun size={19} aria-hidden="true" /> : <Moon size={19} aria-hidden="true" />}
            </button>
            <div className="inline-flex items-center rounded-xl border border-blue-100 bg-blue-50/70 p-1" role="group" aria-label={labels.language}>
              <button type="button" aria-label={labels.switchToVietnamese} aria-pressed={landingLanguage === "vi"} onClick={() => void changeLanguage("vi")} className={`min-h-11 min-w-11 rounded-lg px-2 text-sm font-bold transition-colors ${landingLanguage === "vi" ? "bg-primary text-white shadow-sm" : "text-slate-700 hover:bg-white"}`}>VI</button>
              <button type="button" aria-label={labels.switchToEnglish} aria-pressed={landingLanguage === "en"} onClick={() => void changeLanguage("en")} className={`min-h-11 min-w-11 rounded-lg px-2 text-sm font-bold transition-colors ${landingLanguage === "en" ? "bg-primary text-white shadow-sm" : "text-slate-700 hover:bg-white"}`}>EN</button>
            </div>
            </div>
          </div>
        </header>
        <main id="main" className="explore-hero mx-auto grid max-w-7xl items-stretch gap-5 px-4 py-5 sm:gap-6 sm:px-6 sm:py-10 lg:grid-cols-[1.15fr_.85fr]">
          <section className="explore-story rise order-last lg:order-first">
            <p className="journal-eyebrow mb-5"><Compass size={16} aria-hidden="true" />{labels.landingEyebrow}</p>
            <h1 className="explore-title font-heading text-4xl font-bold leading-tight tracking-tight sm:text-5xl lg:text-6xl">{labels.landingTitle}</h1>
            <p className="explore-description mt-5 max-w-xl text-lg leading-8">{labels.landingDescription}</p>
            <ul className="explore-benefits mt-6 grid gap-3" aria-label={labels.landingEyebrow}>
              <li className="flex items-start gap-3"><CheckCircle2 className="mt-0.5 shrink-0 text-primary" size={20} aria-hidden="true" />{labels.landingEvidence}</li>
              <li className="flex items-start gap-3"><MessageCircle className="mt-0.5 shrink-0 text-primary" size={20} aria-hidden="true" />{labels.landingChat}</li>
            </ul>
            <ExplorationArt />
          </section>
          <section className="departure-card rise order-first rounded-3xl border border-blue-100 bg-white p-6 shadow-xl shadow-blue-900/10 sm:p-9 lg:order-last" aria-labelledby="landing-action-title">
            <div className="flex items-center gap-3">
              <Compass className="size-8 shrink-0 text-primary" aria-hidden="true" />
              <h2 id="landing-action-title" className="font-heading text-xl font-bold tracking-tight sm:text-2xl">{labels.landingActionTitle}</h2>
            </div>
            <p className="mt-2 leading-6 text-slate-700">{auth === null ? labels.authChecking : labels.landingAccess}</p>
            {authError && <p className="mt-4 rounded-xl bg-red-50 p-3 text-sm text-red-800" role="alert">{labels[authError]}</p>}
            {auth !== null && <button type="button" onClick={() => void startGuestPreview()} disabled={startingGuest} className="mt-5 inline-flex min-h-12 w-full items-center justify-center gap-2 rounded-xl bg-primary px-5 font-bold text-white shadow-lg shadow-blue-500/25 transition hover:bg-blue-500 focus-visible:outline focus-visible:outline-4 focus-visible:outline-blue-300 disabled:opacity-50">{startingGuest ? <LoaderCircle className="size-4 animate-spin" aria-hidden="true" /> : <Compass size={18} aria-hidden="true" />}{labels.tryGuestPreview}</button>}
            {requestError && <p className="mt-3 text-sm text-red-800" role="alert">{labels[requestError]}</p>}
            {authError === "authLinkRequired" && <button type="button" onClick={() => signIn("/", "existing")} className="mt-3 inline-flex min-h-11 items-center rounded-xl border border-blue-200 bg-white px-4 font-semibold text-blue-800 focus-visible:outline focus-visible:outline-4 focus-visible:outline-blue-300">{labels.signInExisting}</button>}
            {auth !== null && <label className="mt-4 flex min-h-11 cursor-pointer items-center gap-3 text-sm font-semibold text-slate-700">
              <input type="checkbox" checked={rememberLogin} onChange={(event) => setRememberLogin(event.target.checked)} className="size-5 accent-primary focus-visible:outline focus-visible:outline-4 focus-visible:outline-blue-300" />
              <span>{labels.rememberLogin}</span>
            </label>}
            {auth !== null && <div className="mt-4 grid gap-2 sm:mt-7 sm:gap-3">
              <button type="button" onClick={() => signIn("/", "google")} className="inline-flex min-h-12 w-full items-center justify-center gap-2 rounded-xl bg-primary px-5 font-bold text-white shadow-lg shadow-blue-500/25 transition hover:bg-blue-500 focus-visible:outline focus-visible:outline-4 focus-visible:outline-blue-300"><LogIn size={18} aria-hidden="true" />{labels.signInWithGoogle}</button>
              <button type="button" onClick={() => signIn("/", "email")} className="inline-flex min-h-12 w-full items-center justify-center gap-2 rounded-xl border border-blue-200 bg-white px-5 font-bold text-blue-800 transition hover:bg-blue-50 focus-visible:outline focus-visible:outline-4 focus-visible:outline-blue-300"><LogIn size={18} aria-hidden="true" />{labels.signInWithEmail}</button>
              <button type="button" onClick={() => signIn("/", "signup")} className="inline-flex min-h-12 w-full items-center justify-center gap-2 rounded-xl border border-blue-200 bg-white px-5 font-bold text-blue-800 transition hover:bg-blue-50 focus-visible:outline focus-visible:outline-4 focus-visible:outline-blue-300"><UserPlus size={18} aria-hidden="true" />{labels.registerWithEmail}</button>
              <button type="button" onClick={() => signIn("/", "otp")} className="min-h-11 rounded-xl px-3 text-sm font-semibold text-blue-800 underline-offset-4 hover:underline focus-visible:outline focus-visible:outline-4 focus-visible:outline-blue-300">{labels.signInWithCode}</button>
            </div>}
          </section>
        </main>
        <section id="how-to-use" className="mx-auto max-w-7xl scroll-mt-6 px-4 pb-16 sm:px-6" aria-labelledby="guide-title">
          <div className="explore-guide py-8 sm:py-10">
            <p className="journal-eyebrow">{labels.guideEyebrow}</p>
            <h2 id="guide-title" className="mt-2 font-heading text-3xl font-bold">{labels.guideTitle}</h2>
            <p className="mt-3 max-w-2xl leading-7 text-slate-700">{labels.guideDescription}</p>
            <ol className="guide-chapters mt-8">
              {([1, 2, 3, 4, 5] as const).map((step) => (
                <li key={step} className="guide-flow-item">
                  {step < 5 && <svg className="guide-flow-route" viewBox="0 0 40 100" preserveAspectRatio="none" aria-hidden="true" focusable="false"><path d="M20 0 C4 20 4 35 20 50 S36 80 20 100" /></svg>}
                  <span className="guide-flow-node font-heading" aria-hidden="true">{String(step).padStart(2, "0")}</span>
                  <GuideLandscape step={step} />
                  <div className="guide-step rounded-2xl border border-blue-100 bg-white p-5" style={{ animationDelay: `${(step - 1) * 80}ms` }}>
                    <GuideScene step={step} />
                    <h3 className="mt-4 font-heading text-lg font-semibold">{labels[`guideStep${step}Title`]}</h3>
                    <p className="mt-2 leading-6 text-slate-700">{labels[`guideStep${step}Body`]}</p>
                  </div>
                </li>
              ))}
            </ol>
          </div>
        </section>
      </div>
    );
  }
  if (auth.access_status === "pending") {
    return (
      <div className="min-h-dvh bg-gradient-to-b from-blue-50 via-white to-white text-slate-900">
        <header className="border-b border-blue-100 bg-white/90">
          <div className="mx-auto flex max-w-7xl items-center justify-between gap-3 px-4 py-4 sm:px-6">
            <span className="font-heading font-bold">{labels.brand}</span>
            <div className="flex items-center gap-2">
              <button type="button" onClick={() => setTheme((current) => current === "dark" ? "light" : "dark")} aria-label={themeToggleLabel} title={themeToggleLabel} className="inline-flex min-h-11 min-w-11 items-center justify-center rounded-xl border border-blue-100 bg-white text-slate-700 hover:bg-blue-50">
                {theme === "dark" ? <Sun size={19} aria-hidden="true" /> : <Moon size={19} aria-hidden="true" />}
              </button>
            <div className="inline-flex gap-2" role="group" aria-label={labels.language}>
              <button type="button" onClick={() => setLandingLanguage("vi")} aria-pressed={landingLanguage === "vi"} className="min-h-11 min-w-11 rounded-lg border border-blue-100 px-2 font-bold focus-visible:outline focus-visible:outline-4 focus-visible:outline-blue-300">VI</button>
              <button type="button" onClick={() => setLandingLanguage("en")} aria-pressed={landingLanguage === "en"} className="min-h-11 min-w-11 rounded-lg border border-blue-100 px-2 font-bold focus-visible:outline focus-visible:outline-4 focus-visible:outline-blue-300">EN</button>
            </div>
            </div>
          </div>
        </header>
        <main className="mx-auto max-w-xl px-4 py-16 sm:px-6">
          <section className="rounded-3xl border border-blue-100 bg-white p-7 shadow-sm" aria-labelledby="approval-title">
            <ShieldCheck className="text-primary" aria-hidden="true" />
            <h1 id="approval-title" className="mt-4 font-heading text-2xl font-bold">{labels.adminPending}</h1>
            <p className="mt-3 text-slate-700">{labels.approvalPending}</p>
            <p className="mt-2 break-all text-sm text-slate-600">{auth.email}</p>
            {authError && <p className="mt-4 text-red-800" role="alert">{labels[authError]}</p>}
            <button type="button" onClick={() => window.location.assign(`/?lang=${landingLanguage}`)} className="mt-6 inline-flex min-h-11 items-center rounded-xl bg-primary px-4 font-semibold text-white hover:bg-blue-500 focus-visible:outline focus-visible:outline-4 focus-visible:outline-blue-300">{labels.approvalRefresh}</button>
            <button type="button" onClick={() => void signOut()} disabled={signingOut} className="ml-2 mt-3 inline-flex min-h-11 items-center rounded-xl border border-blue-200 px-4 font-semibold text-slate-700 hover:bg-blue-50 disabled:opacity-50">{signingOut ? labels.signingOut : labels.signOut}</button>
          </section>
        </main>
      </div>
    );
  }
  return (
    <div className="travel-workspace min-h-dvh">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 rounded bg-white p-3"
      >
        {labels.skip}
      </a>
      <header className="travel-masthead relative z-10 border-b border-blue-100 bg-white/95 backdrop-blur md:sticky md:top-0 md:z-30">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-3 px-4 py-4 sm:px-6">
          <button
            type="button"
            onClick={() => void reset()}
            disabled={state.pending || submitting}
            aria-label={labels.home}
            className="flex items-center gap-3 rounded-xl font-heading font-bold disabled:cursor-not-allowed disabled:opacity-50"
          >
            <span className="grid size-10 place-items-center rounded-2xl bg-primary text-white">
              <Compass />
            </span>
            <span>{labels.brand}</span>
          </button>
          <div className="flex items-center gap-1">
            <button
              type="button"
              onClick={() => setTheme((current) => current === "dark" ? "light" : "dark")}
              aria-label={themeToggleLabel}
              title={themeToggleLabel}
              className="inline-flex min-h-11 min-w-11 items-center justify-center rounded-xl text-slate-700 transition hover:bg-blue-50 focus-visible:outline focus-visible:outline-4 focus-visible:outline-blue-300"
            >
              {theme === "dark" ? <Sun size={19} aria-hidden="true" /> : <Moon size={19} aria-hidden="true" />}
            </button>
            <div
              className="inline-flex items-center rounded-xl border border-blue-100 bg-blue-50/70 p-1"
              role="group"
              aria-label={labels.language}
            >
              <button
                type="button"
                aria-label={labels.switchToVietnamese}
                aria-pressed={state.language === "vi"}
                title={labels.switchToVietnamese}
                onClick={() => void changeLanguage("vi")}
                className={`min-h-11 min-w-11 rounded-lg px-2 text-sm font-bold transition-colors ${state.language === "vi" ? "bg-primary text-white shadow-sm" : "text-slate-700 hover:bg-white"}`}
              >
                <span className="lg:hidden">VI</span>
                <span className="hidden lg:inline">{labels.languageVietnamese}</span>
              </button>
              <button
                type="button"
                aria-label={labels.switchToEnglish}
                aria-pressed={state.language === "en"}
                title={labels.switchToEnglish}
                onClick={() => void changeLanguage("en")}
                className={`min-h-11 min-w-11 rounded-lg px-2 text-sm font-bold transition-colors ${state.language === "en" ? "bg-primary text-white shadow-sm" : "text-slate-700 hover:bg-white"}`}
              >
                <span className="lg:hidden">EN</span>
                <span className="hidden lg:inline">{labels.languageEnglish}</span>
              </button>
            </div>
            {view !== "admin" && view !== "admin-model-settings" && view !== "admin-usage" && (
              <button
                ref={desktopChatTriggerRef}
                type="button"
                onClick={() => setChatOpen((open) => !open)}
                aria-expanded={chatOpen}
                aria-controls="chat-panel"
                aria-label={chatOpen ? labels.closeChat : labels.openChat}
                title={chatOpen ? labels.closeChat : labels.openChat}
                className="hidden min-h-11 min-w-11 items-center justify-center gap-2 rounded-xl px-3 text-sm font-semibold text-slate-700 hover:bg-blue-50 focus-visible:outline focus-visible:outline-4 focus-visible:outline-blue-300 md:inline-flex"
              >
                {chatOpen ? <X size={18} aria-hidden="true" /> : <MessageCircle size={18} aria-hidden="true" />}
                <span className="hidden xl:inline">{chatOpen ? labels.closeChat : labels.openChat}</span>
              </button>
            )}
            <div className="relative" ref={accountMenuRef}>
              <button
                ref={accountTriggerRef}
                type="button"
                aria-label={
                  auth?.authenticated
                    ? `${labels.account}: ${accountName}`
                    : labels.account
                }
                aria-expanded={accountOpen}
                aria-controls="account-panel"
                onClick={() => setAccountOpen((open) => !open)}
                className="inline-flex min-h-11 max-w-40 items-center gap-2 rounded-xl px-3 text-sm font-semibold text-slate-700 hover:bg-blue-50 focus-visible:outline focus-visible:outline-4 focus-visible:outline-blue-300 sm:max-w-56"
              >
                <UserRound size={17} className="shrink-0" aria-hidden="true" />
                <span className="hidden truncate lg:inline">{accountName}</span>
                <ChevronDown
                  size={15}
                  className={`shrink-0 transition-transform ${accountOpen ? "rotate-180" : ""}`}
                  aria-hidden="true"
                />
              </button>
              <div
                id="account-panel"
                hidden={!accountOpen}
                aria-busy={signingOut}
                className="absolute right-0 z-30 mt-2 w-64 rounded-2xl border border-blue-100 bg-white p-2 shadow-lg shadow-blue-900/15"
              >
                {auth?.authenticated && (
                  <div className="border-b border-blue-100 px-3 py-2">
                    <p className="text-sm font-semibold text-slate-900">
                      {accountName}
                    </p>
                    <p
                      className="truncate text-sm text-slate-600"
                      title={auth.email}
                    >
                      {auth.email}
                    </p>
                  </div>
                )}
                <div className="pt-1">
                    {auth?.authenticated && <button
                      type="button"
                      onClick={() => { setAccountOpen(false); setView("profile"); }}
                      disabled={signingOut}
                      className="flex min-h-11 w-full items-center gap-2 rounded-xl px-3 text-left text-sm font-semibold text-slate-700 hover:bg-blue-50 focus-visible:outline focus-visible:outline-4 focus-visible:outline-blue-300 disabled:cursor-not-allowed disabled:opacity-50"
                    >
                      <UserRound size={17} aria-hidden="true" />
                      {labels.profileTitle}
                    </button>}
                    <button
                      type="button"
                      onClick={openSavedTours}
                      disabled={signingOut}
                      className="flex min-h-11 w-full items-center gap-2 rounded-xl px-3 text-left text-sm font-semibold text-slate-700 hover:bg-blue-50 focus-visible:outline focus-visible:outline-4 focus-visible:outline-blue-300 disabled:cursor-not-allowed disabled:opacity-50"
                    >
                      <Save size={17} aria-hidden="true" />
                      {labels.savedTours}
                    </button>
                    {auth.is_admin && <>
                      <button
                        type="button"
                        onClick={() => { setAccountOpen(false); setView("admin"); }}
                        disabled={signingOut}
                        className="flex min-h-11 w-full items-center gap-2 rounded-xl px-3 text-left text-sm font-semibold text-slate-700 hover:bg-blue-50 focus-visible:outline focus-visible:outline-4 focus-visible:outline-blue-300 disabled:opacity-50"
                      >
                        <UsersRound size={17} aria-hidden="true" />
                        {labels.adminUsers}
                      </button>
                      <button
                        type="button"
                        onClick={() => { setAccountOpen(false); setView("admin-model-settings"); }}
                        disabled={signingOut}
                        className="flex min-h-11 w-full items-center gap-2 rounded-xl px-3 text-left text-sm font-semibold text-slate-700 hover:bg-blue-50 focus-visible:outline focus-visible:outline-4 focus-visible:outline-blue-300 disabled:opacity-50"
                      >
                        <Bot size={17} aria-hidden="true" />
                        {labels.adminModelSettingsNav}
                      </button>
                      <button type="button" onClick={() => { setAccountOpen(false); setView("admin-usage"); }} disabled={signingOut} className="flex min-h-11 w-full items-center gap-2 rounded-xl px-3 text-left text-sm font-semibold text-slate-700 hover:bg-blue-50 focus-visible:outline focus-visible:outline-4 focus-visible:outline-blue-300 disabled:opacity-50">
                        <UsersRound size={17} aria-hidden="true" />{labels.adminUsageLimits}
                      </button>
                    </>}
                    {auth?.authenticated ? (
                      <button
                        type="button"
                        onClick={() => void signOut()}
                        disabled={signingOut}
                        className="flex min-h-11 w-full items-center gap-2 rounded-xl px-3 text-left text-sm font-semibold text-slate-700 hover:bg-blue-50 focus-visible:outline focus-visible:outline-4 focus-visible:outline-blue-300 disabled:opacity-50"
                      >
                        {signingOut ? (
                          <LoaderCircle size={17} className="animate-spin" aria-hidden="true" />
                        ) : (
                          <LogOut size={17} aria-hidden="true" />
                        )}
                        {signingOut ? labels.signingOut : labels.signOut}
                      </button>
                    ) : (
                      <button
                        type="button"
                        onClick={() => signIn("/")}
                        className="flex min-h-11 w-full items-center gap-2 rounded-xl px-3 text-left text-sm font-semibold text-slate-700 hover:bg-blue-50 focus-visible:outline focus-visible:outline-4 focus-visible:outline-blue-300"
                      >
                        <LogIn size={17} aria-hidden="true" />
                        {labels.signIn}
                      </button>
                    )}
                </div>
              </div>
            </div>
            <button
              type="button"
              onClick={() => void reset()}
              aria-label={labels.newTrip}
              disabled={state.pending || submitting}
              className="inline-flex min-h-11 items-center gap-2 rounded-xl px-3 text-sm font-semibold text-slate-700 hover:bg-blue-50 disabled:opacity-50"
            >
              <RotateCcw size={17} />
              <span className="hidden lg:inline">{labels.newTrip}</span>
            </button>
          </div>
        </div>
      </header>
      <main id="main" className="mx-auto max-w-7xl px-4 pb-32 pt-8 sm:px-6 lg:pb-36 lg:pt-12">
        {authError && <p className="mb-5 rounded-xl bg-red-50 p-4 text-red-800" role="alert">{labels[authError]}</p>}
        {authNotice && <p className="mb-5 rounded-xl bg-green-50 p-4 text-green-800" role="status">{labels[authNotice]}</p>}
        {view === "profile" ? (
          <section className="rise mx-auto max-w-2xl rounded-3xl border border-blue-100 bg-white p-6 shadow-lg shadow-blue-900/5 sm:p-8" aria-labelledby="profile-title">
            <button type="button" onClick={() => { setView("itinerary"); accountTriggerRef.current?.focus(); }} className="inline-flex min-h-11 items-center gap-2 rounded-xl px-3 font-semibold text-slate-700 hover:bg-blue-50 focus-visible:outline focus-visible:outline-4 focus-visible:outline-blue-300">
              <ArrowLeft size={18} aria-hidden="true" />{labels.back}
            </button>
            <h1 ref={profileHeadingRef} id="profile-title" tabIndex={-1} className="mt-5 font-heading text-2xl font-bold tracking-tight text-slate-900 focus-visible:outline focus-visible:outline-4 focus-visible:outline-blue-300 sm:text-3xl">{labels.profileTitle}</h1>
            <p className="mt-2 text-slate-600">{labels.profileDescription}</p>
            <dl className="mt-6 divide-y divide-blue-100 rounded-2xl border border-blue-100">
              <div className="px-4 py-3">
                <dt className="text-sm font-semibold text-slate-600">{labels.profileEmail}</dt>
                <dd className="mt-1 break-all text-slate-900">{auth.email}</dd>
              </div>
              <div className="flex items-center justify-between gap-3 px-4 py-3">
                <dt className="font-semibold text-slate-900">Google</dt>
                <dd className="text-sm text-slate-600">{auth.login_methods?.includes("google") ? labels.methodLinked : labels.methodNotLinked}</dd>
              </div>
              <div className="flex items-center justify-between gap-3 px-4 py-3">
                <dt className="font-semibold text-slate-900">{labels.passwordMethod}</dt>
                <dd className="text-sm text-slate-600">{auth.login_methods?.includes("password") ? labels.methodLinked : labels.methodNotLinked}</dd>
              </div>
              <div className="flex items-center justify-between gap-3 px-4 py-3">
                <dt className="font-semibold text-slate-900">{labels.emailCodeMethod}</dt>
                <dd className="text-sm text-slate-600">{auth.login_methods?.includes("email_otp") ? labels.methodLinked : labels.methodNotLinked}</dd>
              </div>
            </dl>
            <div className="mt-6 grid gap-3">
              {!auth.login_methods?.includes("google") && <button type="button" onClick={() => void linkGoogle()} disabled={linkingGoogle || linkingPassword || linkingEmailCode || resettingPassword} className="inline-flex min-h-11 items-center justify-center rounded-xl border border-blue-200 px-4 font-semibold text-blue-800 hover:bg-blue-50 focus-visible:outline focus-visible:outline-4 focus-visible:outline-blue-300 disabled:opacity-50">{linkingGoogle ? labels.linkingGoogle : labels.linkGoogle}</button>}
              {!auth.login_methods?.includes("email_otp") && <button type="button" onClick={() => void linkEmailCode()} disabled={linkingGoogle || linkingPassword || linkingEmailCode || resettingPassword} className="inline-flex min-h-11 items-center justify-center rounded-xl border border-blue-200 px-4 font-semibold text-blue-800 hover:bg-blue-50 focus-visible:outline focus-visible:outline-4 focus-visible:outline-blue-300 disabled:opacity-50">{linkingEmailCode ? labels.linkingEmailCode : labels.linkEmailCode}</button>}
              {!auth.login_methods?.includes("password") ? <>
                <button type="button" onClick={() => void startPasswordLink("signup")} disabled={linkingPassword || linkingGoogle || linkingEmailCode || resettingPassword} className="inline-flex min-h-11 items-center justify-center rounded-xl bg-primary px-4 font-semibold text-white hover:bg-blue-500 focus-visible:outline focus-visible:outline-4 focus-visible:outline-blue-300 disabled:opacity-50">{linkingPassword ? labels.openingPassword : labels.createPassword}</button>
                <button type="button" onClick={() => void startPasswordLink("link")} disabled={linkingPassword || linkingGoogle || linkingEmailCode || resettingPassword} className="inline-flex min-h-11 items-center justify-center rounded-xl border border-blue-200 px-4 font-semibold text-blue-800 hover:bg-blue-50 focus-visible:outline focus-visible:outline-4 focus-visible:outline-blue-300 disabled:opacity-50">{labels.linkExistingPassword}</button>
                <p className="text-sm leading-6 text-slate-600">{labels.createPasswordHelp}</p>
              </> : <button type="button" onClick={() => void resetPassword()} disabled={resettingPassword || linkingGoogle || linkingPassword || linkingEmailCode} className="inline-flex min-h-11 items-center justify-center rounded-xl border border-blue-200 px-4 font-semibold text-blue-800 hover:bg-blue-50 focus-visible:outline focus-visible:outline-4 focus-visible:outline-blue-300 disabled:opacity-50">{resettingPassword ? labels.sendingPasswordReset : labels.changePassword}</button>}
            </div>
          </section>
        ) : view === "admin" && auth.is_admin ? (
          <AdminUsersView
            users={adminUsers}
            loading={adminUsersLoading}
            hasMore={adminUsersHasMore}
            error={adminUsersError}
            usageAvailable={adminUsageAvailable}
            status={adminUsersStatus}
            updatingId={adminUserUpdatingId}
            currentUserId={auth.user_id}
            selectedUserId={selectedAdminUserId}
            usage={adminUsage}
            usageLoading={adminUsageLoading}
            usageError={adminUsageError}
            usageStart={adminUsageStart}
            usageEnd={adminUsageEnd}
            onBack={() => setView("itinerary")}
            onLoadMore={() => void loadAdminUsers(true)}
            onChangeAccess={(user) => void changeAdminAccess(user)}
            onDeleteUser={(user) => void deleteAdminUser(user)}
            onSelectUser={(id) => setSelectedAdminUserId((current) => current === id ? null : id)}
            onUsageStartChange={setAdminUsageStart}
            onUsageEndChange={setAdminUsageEnd}
            language={state.language}
          />
        ) : view === "admin-model-settings" && auth.is_admin ? (
          <AdminModelSettingsView
            csrfToken={auth.csrf_token || ""}
            language={state.language}
            onBack={() => setView("admin")}
          />
        ) : view === "admin-usage" && auth.is_admin ? (
          <AdminUsageView csrfToken={auth.csrf_token || ""} language={state.language} onBack={() => setView("admin")} />
        ) : view === "graph" ? (
          <GraphView
            svg={graphSvg}
            imageLoading={graphImageLoading}
            imageUnavailable={graphImageUnavailable}
            fallbackLoading={graphFallbackLoading}
            error={graphError}
            onImageLoad={() => setGraphImageLoading(false)}
            onImageError={graphImageFailed}
            onBack={() => setView("itinerary")}
            language={state.language}
          />
        ) : view === "saved" && !auth?.authenticated ? (
          <section className="rise mx-auto mt-8 max-w-xl rounded-3xl border border-blue-100 bg-white p-6 shadow-sm sm:p-8" aria-labelledby="saved-auth-title">
            <button type="button" onClick={() => setView("itinerary")} className="inline-flex min-h-11 items-center gap-2 rounded-xl px-3 font-semibold text-slate-700 hover:bg-blue-100">
              <ArrowLeft size={18} aria-hidden="true" />{labels.back}
            </button>
            <h1 id="saved-auth-title" className="mt-5 font-heading text-2xl font-bold">{labels.savedTours}</h1>
            <p className="mt-3 leading-7 text-slate-700">{auth === null ? labels.authChecking : labels.authRequired}</p>
            {auth !== null && <button type="button" onClick={() => signIn("/?view=saved")} className="mt-5 inline-flex min-h-12 items-center rounded-xl bg-primary px-5 font-bold text-white hover:bg-blue-500">{labels.signIn}</button>}
          </section>
        ) : view === "saved" ? (
          <SavedToursView
            tours={savedTours}
            selectedTour={selectedSavedTour}
            copyAction={selectedSavedTour && <div>
              <button type="button" className="min-h-11 rounded-xl bg-primary px-4 font-semibold text-white disabled:opacity-50"
                disabled={copyingTour || state.pending || submitting}
                onClick={() => void createEditableCopy(selectedSavedTour)}>
                {journeyCopy[state.language].copy}
              </button>
              {copyFailed && <p role="alert" className="mt-2 text-sm text-red-700">{journeyCopy[state.language].error}</p>}
            </div>}
            loading={savedToursLoading}
            hasMore={savedToursHasMore}
            error={savedToursError}
            loadingId={savedTourLoadingId}
            deletingId={savedTourDeletingId}
            onBack={() => setView("itinerary")}
            onSelect={(id) => void selectSavedTour(id)}
            onDelete={(tour) => void deleteSavedTour(tour)}
            onLoadMore={() => void loadSavedTours(true)}
            onClaim={() => void claimOldTours()}
            claiming={claimingTours}
            claimStatus={claimStatus}
            language={state.language}
          />
        ) : (
          <>
            {!state.plan && <section className="trip-departure trip-entry grid gap-4 sm:gap-8 lg:grid-cols-[1.05fr_.95fr] lg:items-center lg:gap-12">
              <div className="trip-introduction explore-story min-w-0">
                <p className="workspace-trust-badge mb-3 inline-flex items-center gap-2 rounded-full px-3 py-1.5 text-sm font-semibold">
                  <ShieldCheck size={16} />
                  {labels.badge}
                </p>
                <h1 className="font-heading text-4xl font-bold leading-tight tracking-tight sm:text-5xl">
                  {labels.heroTitle}
                  <br />
                  <span className="trip-hero-accent">{labels.heroAccent}</span>
                </h1>
                <p className="explore-description mt-4 max-w-xl text-base leading-7 sm:text-lg">
                  {labels.heroDescription}
                </p>
                <ExplorationArt />
              </div>
              {departureForm}
              {itineraryProgress && <div className="lg:col-span-2" data-mobile-entry-progress>{itineraryProgress}</div>}
            </section>}
            {state.plan && <section className="trip-departure mb-3 grid gap-3 sm:mb-8 sm:gap-6 lg:grid-cols-[1.05fr_.95fr] lg:items-stretch lg:gap-8">
              <button
                type="button"
                aria-expanded={tripEditExpanded}
                aria-controls="trip-details-form"
                onClick={() => { if (!formNeedsAttention) setMobileTripEditOpen(!tripEditExpanded); }}
                aria-disabled={formNeedsAttention || undefined}
                className="trip-mobile-edit inline-flex min-h-11 items-center justify-between gap-2 rounded-xl border border-blue-200 bg-blue-50 px-4 py-2 text-left text-sm font-semibold text-blue-900 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-600 sm:hidden"
              >
                <span>{tripEditExpanded ? labels.hideTripDetails : labels.editTripDetails}</span>
                <ChevronDown size={17} aria-hidden="true" className={tripEditExpanded ? "rotate-180" : undefined} />
              </button>
              <div className={tripEditExpanded ? "contents" : "hidden sm:contents"}>{departureForm}</div>
              {itineraryProgress && <div className="sm:hidden" data-mobile-revision-progress>{itineraryProgress}</div>}
              <figure className="revision-artwork hidden sm:block" aria-label={labels.revisionIllustration}>
                <RevisionLandscape />
                {itineraryProgress && <div className="revision-artwork-progress lg:hidden">{itineraryProgress}</div>}
              </figure>
            </section>}
            {showTurnStatus && (
              <TurnStatus
                response={state.response}
                language={state.language}
                simple={false}
              />
            )}
            {state.plan && (
              <p className="revision-result-tip">
                <MessageCircle size={18} className="mt-0.5 shrink-0 text-blue-700" aria-hidden="true" />
                <span>{labels.revisionGuideChat}</span>
              </p>
            )}
            {state.plan && itineraryProgress && <div className="mt-3 hidden lg:block">{itineraryProgress}</div>}
            {state.plan && !state.pending && state.response?.status === "rejected" &&
              <p role="status" className="mt-3 font-semibold">{journeyCopy[state.language].unchanged}</p>}
            {state.plan && !state.pending && recentRevision && state.response?.status === "committed" &&
              <RevisionChanges {...recentRevision} language={state.language} />}
            {state.plan ? (
              <PlanView
                  plan={state.plan}
                  showWeather
                  onStopAction={state.pending || submitting ? undefined : prefillStopAction}
                  visuals={visuals}
                  loading={visualsLoading}
                  language={state.language}
                  headerAction={<div className="flex w-full flex-col gap-3">
                    <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:gap-6">
                      <button
                        ref={saveButtonRef}
                        type="button"
                        onClick={() => auth?.authenticated ? void saveTour() : signIn("/")}
                        disabled={state.pending || savingTour}
                        aria-describedby="save-tour-description"
                        className="inline-flex min-h-12 w-full items-center justify-center gap-2 rounded-xl bg-primary px-6 py-3 text-lg font-bold text-white transition hover:bg-blue-500 disabled:cursor-not-allowed disabled:opacity-50 sm:w-[38%] sm:shrink-0"
                      >
                        {savingTour ? (
                          <LoaderCircle className="size-4 animate-spin" aria-hidden="true" />
                        ) : (
                          <Save className="size-4" aria-hidden="true" />
                        )}
                        {auth?.authenticated ? labels.saveTour : labels.signInToSave}
                      </button>
                      <span id="save-tour-description" className="text-sm leading-6 text-slate-600">{auth?.authenticated ? labels.saveTourDescription : labels.guestSaveNote}</span>
                    </div>
                    {saveStatus && (
                      <p className="text-sm leading-6 text-slate-700" role="status" aria-live="polite">
                        {labels[saveStatus]}
                      </p>
                    )}
                  </div>}
              />
            ) : (
              <section className="workspace-empty mt-8 grid min-h-44 place-content-center rounded-3xl border border-dashed border-blue-200 bg-white p-7 text-center text-slate-600 shadow-sm">
                <Compass className="mx-auto mb-3 text-primary" />
                <h2 className="font-heading text-xl font-bold text-slate-900">
                  {labels.emptyTitle}
                </h2>
                <p className="mt-2">
                  {labels.emptyDescription}
                </p>
              </section>
            )}
          </>
        )}
      </main>
      {view !== "admin" && view !== "admin-model-settings" && view !== "admin-usage" && <ChatWidget
        open={chatOpen}
        onOpenChange={setChatOpen}
        state={state}
        message={message}
        setMessage={setMessage}
        errors={errors}
        setErrors={setErrors}
        submitting={submitting}
        requestError={requestError}
        onSend={(sent) => submit({ message: sent }, "chat")}
        language={state.language}
        saveButtonRef={saveButtonRef}
        tripSubmitButtonRef={tripSubmitButtonRef}
        desktopTriggerRef={desktopChatTriggerRef}
        lastTurnSource={lastTurnSource}
      />}
      <footer className="mx-auto flex max-w-7xl flex-wrap gap-4 px-4 py-8 text-sm text-slate-500 sm:px-6">
        <span className="inline-flex items-center gap-1">
          <MapPin size={15} />
          {labels.currentTripSessionOnly}
        </span>
        <span className="inline-flex items-center gap-1">
          <CalendarDays size={15} />
          {guestPreview ? labels.guestMaxDays : labels.maxDays}
        </span>
        <span className="inline-flex items-center gap-1">
          <Plus size={15} />
          {labels.noFabrication}
        </span>
      </footer>
    </div>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
